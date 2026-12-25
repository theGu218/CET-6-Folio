<script setup>
import { computed, onMounted, ref } from 'vue'
import Icon from '../components/Icon.vue'
import { api } from '../api.js'
import { formatDuration } from '../utils/text.js'

const props = defineProps({
  initialTab: { type: String, default: 'stats' }, // stats | settings
  activeExam: { type: Object, default: null },
})

const emit = defineEmits(['settings-updated', 'data-changed', 'toast'])

const tab = ref(props.initialTab || 'stats')
const stats = ref(null)
const settings = ref(null)
const saving = ref(false)
const busyData = ref(false)

const confirmReset = ref(false)
const pendingRestore = ref(null)
const backupInput = ref(null)
const csvInput = ref(null)

const form = ref({
  exam_date: '',
  daily_words: 20,
  daily_review_limit: 60,
  new_word_order: 'random',
  auto_pronounce: true,
})

const vocabDistList = computed(() => {
  const dist = stats.value?.vocab_distribution
  if (!dist) return []
  const total = Object.values(dist).reduce((a, b) => a + b, 0) || 1
  const defs = [
    { key: '已掌握', color: 'var(--green)' },
    { key: '学习中', color: 'var(--marker-strong)' },
    { key: '待复习', color: 'var(--amber)' },
    { key: '已斩', color: 'var(--ink)' },
    { key: '未学', color: 'var(--surface-subtle)' },
  ]
  return defs.map((d) => ({
    ...d,
    count: dist[d.key] || 0,
    pct: Math.round(((dist[d.key] || 0) / total) * 100),
  }))
})

async function loadAll() {
  try {
    const [st, cfg] = await Promise.all([api.getStats(), api.getSettings()])
    stats.value = st
    settings.value = cfg
    form.value = {
      exam_date: cfg.exam_date || '',
      daily_words: cfg.daily_words,
      daily_review_limit: cfg.daily_review_limit,
      new_word_order: cfg.new_word_order || 'random',
      auto_pronounce: Boolean(cfg.auto_pronounce),
    }
  } catch (err) {
    emit('toast', err.message, 'error')
  }
}

async function saveSettings() {
  if (saving.value) return
  saving.value = true
  try {
    const res = await api.updateSettings(form.value)
    emit('settings-updated', res.settings)
    emit('toast', res.queue_rebuilt ? '设置已保存，今日背词队列已按新目标更新' : '设置已保存')
    await loadAll()
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    saving.value = false
  }
}

function downloadBackup() {
  const a = document.createElement('a')
  a.href = api.exportBackupUrl()
  a.download = ''
  a.click()
  emit('toast', '已开始下载学习记录备份文件')
}

async function onPickBackup(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (!file) return
  pendingRestore.value = { name: file.name, text: await file.text() }
}

async function confirmRestoreBackup() {
  if (!pendingRestore.value || busyData.value) return
  busyData.value = true
  try {
    await api.importBackup(pendingRestore.value.text)
    pendingRestore.value = null
    emit('toast', '备份已成功恢复（原存档已自动备份在同目录）')
    emit('data-changed')
    await loadAll()
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busyData.value = false
  }
}

async function importLegacy() {
  if (busyData.value) return
  busyData.value = true
  try {
    await api.importLegacy()
    emit('toast', '已成功迁入旧版 progress.json 学习记录')
    emit('data-changed')
    await loadAll()
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busyData.value = false
  }
}

async function onPickWordsCsv(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (!file || busyData.value) return
  busyData.value = true
  try {
    const text = await file.text()
    const res = await api.importWordsCsv(text)
    emit('toast', `成功导入 ${res.imported} 个自定义单词，当前共 ${res.total_words} 词`)
    emit('data-changed')
    await loadAll()
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busyData.value = false
  }
}

async function executeReset() {
  if (busyData.value) return
  busyData.value = true
  try {
    await api.resetData()
    confirmReset.value = false
    emit('toast', '学习记录已重置（重置前已自动留存备份）')
    emit('data-changed')
    await loadAll()
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busyData.value = false
  }
}

onMounted(loadAll)
</script>

