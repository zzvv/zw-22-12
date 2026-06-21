<template>
  <div>
    <div class="stats-grid">
      <el-card v-for="item in statsList" :key="item.label" shadow="hover" :class="{ 'clickable': item.path, 'stat-danger': item.danger }" @click="item.path && $router.push(item.path)">
        <div class="stat-value" :style="{ color: item.color || '#00b894' }">{{ item.value }}</div>
        <div class="stat-label">{{ item.label }}<span v-if="item.path" class="stat-link"> →</span></div>
      </el-card>
    </div>

    <div v-if="data.stats && data.stats.overdue_reminders > 0" class="overdue-banner" @click="$router.push('/health-reminder-tasks?overdue=1')">
      <el-icon :size="20"><Warning /></el-icon>
      <span>有 <strong>{{ data.stats.overdue_reminders }}</strong> 条健康提醒已过期未处理，<u>点击立即跟进</u></span>
    </div>

    <div class="dashboard-section">
      <el-row :gutter="20">
        <el-col :span="12">
          <el-card shadow="hover">
            <template #header>
              <div style="display: flex; justify-content: space-between; align-items: center;">
                <span>最近寄养</span>
                <el-button size="small" text type="primary" @click="$router.push('/boardings')">查看全部</el-button>
              </div>
            </template>
            <el-table :data="data.recent_boardings" size="small" border>
              <el-table-column prop="pet.name" label="宠物" />
              <el-table-column prop="pet.owner.name" label="主人" />
              <el-table-column prop="kennel.code" label="笼位" />
              <el-table-column prop="status" label="状态" width="90">
                <template #default="{ row }">
                  <el-tag :type="row.status === 'checked_in' ? 'success' : 'info'" size="small">{{ row.status === 'checked_in' ? '入住中' : '已退房' }}</el-tag>
                </template>
              </el-table-column>
            </el-table>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card shadow="hover">
            <template #header>
              <div style="display: flex; justify-content: space-between; align-items: center;">
                <span>即将上课</span>
                <el-button size="small" text type="primary" @click="$router.push('/training-sessions')">查看全部</el-button>
              </div>
            </template>
            <el-table :data="data.upcoming_sessions" size="small" border>
              <el-table-column prop="session_date" label="时间" width="160">
                <template #default="{ row }">{{ fmtDate(row.session_date) }}</template>
              </el-table-column>
              <el-table-column prop="order.pet.name" label="宠物" />
              <el-table-column prop="trainer.name" label="教练" />
              <el-table-column prop="content" label="内容" />
            </el-table>
          </el-card>
        </el-col>
      </el-row>
    </div>

    <el-card title="库存预警" header="库存预警" shadow="hover">
      <el-table :data="data.low_stock_products" size="small" border>
        <el-table-column prop="name" label="商品" />
        <el-table-column prop="category" label="分类" />
        <el-table-column prop="price" label="价格" />
        <el-table-column prop="stock" label="库存" width="90">
          <template #default="{ row }">
            <span :style="row.stock <= 2 ? 'color: #f56c6c; font-weight: bold;' : ''">{{ row.stock }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { Warning } from '@element-plus/icons-vue'
import { getDashboard } from '../api/dashboard.js'

const data = ref({ stats: {}, recent_boardings: [], upcoming_sessions: [], low_stock_products: [] })

const statsList = computed(() => {
  const s = data.value.stats || {}
  return [
    { label: '客户数', value: s.total_customers || 0, path: '/customers' },
    { label: '宠物数', value: s.total_pets || 0, path: '/pets' },
    { label: '今日入住', value: s.boarding_today || 0, path: '/boardings' },
    { label: '训练进行中', value: s.active_trainings || 0, path: '/training-orders' },
    { label: '待提醒', value: s.pending_reminders || 0, path: '/health-reminder-tasks', color: '#e6a23c' },
    { label: '过期未处理', value: s.overdue_reminders || 0, path: '/health-reminder-tasks?overdue=1', color: '#f56c6c', danger: true },
    { label: '今日已联系', value: s.contacted_today || 0, path: '/health-reminder-tasks?status=contacted', color: '#409eff' },
    { label: '今日营收', value: '¥' + (s.today_revenue || 0), color: '#00b894' },
  ]
})

function fmtDate(d) {
  if (!d) return '-'
  return d.split('T').join(' ')
}

async function load() {
  data.value = await getDashboard()
}

onMounted(load)
</script>

<style scoped>
.stats-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 20px; }
.stat-value { font-size: 24px; font-weight: 700; color: #00b894; }
.stat-label { font-size: 13px; color: #666; margin-top: 4px; }
.stat-link { color: #409eff; margin-left: 4px; }
.clickable { cursor: pointer; transition: all 0.2s; }
.clickable:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
.stat-danger { border: 1px solid #fbc4c4; }
.stat-danger :deep(.el-card__body) { background: linear-gradient(135deg, #fff5f5 0%, #fff 100%); }
.overdue-banner {
  background: linear-gradient(135deg, #fef0f0 0%, #fef2f2 100%);
  border: 1px solid #fbc4c4;
  border-radius: 6px;
  padding: 12px 20px;
  margin-bottom: 20px;
  display: flex;
  align-items: center;
  gap: 10px;
  color: #f56c6c;
  cursor: pointer;
  transition: all 0.2s;
}
.overdue-banner:hover { background: linear-gradient(135deg, #fde2e2 0%, #fef0f0 100%); }
.overdue-banner strong { font-size: 16px; margin: 0 4px; }
.dashboard-section { margin-bottom: 20px; }
</style>
