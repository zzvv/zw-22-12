from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List, Optional
from datetime import date, datetime
from app.core.database import get_db
from app.models.models import HealthRecord, Pet, HealthReminderTask, Customer
from app.schemas.schemas import HealthRecordOut, HealthRecordCreate, HealthReminderTaskOut, HealthReminderTaskBatchUpdate, HealthRecordUpdateStatus
from app.routers.auth import get_current_user

router = APIRouter()

def sync_reminder_tasks(db: Session, record: HealthRecord):
    if not record.next_date:
        return
    existing = db.query(HealthReminderTask).filter(
        HealthReminderTask.health_record_id == record.id
    ).first()
    pet = db.query(Pet).filter(Pet.id == record.pet_id).first()
    customer_id = pet.owner_id if pet else None
    if existing:
        existing.reminder_date = record.next_date
        existing.record_type = record.record_type
        existing.pet_id = record.pet_id
        existing.customer_id = customer_id
        if existing.status == 'handled' and record.reminder_status != 'handled':
            existing.status = 'pending'
            existing.contacted_at = None
            existing.handled_by = None
            existing.contact_note = None
    else:
        task = HealthReminderTask(
            health_record_id=record.id,
            pet_id=record.pet_id,
            customer_id=customer_id,
            reminder_date=record.next_date,
            record_type=record.record_type,
            status='pending' if record.reminder_status != 'handled' else record.reminder_status,
            contact_note=record.contact_note,
            contacted_at=record.handled_at,
        )
        db.add(task)

