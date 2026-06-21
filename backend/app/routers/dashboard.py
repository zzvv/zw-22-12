from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from datetime import date
from typing import List
from app.core.database import get_db
from app.models.models import Customer, Pet, Boarding, TrainingOrder, TrainingSession, Product, SaleOrder, HealthRecord, HealthReminderTask
from app.schemas.schemas import DashboardOut, DashboardStats
from app.routers.auth import get_current_user

router = APIRouter()

@router.get("", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    today = date.today()
    total_customers = db.query(Customer).count()
    total_pets = db.query(Pet).count()
    boarding_today = db.query(Boarding).filter(Boarding.status == 'checked_in').count()
    active_trainings = db.query(TrainingOrder).filter(TrainingOrder.status == 'active').count()
    pending_reminders = db.query(HealthReminderTask).filter(
        and_(
            HealthReminderTask.reminder_date <= today,
            HealthReminderTask.status != 'handled'
        )
    ).count()
    overdue_reminders = db.query(HealthReminderTask).filter(
        and_(
            HealthReminderTask.reminder_date < today,
            HealthReminderTask.status != 'handled'
        )
    ).count()
    contacted_today = db.query(HealthReminderTask).filter(
        and_(
            func.date(HealthReminderTask.contacted_at) == today,
            HealthReminderTask.status.in_(['contacted', 'handled'])
        )
    ).count()
    today_revenue = db.query(func.coalesce(func.sum(SaleOrder.total_amount), 0)).filter(func.date(SaleOrder.created_at) == today).scalar() or 0
    stats = DashboardStats(
        total_customers=total_customers,
        total_pets=total_pets,
        boarding_today=boarding_today,
        active_trainings=active_trainings,
        pending_reminders=pending_reminders,
        overdue_reminders=overdue_reminders,
        contacted_today=contacted_today,
        today_revenue=today_revenue,
    )
    recent_boardings = db.query(Boarding).order_by(Boarding.check_in.desc()).limit(5).all()
    upcoming_sessions = db.query(TrainingSession).filter(TrainingSession.session_date >= today).order_by(TrainingSession.session_date.asc()).limit(5).all()
    low_stock_products = db.query(Product).filter(Product.stock <= 5).order_by(Product.stock.asc()).limit(5).all()
    return {
        "stats": stats,
        "recent_boardings": recent_boardings,
        "upcoming_sessions": upcoming_sessions,
        "low_stock_products": low_stock_products,
    }
