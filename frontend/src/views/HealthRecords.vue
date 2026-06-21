<template>
  <div>
    <div class="toolbar">
      <el-button type="primary" @click="openDialog()">新增记录</el-button>
      <el-select v-model="filterType" placeholder="类型" clearable style="width: 140px; margin-left: 12px;">
        <el-option label="疫苗" value="vaccine" />
        <el-option label="驱虫" value="deworm" />
        <el-option label="体检" value="checkup" />
      </el-select>
      <el-select v-model="filterStatus" placeholder="状态" clearable style="width: 140px; margin-left: 12px;">
        <el-option label="待处理" value="pending" />
        <el-option label="已联系" value="contacted" />
        <el-option label="已完成" value="handled" />
      </el-select>
      <el-checkbox v-model="overdueOnly" style="margin-left: 12px;">仅看过期未处理</el-checkbox>
      <el-select v-model="filterPet" placeholder="宠物筛选" clearable filterable style="width: 160px; margin-left: 12px;">
        <el-option v-for="p in pets" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
    </div>
    <el-table
      :data="filteredList"
      size="small"
      border
      :row-class-name="rowClassName"
    >
      <el-table-column prop="pet.name" label="宠物" width="100" />
      <el-table-column prop="pet.owner.name" label="主人" width="100">
        <template #default="{ row }">
          <div>
            <div>{{ row.pet?.owner?.name || '-' }}</div>
            <div style="color: #999; font-size: 12px;">{{ row.pet?.owner?.phone || '' }}</div>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="record_type" label="类型" width="100">
        <template #default="{ row }">{{ typeText(row.record_type) }}</template>
      </el-table-column>
      <el-table-column prop="record_date" label="记录日期" width="110">
        <template #default="{ row }">{{ fmtDate(row.record_date) }}</template>
      </el-table-column>
      <el-table-column prop="next_date" label="下次提醒" width="130">
        <template #default="{ row }">
          <span :style="isOverdue(row.next_date) && row.reminder_status !== 'handled' ? 'color: #f56c6c; font-weight: bold;' : ''">{{ fmtDate(row.next_date) }}</span>
          <el-tag v-if="isOverdue(row.next_date) && row.reminder_status !== 'handled'" type="danger" size="small" style="margin-left: 4px;">过期</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="reminder_status" label="处理状态" width="100">
        <template #default="{ row }">{{ statusTag(row.reminder_status) }}</template>
      </el-table-column>
      <el-table-column prop="contact_note" label="联系备注" show-overflow-tooltip />
      <el-table-column prop="handled_at" label="处理时间" width="160">
        <template #default="{ row }">{{ fmtDateTime(row.handled_at) }}</template>
      </el-table-column>
      <el-table-column prop="description" label="说明" />
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button v-if="row.reminder_status !== 'handled'" size="small" type="primary" text @click="markContacted(row)">已联系</el-button>
          <el-button v-if="row.reminder_status !== 'handled'" size="small" type="success" text @click="markHandled(row)">已处理</el-button>
          <el-button size="small" text @click="openDialog(row)">编辑</el-button>
          <el-button size="small" text type="danger" @click="remove(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="form.id ? '编辑记录' : '新增记录'" width="520px">
      <el-form :model="form" label-width="90px">
        <el-form-item label="宠物">
          <el-select v-model="form.pet_id" filterable style="width: 100%">
            <el-option v-for="p in pets" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="form.record_type" style="width: 100%">
            <el-option label="疫苗" value="vaccine" />
            <el-option label="驱虫" value="deworm" />
            <el-option label="体检" value="checkup" />
          </el-select>
        </el-form-item>
        <el-form-item label="记录日期">
          <el-date-picker v-model="form.record_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="下次日期">
          <el-date-picker v-model="form.next_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="说明"><el-input v-model="form.description" type="textarea" :rows="2" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submit">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="statusDialogVisible" title="更新处理状态" width="500px">
      <el-form :model="statusForm" label-width="90px">
        <el-form-item label="处理状态">
          <el-radio-group v-model="statusForm.reminder_status">
            <el-radio value="pending">待处理</el-radio>
            <el-radio value="contacted">已联系</el-radio>
            <el-radio value="handled">已完成</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="联系备注">
          <el-input v-model="statusForm.contact_note" type="textarea" :rows="3" placeholder="请输入联系备注..." />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="statusDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitStatus">确认</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, h } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listHealthRecords, createHealthRecord, updateHealthRecord, deleteHealthRecord, updateHealthRecordStatus } from '../api/healthRecord.js'