@router.get("", response_model=List[HealthRecordOut])
def list_records(pet_id: Optional[int] = None, record_type: Optional[str] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    q = db.query(HealthRecord)
    if pet_id: q = q.filter(HealthRecord.pet_id == pet_id)
    if record_type: q = q.filter(HealthRecord.record_type == record_type)
    return q.order_by(HealthRecord.record_date.desc()).all()

@router.post("", response_model=HealthRecordOut)
def create_record(data: HealthRecordCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    pet = db.query(Pet).filter(Pet.id == data.pet_id).first()
    if not pet: raise HTTPException(status_code=404, detail="宠物不存在")
    r = HealthRecord(**data.dict())
    db.add(r)
    db.flush()
    if r.next_date:
        sync_reminder_tasks(db, r)
    db.commit()
    db.refresh(r)
    return r

@router.put("/{rid}", response_model=HealthRecordOut)
def update_record(rid: int, data: HealthRecordCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    r = db.query(HealthRecord).filter(HealthRecord.id == rid).first()
    if not r: raise HTTPException(status_code=404, detail="记录不存在")
    for k, v in data.dict().items(): setattr(r, k, v)
    sync_reminder_tasks(db, r)
    db.commit()
    db.refresh(r)
    return r

@router.delete("/{rid}")
def delete_record(rid: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    r = db.query(HealthRecord).filter(HealthRecord.id == rid).first()
    if not r: raise HTTPException(status_code=404, detail="记录不存在")
    db.delete(r); db.commit()
    return {"message": "记录已删除"}

@router.get("/reminders")
def reminders(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    today = date.today()
    q = db.query(HealthRecord).filter(HealthRecord.next_date <= today).order_by(HealthRecord.next_date.asc())
    return q.all()

@router.put("/{rid}/status", response_model=HealthRecordOut)
def update_record_status(rid: int, data: HealthRecordUpdateStatus, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    r = db.query(HealthRecord).filter(HealthRecord.id == rid).first()
    if not r: raise HTTPException(status_code=404, detail="记录不存在")
    r.reminder_status = data.reminder_status
    r.contact_note = data.contact_note
    if data.reminder_status == 'handled':
        r.handled_at = datetime.now()
    else:
        r.handled_at = None
    tasks = db.query(HealthReminderTask).filter(HealthReminderTask.health_record_id == rid).all()
    for t in tasks:
        t.status = data.reminder_status
        t.contact_note = data.contact_note
        if data.reminder_status == 'handled':
            t.contacted_at = datetime.now()
            t.handled_by = current_user.id
        else:
            t.contacted_at = None
            t.handled_by = None
    db.commit()
    db.refresh(r)
    return r

@router.get("/tasks", response_model=List[HealthReminderTaskOut])
def list_tasks(
    status: Optional[str] = None,
    overdue_only: Optional[bool] = False,
    record_type: Optional[str] = None,
    include_future: Optional[bool] = False,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    today = date.today()
    q = db.query(HealthReminderTask)
    if not include_future:
        q = q.filter(HealthReminderTask.reminder_date <= today)
    if status:
        q = q.filter(HealthReminderTask.status == status)
    if record_type:
        q = q.filter(HealthReminderTask.record_type == record_type)
    if overdue_only:
        q = q.filter(HealthReminderTask.reminder_date < today)
        q = q.filter(HealthReminderTask.status != 'handled')
    return q.order_by(HealthReminderTask.reminder_date.asc()).all()

@router.post("/tasks/generate")
def generate_missing_tasks(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    today = date.today()
    records = db.query(HealthRecord).filter(HealthRecord.next_date.isnot(None)).all()
    count = 0
    for r in records:
        existing = db.query(HealthReminderTask).filter(
            HealthReminderTask.health_record_id == r.id
        ).first()
        if not existing:
            pet = db.query(Pet).filter(Pet.id == r.pet_id).first()
            customer_id = pet.owner_id if pet else None
            task = HealthReminderTask(
                health_record_id=r.id,
                pet_id=r.pet_id,
                customer_id=customer_id,
                reminder_date=r.next_date,
                record_type=r.record_type,
                status=r.reminder_status if r.reminder_status else 'pending',
                contact_note=r.contact_note,
                contacted_at=r.handled_at,
            )
            db.add(task)
            count += 1
    db.commit()
    return {"generated": count}

@router.put("/tasks/batch")
def batch_update_tasks(data: HealthReminderTaskBatchUpdate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    tasks = db.query(HealthReminderTask).filter(HealthReminderTask.id.in_(data.task_ids)).all()
    if not tasks:
        raise HTTPException(status_code=404, detail="任务不存在")
    now = datetime.now() if data.status in ['contacted', 'handled'] else None
    record_ids = list(set([t.health_record_id for t in tasks]))
    for t in tasks:
        t.status = data.status
        if data.contact_note:
            t.contact_note = data.contact_note
        if data.status in ['contacted', 'handled']:
            if not t.contacted_at:
                t.contacted_at = now
            t.handled_by = current_user.id
        if data.status == 'handled':
            t.contacted_at = now
        elif data.status == 'pending':
            t.contacted_at = None
            t.handled_by = None
    for rid in record_ids:
        record = db.query(HealthRecord).filter(HealthRecord.id == rid).first()
        if record:
            record_tasks = [t for t in tasks if t.health_record_id == rid]
            if record_tasks:
                sample = record_tasks[0]
                record.reminder_status = sample.status
                record.contact_note = sample.contact_note
                record.handled_at = sample.contacted_at
    db.commit()
    return {"updated": len(tasks)}

@router.put("/tasks/{tid}", response_model=HealthReminderTaskOut)
def update_task(tid: int, status: str, contact_note: Optional[str] = None, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    t = db.query(HealthReminderTask).filter(HealthReminderTask.id == tid).first()
    if not t:
        raise HTTPException(status_code=404, detail="任务不存在")
    t.status = status
    if contact_note:
        t.contact_note = contact_note
    if status in ['contacted', 'handled']:
        if not t.contacted_at:
            t.contacted_at = datetime.now()
        t.handled_by = current_user.id
    if status == 'handled':
        t.contacted_at = datetime.now()
    elif status == 'pending':
        t.contacted_at = None
        t.handled_by = None
    record = db.query(HealthRecord).filter(HealthRecord.id == t.health_record_id).first()
    if record:
        record.reminder_status = t.status
        record.contact_note = t.contact_note
        record.handled_at = t.contacted_at
    db.commit()
    db.refresh(t)
    return t

@router.get("/tasks/stats")
def task_stats(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    today = date.today()
    pending = db.query(HealthReminderTask).filter(HealthReminderTask.status == 'pending').count()
    contacted = db.query(HealthReminderTask).filter(HealthReminderTask.status == 'contacted').count()
    handled = db.query(HealthReminderTask).filter(HealthReminderTask.status == 'handled').count()
    overdue = db.query(HealthReminderTask).filter(
        and_(
            HealthReminderTask.reminder_date < today,
            HealthReminderTask.status != 'handled'
        )
    ).count()
    today_tasks = db.query(HealthReminderTask).filter(HealthReminderTask.reminder_date == today).count()
    due_pending = db.query(HealthReminderTask).filter(
        and_(
            HealthReminderTask.reminder_date <= today,
            HealthReminderTask.status == 'pending'
        )
    ).count()
    due_contacted = db.query(HealthReminderTask).filter(
        and_(
            HealthReminderTask.reminder_date <= today,
            HealthReminderTask.status == 'contacted'
        )
    ).count()
    due_unhandled = db.query(HealthReminderTask).filter(
        and_(
            HealthReminderTask.reminder_date <= today,
            HealthReminderTask.status != 'handled'
        )
    ).count()
    return {
        "pending": pending,
        "contacted": contacted,
        "handled": handled,
        "overdue": overdue,
        "today": today_tasks,
        "total": pending + contacted + handled,
        "due_pending": due_pending,
        "due_contacted": due_contacted,
        "due_unhandled": due_unhandled
    }