<template>
  <div class="stats-page">
    <header class="page-head">
      <div>
        <h1>复盘统计与设置</h1>
        <p class="sub">看掌握进度、分题型正确率与错因诊断，所有学习数据均保存在本机</p>
      </div>
    </header>

    <div class="seg-tabs">
      <button class="seg-btn" :class="{ active: tab === 'stats' }" @click="tab = 'stats'">复盘统计</button>
      <button class="seg-btn" :class="{ active: tab === 'settings' }" @click="tab = 'settings'">计划与存档</button>
    </div>

    <!-- ========== 复盘统计 ========== -->
    <template v-if="tab === 'stats' && stats">
      <div class="kpi-grid">
        <div class="card kpi-card">
          <span class="kpi-label">已掌握核心词</span>
          <strong class="kpi-val num">{{ stats.vocab_summary.mastered }}</strong>
          <span class="kpi-note">共 {{ stats.vocab_summary.total }} 词 · 已斩 {{ stats.vocab_summary.reduced }}</span>
        </div>
        <div class="card kpi-card">
          <span class="kpi-label">连续专注</span>
          <strong class="kpi-val num">{{ stats.streak }} <small>天</small></strong>
          <span class="kpi-note">累计学习 {{ stats.total_minutes }} 分钟</span>
        </div>
        <div class="card kpi-card">
          <span class="kpi-label">阅读综合正确率</span>
          <strong class="kpi-val num">{{ stats.reading_summary.accuracy }}<small>%</small></strong>
          <span class="kpi-note">累计 {{ stats.reading_summary.answered }} 题 · 完卷 {{ stats.reading_summary.completed_papers }}/{{ stats.reading_summary.total_papers }} 套</span>
        </div>
        <div class="card kpi-card">
          <span class="kpi-label">待强化项</span>
          <strong class="kpi-val num">{{ stats.vocab_summary.wrong + stats.reading_summary.mistakes }}</strong>
          <span class="kpi-note">错词 {{ stats.vocab_summary.wrong }} 个 · 阅读错题 {{ stats.reading_summary.mistakes }} 道</span>
        </div>
      </div>

      <!-- 词汇 5 态堆叠分布 -->
      <section class="card panel-block">
        <h2>词汇掌握分布</h2>
        <div class="stack-bar">
          <div
            v-for="item in vocabDistList"
            :key="item.key"
            class="stack-seg"
            :style="{ width: item.pct + '%', background: item.color }"
            :title="`${item.key}：${item.count} 词 (${item.pct}%)`"
          ></div>
        </div>
        <div class="dist-legend">
          <div v-for="item in vocabDistList" :key="item.key" class="legend-item">
            <span class="dot" :style="{ background: item.color }"></span>
            <span>{{ item.key }}</span>
            <strong class="num">{{ item.count }}</strong>
          </div>
        </div>
      </section>

      <!-- 阅读分题型正确率 & 错因诊断 -->
      <div class="two-col">
        <section class="card panel-block">
          <h2>阅读分题型正确率</h2>
          <div class="kind-list">
            <div v-for="(val, name) in stats.by_kind" :key="name" class="kind-row">
              <div class="kind-head">
                <strong>{{ name }}</strong>
                <span class="num">{{ val.total ? `${val.accuracy}%（${val.correct}/${val.total} 题）` : '暂未练习' }}</span>
              </div>
              <div class="progress-track">
                <div class="progress-fill" :style="{ width: val.accuracy + '%' }"></div>
              </div>
            </div>
          </div>
        </section>

        <section class="card panel-block">
          <h2>错因分布与下一步建议</h2>
          <div v-if="stats.weak_points.length" class="weak-list">
            <div v-for="w in stats.weak_points" :key="w.reason" class="weak-item">
              <div class="weak-head">
                <strong>{{ w.reason }}</strong>
                <span class="weak-count num">{{ w.count }} 题 · {{ w.share }}%</span>
              </div>
              <p>{{ w.advice }}</p>
            </div>
          </div>
          <p v-else class="muted-tip">
            {{
              stats.reading_summary.untagged_mistakes
                ? `有 ${stats.reading_summary.untagged_mistakes} 道错题尚未标注错因，在阅读解析或错题本里标注后这里会给出针对性建议。`
                : '暂无错题记录，做完真题阅读并标注错因后，这里会自动分析你的薄弱环节。'
            }}
          </p>
        </section>
      </div>

      <!-- 最近交卷记录 -->
      <section class="card panel-block">
        <h2>最近计时交卷记录</h2>
        <div v-if="stats.recent_sessions.length" class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>时间</th>
                <th>题型</th>
                <th>篇目</th>
                <th class="col-num">成绩</th>
                <th class="col-num">用时</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(s, idx) in stats.recent_sessions" :key="idx">
                <td class="num muted-cell">{{ (s.date || '').replace('T', ' ') }}</td>
                <td><span class="badge">{{ s.category }}</span></td>
                <td>{{ s.title }}</td>
                <td class="col-num"><strong class="num">{{ s.score }} / {{ s.total }}</strong></td>
                <td class="col-num num muted-cell">{{ formatDuration(s.seconds) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="muted-tip">还没有计时考试交卷记录，在真题阅读右上角可开启「考试模式」。</p>
      </section>
    </template>

    <!-- ========== 计划与本地存档 ========== -->
    <template v-else-if="tab === 'settings' && settings">
      <form class="card panel-block" @submit.prevent="saveSettings">
        <h2>学习计划与背词偏好</h2>
        <div class="form-grid">
          <label class="field">
            <span>六级考试日期</span>
            <input v-model="form.exam_date" type="date" class="input" />
          </label>
          <label class="field">
            <span>每日新词目标（1–200）</span>
            <input v-model.number="form.daily_words" type="number" min="1" max="200" required class="input" />
          </label>
          <label class="field">
            <span>每日复习上限（10–500）</span>
            <input v-model.number="form.daily_review_limit" type="number" min="10" max="500" required class="input" />
          </label>
          <label class="field">
            <span>新词出题顺序</span>
            <select v-model="form.new_word_order" class="select">
              <option value="exam_freq">真题考频优先（先背近 3 年常考词）</option>
              <option value="random">同层内随机（避免按字母序猜词）</option>
            </select>
          </label>
        </div>

        <label class="switch-row">
          <input v-model="form.auto_pronounce" type="checkbox" />
          <span>背单词切入新卡片时自动播放英语朗读</span>
        </label>

        <div class="form-foot">
          <button type="submit" class="btn btn-primary" :disabled="saving">
            {{ saving ? '保存中…' : '保存计划设置' }}
          </button>
        </div>
      </form>

      <section class="card panel-block">
        <h2>本地存档与词表导入</h2>
        <p class="path-info">当前存档路径：<code>{{ settings.data_path }}</code></p>
        <p v-if="settings.imported_words_count" class="muted-tip">
          已导入自定义扩展词 {{ settings.imported_words_count }} 个（重置进度时保留）。
        </p>

        <div class="data-actions">
          <button class="btn" :disabled="busyData" @click="downloadBackup">
            <Icon name="download" :size="15" /> 导出 JSON 备份
          </button>
          <button class="btn" :disabled="busyData || !!activeExam" @click="backupInput.click()">
            <Icon name="upload" :size="15" /> 恢复备份 / 导入旧版存档
          </button>
          <input ref="backupInput" hidden type="file" accept=".json" @change="onPickBackup" />

          <button v-if="settings.legacy_path" class="btn btn-soft" :disabled="busyData || !!activeExam" @click="importLegacy">
            一键迁入旧版 progress.json
          </button>

          <button class="btn" :disabled="busyData" @click="csvInput.click()">
            <Icon name="upload" :size="15" /> 导入自定义单词 CSV
          </button>
          <input ref="csvInput" hidden type="file" accept=".csv" @change="onPickWordsCsv" />

          <button class="btn btn-danger" :disabled="busyData || !!activeExam" @click="confirmReset = true">
            重置学习记录
          </button>
        </div>

        <p class="csv-tip">
          自定义词表 CSV 表头格式：<code>word,phonetic,pos,meaning,example,example_zh</code>（word 和 meaning 必填）。
        </p>

        <!-- 内联恢复确认 -->
        <div v-if="pendingRestore" class="inline-confirm">
          <span>确定使用「<strong>{{ pendingRestore.name }}</strong>」替换当前学习进度吗？（操作前会自动备份现有存档）</span>
          <button class="btn btn-primary btn-sm" :disabled="busyData" @click="confirmRestoreBackup">确认恢复</button>
          <button class="btn btn-ghost btn-sm" @click="pendingRestore = null">取消</button>
        </div>

        <!-- 内联重置确认 -->
        <div v-if="confirmReset" class="inline-confirm danger">
          <span>确定清空所有背词与阅读进度吗？操作前会在同目录自动留存备份，设置和自定义词会保留。</span>
          <button class="btn btn-danger btn-sm" :disabled="busyData" @click="executeReset">确认重置</button>
          <button class="btn btn-ghost btn-sm" @click="confirmReset = false">取消</button>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.stats-page {
  max-width: 1120px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.page-head h1 {
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ink);
}

.sub {
  margin-top: 6px;
  font-size: 14px;
  color: var(--muted);
}

.seg-tabs {
  display: flex;
  align-items: center;
  gap: 26px;
  border-bottom: 1px solid var(--border);
}

.seg-btn {
  padding: 8px 0 12px;
  font-size: 14px;
  font-weight: 500;
  color: var(--muted);
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
  transition: color 0.15s ease, border-color 0.15s ease;
}

.seg-btn:hover {
  color: var(--ink);
}

.seg-btn.active {
  color: var(--ink);
  font-weight: 600;
  border-bottom-color: var(--ink);
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.kpi-card {
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.kpi-label {
  font-size: 12.5px;
  color: var(--muted);
}

.kpi-val {
  font-size: 32px;
  font-weight: 400;
  letter-spacing: -0.02em;
  line-height: 1.1;
  color: var(--ink);
}

.kpi-val small {
  font-size: 16px;
  color: var(--muted);
}

.kpi-note {
  font-size: 12.5px;
  color: var(--muted);
}

.panel-block {
  padding: 22px 26px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.panel-block h2 {
  font-size: 16px;
  font-weight: 700;
  color: var(--ink);
}

.stack-bar {
  height: 8px;
  border-radius: 4px;
  overflow: hidden;
  display: flex;
  gap: 2px;
  background: var(--surface-subtle);
}

.stack-seg {
  height: 100%;
  border-radius: 4px;
  transition: width 0.25s ease;
}

.dist-legend {
  display: flex;
  align-items: center;
  gap: 24px;
  flex-wrap: wrap;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 13px;
  color: var(--ink-secondary);
}

.legend-item strong {
  color: var(--ink);
  font-weight: 600;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  border: 1px solid var(--border);
}

.two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.kind-list,
.weak-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.kind-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  font-size: 13.5px;
  margin-bottom: 7px;
}

.kind-head span {
  color: var(--muted);
}

.weak-item {
  padding: 4px 0 4px 14px;
  border-left: 3px solid var(--amber);
}

.weak-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 4px;
}

.weak-count {
  font-size: 12.5px;
  color: var(--amber);
  font-weight: 600;
}

.weak-item p {
  font-size: 13px;
  color: var(--ink-secondary);
  line-height: 1.6;
}

.muted-tip {
  font-size: 13.5px;
  color: var(--muted);
}

.table-wrap {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}

.data-table th,
.data-table td {
  text-align: left;
  padding: 11px 12px;
  border-bottom: 1px solid var(--border);
}

.data-table th {
  color: var(--muted);
  font-weight: 500;
  font-size: 12px;
}

.data-table .col-num {
  text-align: right;
}

.muted-cell {
  color: var(--muted);
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: var(--ink-secondary);
}

.switch-row {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: var(--ink);
  cursor: pointer;
}

.switch-row input {
  accent-color: var(--ink);
}

.form-foot {
  display: flex;
  justify-content: flex-start;
}

.path-info {
  font-size: 13px;
  color: var(--muted);
}

.path-info code,
.csv-tip code {
  padding: 2px 7px;
  border-radius: 5px;
  background: var(--surface-subtle);
  font-size: 12.5px;
  color: var(--ink);
}

.data-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.csv-tip {
  font-size: 12.5px;
  color: var(--muted);
}

.inline-confirm {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--amber);
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.inline-confirm.danger {
  border-left-color: var(--red);
}

@media (max-width: 900px) {
  .kpi-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .two-col,
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