import { listPets } from '../api/pet.js'

const list = ref([])
const pets = ref([])
const filterType = ref('')
const filterStatus = ref('')
const filterPet = ref('')
const overdueOnly = ref(false)
const dialogVisible = ref(false)
const statusDialogVisible = ref(false)
const form = ref({})
const statusForm = ref({ id: null, reminder_status: 'pending', contact_note: '' })

const filteredList = computed(() => {
  let res = list.value
  if (filterType.value) res = res.filter(r => r.record_type === filterType.value)
  if (filterStatus.value) res = res.filter(r => r.reminder_status === filterStatus.value)
  if (filterPet.value) res = res.filter(r => r.pet_id === filterPet.value)
  if (overdueOnly.value) {
    res = res.filter(r => isOverdue(r.next_date) && r.reminder_status !== 'handled')
  }
  return res
})

function rowClassName({ row }) {
  if (isOverdue(row.next_date) && row.reminder_status !== 'handled') return 'row-overdue'
  return ''
}

function typeText(t) {
  const map = { vaccine: '疫苗', deworm: '驱虫', checkup: '体检' }
  return map[t] || t
}

function statusTag(s) {
  const map = {
    pending: { text: '待处理', type: 'info' },
    contacted: { text: '已联系', type: 'primary' },
    handled: { text: '已完成', type: 'success' }
  }
  const cfg = map[s] || { text: s || '待处理', type: 'info' }
  return h('el-tag', { type: cfg.type, size: 'small' }, cfg.text)
}

function fmtDate(d) {
  if (!d) return '-'
  return d.split('T')[0]
}

function fmtDateTime(d) {
  if (!d) return '-'
  return d.replace('T', ' ').substring(0, 16)
}

function isOverdue(d) {
  if (!d) return false
  return new Date(d) < new Date().setHours(0,0,0,0)
}

async function load() {
  list.value = await listHealthRecords()
  pets.value = await listPets()
}

function openDialog(row = null) {
  form.value = row ? { ...row } : { record_type: 'vaccine' }
  dialogVisible.value = true
}

async function submit() {
  const data = { ...form.value }
  if (data.id) {
    await updateHealthRecord(data.id, data)
  } else {
    await createHealthRecord(data)
  }
  dialogVisible.value = false
  ElMessage.success('保存成功')
  await load()
}

async function remove(id) {
  await ElMessageBox.confirm('确认删除该记录？', '提示', { type: 'warning' })
  await deleteHealthRecord(id)
  ElMessage.success('删除成功')
  await load()
}

function markContacted(row) {
  statusForm.value = {
    id: row.id,
    reminder_status: 'contacted',
    contact_note: row.contact_note || ''
  }
  statusDialogVisible.value = true
}

function markHandled(row) {
  statusForm.value = {
    id: row.id,
    reminder_status: 'handled',
    contact_note: row.contact_note || ''
  }
  statusDialogVisible.value = true
}

async function submitStatus() {
  await updateHealthRecordStatus(statusForm.value.id, {
    reminder_status: statusForm.value.reminder_status,
    contact_note: statusForm.value.contact_note
  })
  statusDialogVisible.value = false
  ElMessage.success('状态更新成功')
  await load()
}

onMounted(load)
</script>

<style scoped>
.toolbar { margin-bottom: 12px; }
:deep(.row-overdue) { background-color: #fef0f0 !important; }
:deep(.row-overdue td) { background-color: inherit !important; }
</style>
