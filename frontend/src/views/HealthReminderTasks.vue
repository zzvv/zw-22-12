<template>
  <div>
    <div class="toolbar">
      <div class="toolbar-left">
        <el-tag v-if="stats.overdue" type="danger" effect="dark" style="margin-right: 8px;">
          过期未处理：{{ stats.overdue }}
        </el-tag>
        <el-tag v-if="stats.today" type="warning" style="margin-right: 8px;">
          今日到期：{{ stats.today }}
        </el-tag>
        <el-tag type="info" style="margin-right: 8px;">到期待处理：{{ stats.due_pending || 0 }}</el-tag>
        <el-tag type="primary" style="margin-right: 8px;">到期已联系：{{ stats.due_contacted || 0 }}</el-tag>
        <el-tag type="success">已完成：{{ stats.handled }}</el-tag>
      </div>
      <div class="toolbar-right">
        <el-button type="primary" plain @click="doGenerate">生成缺失任务</el-button>
        <el-select v-model="filterStatus" placeholder="状态筛选" clearable style="width: 120px; margin-left: 12px;">
          <el-option label="待处理" value="pending" />
          <el-option label="已联系" value="contacted" />
          <el-option label="已完成" value="handled" />
        </el-select>
        <el-select v-model="filterType" placeholder="类型" clearable style="width: 120px; margin-left: 12px;">
          <el-option label="疫苗" value="vaccine" />
          <el-option label="驱虫" value="deworm" />
          <el-option label="体检" value="checkup" />
        </el-select>
        <el-checkbox v-model="overdueOnly" style="margin-left: 12px;">仅看过期</el-checkbox>
        <el-checkbox v-model="includeFuture" style="margin-left: 12px;">包含未来</el-checkbox>
      </div>
    </div>

    <div class="batch-bar" v-if="selected.length > 0">
      <span>已选 {{ selected.length }} 项</span>
      <el-button size="small" type="primary" @click="batchMark('contacted')">批量标记已联系</el-button>
      <el-button size="small" type="success" @click="batchMark('handled')">批量标记已处理</el-button>
      <el-button size="small" @click="batchMark('pending')">重置为待处理</el-button>
      <el-button size="small" text @click="selected = []">取消选择</el-button>
    </div>

    <el-table
      :data="filteredList"
      size="small"
      border
      @selection-change="sel => selected = sel"
      :row-class-name="rowClassName"
    >
      <el-table-column type="selection" width="45" />
      <el-table-column prop="id" label="编号" width="70" />
      <el-table-column prop="customer.name" label="客户" width="110">
        <template #default="{ row }">
          <div>
            <div>{{ row.customer?.name || '-' }}</div>
            <div style="color: #999; font-size: 12px;">{{ row.customer?.phone || '' }}</div>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="pet.name" label="宠物" width="100" />
      <el-table-column prop="record_type" label="类型" width="90">
        <template #default="{ row }">
          <el-tag :type="typeTag(row.record_type)" size="small">{{ typeText(row.record_type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="reminder_date" label="提醒日期" width="120">
        <template #default="{ row }">
          <span :style="isOverdue(row) ? 'color: #f56c6c; font-weight: bold;' : ''">{{ fmtDate(row.reminder_date) }}</span>
          <el-tag v-if="isOverdue(row) && row.status !== 'handled'" type="danger" size="small" style="margin-left: 4px;">过期</el-tag>
          <el-tag v-else-if="isToday(row.reminder_date) && row.status !== 'handled'" type="warning" size="small" style="margin-left: 4px;">今日</el-tag>
          <el-tag v-else-if="isFuture(row.reminder_date)" type="info" size="small" style="margin-left: 4px;">未来</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">{{ statusTag(row.status) }}</template>
      </el-table-column>
      <el-table-column prop="contact_note" label="联系备注" show-overflow-tooltip />
      <el-table-column prop="contacted_at" label="处理时间" width="160">
        <template #default="{ row }">{{ fmtDateTime(row.contacted_at) }}</template>
      </el-table-column>
      <el-table-column prop="handler.real_name" label="处理人" width="90" />
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button v-if="row.status === 'pending'" size="small" type="primary" text @click="markContacted(row)">已联系</el-button>
          <el-button v-if="row.status !== 'handled'" size="small" type="success" text @click="markHandled(row)">已处理</el-button>
          <el-button size="small" text @click="addNote(row)">备注</el-button>
          <el-button size="small" text type="danger" @click="resetPending(row)" v-if="row.status !== 'pending'">重置</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="noteDialogVisible" title="添加联系备注" width="500px">
      <el-input v-model="noteForm.note" type="textarea" :rows="4" placeholder="请输入联系备注..." />
      <template #footer>
        <el-button @click="noteDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitNote">
          保存{{ noteForm.markStatus === 'contacted' ? '并标记已联系' : noteForm.markStatus === 'handled' ? '并标记已处理' : '' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, h } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  listReminderTasks,
  batchUpdateTasks,
  updateReminderTask,
  generateMissingTasks,
  getTaskStats
} from '../api/healthRecord.js'

const router = useRouter()
const route = useRoute()
const list = ref([])
const stats = ref({ pending: 0, contacted: 0, handled: 0, overdue: 0, today: 0, due_pending: 0, due_contacted: 0, due_unhandled: 0 })
const filterStatus = ref('')
const filterType = ref('')
const overdueOnly = ref(false)
const includeFuture = ref(false)
const selected = ref([])
const noteDialogVisible = ref(false)
const noteForm = ref({ id: null, note: '', markStatus: '' })

onMounted(() => {
  if (route.query.overdue === '1') {
    overdueOnly.value = true
  }
  if (route.query.status) {
    filterStatus.value = route.query.status
  }
  if (route.query.include_future === '1') {
    includeFuture.value = true
  }
})

watch([includeFuture, filterStatus, filterType, overdueOnly], () => {
  load()
}, { deep: true })

const filteredList = computed(() => {
  let res = list.value
  if (filterStatus.value) res = res.filter(r => r.status === filterStatus.value)
  if (filterType.value) res = res.filter(r => r.record_type === filterType.value)
  if (overdueOnly.value) {
    res = res.filter(r => isOverdue(r) && r.status !== 'handled')
  }
  return res
})

function rowClassName({ row }) {
  if (isOverdue(row) && row.status !== 'handled') return 'row-overdue'
  if (isToday(row.reminder_date) && row.status !== 'handled') return 'row-today'
  return ''
}

function typeText(t) {
  const map = { vaccine: '疫苗', deworm: '驱虫', checkup: '体检' }
  return map[t] || t
}

function typeTag(t) {
  const map = { vaccine: 'primary', deworm: 'warning', checkup: 'success' }
  return map[t] || ''
}

function statusTag(s) {
  const map = {
    pending: { text: '待处理', type: 'info' },
    contacted: { text: '已联系', type: 'primary' },
    handled: { text: '已完成', type: 'success' }
  }
  const cfg = map[s] || { text: s, type: '' }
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

function isToday(d) {
  if (!d) return false
  return fmtDate(d) === fmtDate(new Date().toISOString())
}

function isFuture(d) {
  if (!d) return false
  return new Date(d) > new Date().setHours(0, 0, 0, 0)
}

function isOverdue(row) {
  if (!row.reminder_date) return false
  return new Date(row.reminder_date) < new Date().setHours(0, 0, 0, 0)
}

async function load() {
  const params = {}
  if (includeFuture.value) params.include_future = true
  const [tasks, taskStats] = await Promise.all([
    listReminderTasks(params),
    getTaskStats()
  ])
  list.value = tasks
  stats.value = taskStats
}

async function doGenerate() {
  await ElMessageBox.confirm('确认生成缺失的提醒任务？将为所有有下次提醒日期的健康记录创建任务。', '提示', { type: 'warning' })
  const res = await generateMissingTasks()
  ElMessage.success(`已生成 ${res.generated} 个任务`)
  await load()
}

function markContacted(row) {
  noteForm.value = { id: row.id, note: row.contact_note || '', markStatus: 'contacted' }
  noteDialogVisible.value = true
}

function markHandled(row) {
  noteForm.value = { id: row.id, note: row.contact_note || '', markStatus: 'handled' }
  noteDialogVisible.value = true
}

function addNote(row) {
  noteForm.value = { id: row.id, note: row.contact_note || '', markStatus: row.status }
  noteDialogVisible.value = true
}

async function submitNote() {
  const { id, note, markStatus } = noteForm.value
  await updateReminderTask(id, markStatus, note)
  noteDialogVisible.value = false
  ElMessage.success('操作成功')
  await load()
}

async function resetPending(row) {
  await ElMessageBox.confirm('确认重置为待处理状态？', '提示', { type: 'warning' })
  await updateReminderTask(row.id, 'pending', row.contact_note)
  ElMessage.success('已重置')
  await load()
}

async function batchMark(status) {
  const textMap = { contacted: '已联系', handled: '已处理', pending: '待处理' }
  await ElMessageBox.confirm(`确认将选中的 ${selected.value.length} 项标记为${textMap[status]}？`, '提示', { type: 'warning' })
  const ids = selected.value.map(r => r.id)
  await batchUpdateTasks({ task_ids: ids, status })
  ElMessage.success('批量操作成功')
  selected.value = []
  await load()
}

onMounted(load)
</script>

<style scoped>
.toolbar { margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
.toolbar-left, .toolbar-right { display: flex; align-items: center; flex-wrap: wrap; }
.batch-bar {
  background: #ecf5ff; border: 1px solid #d9ecff; border-radius: 4px;
  padding: 8px 12px; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;
}
:deep(.row-overdue) { background-color: #fef0f0 !important; }
:deep(.row-today) { background-color: #fdf6ec !important; }
:deep(.row-overdue td), :deep(.row-today td) { background-color: inherit !important; }
</style>
