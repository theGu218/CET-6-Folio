<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import Icon from './components/Icon.vue'
import HomeView from './views/HomeView.vue'
import VocabView from './views/VocabView.vue'
import ReadingView from './views/ReadingView.vue'
import StatsSettingsView from './views/StatsSettingsView.vue'
import { api, readOverview } from './api.js'

const navItems = [
  { key: 'home', label: '今日学习', icon: 'home' },
  { key: 'vocab', label: '核心背词', icon: 'vocab' },
  { key: 'reading', label: '真题阅读', icon: 'reading' },
  { key: 'stats', label: '统计与设置', icon: 'stats' },
]

const page = ref('home')
const sidebarCollapsed = ref(false)
const dashboard = ref(null)
const loading = ref(true)
const error = ref('')

// 页面跳转参数
const vocabInitialMode = ref('')
const readingParams = ref({ passageId: '', view: '', sentence: '' })
const statsInitialTab = ref('stats')
const activeExam = ref(null)
const autoPronounce = ref(true)

// 全局 Toast
const toast = ref({ show: false, text: '', type: 'info' })
let toastTimer = null
function showToast(text, type = 'info') {
  toast.value = { show: true, text, type }
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toast.value.show = false
  }, 3000)
}

function applyPage(nextKey) {
  const valid = navItems.some((n) => n.key === nextKey)
  const resolved = valid ? nextKey : 'home'
  const prev = page.value
  page.value = resolved
  // 进入真题阅读工作台时默认收起侧栏，离开时自动恢复展开
  if (resolved === 'reading' && prev !== 'reading') {
    sidebarCollapsed.value = true
  } else if (resolved !== 'reading' && prev === 'reading') {
    sidebarCollapsed.value = false
  }
  const item = navItems.find((n) => n.key === resolved)
  document.title = `CET-6 Folio · ${item?.label || '六级精读'}`
}

function syncHash() {
  const raw = location.hash.replace(/^#\/?/, '') || 'home'
  applyPage(raw)
}

function navigate(target, params = {}) {
  if (target === 'vocab') {
    vocabInitialMode.value = params.mode || ''
  } else if (target === 'reading') {
    readingParams.value = {
      passageId: params.passageId || '',
      view: params.view || '',
      sentence: params.sentence || '',
    }
  } else if (target === 'stats') {
    statsInitialTab.value = params.tab || 'stats'
  }
  if (location.hash !== `#/${target}`) {
    location.hash = `#/${target}`
  } else {
    applyPage(target)
  }
  if (target === 'home') refreshDashboard()
}

function isDayStudied(day) {
  return Boolean((day?.minutes || 0) > 0 || (day?.words || 0) > 0 || (day?.questions || 0) > 0)
}

async function refreshDashboard() {
  error.value = ''
  try {
    const res = await readOverview()
    dashboard.value = res.dashboard
    activeExam.value = res.dashboard.reading?.active_exam || null
    autoPronounce.value = Boolean(res.dashboard.plan?.auto_pronounce ?? true)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function onToggleAutoPronounce(val) {
  autoPronounce.value = val
  try {
    const cfg = await api.getSettings()
    await api.updateSettings({
      exam_date: cfg.exam_date || '',
      daily_words: cfg.daily_words,
      daily_review_limit: cfg.daily_review_limit,
      new_word_order: cfg.new_word_order || 'random',
      auto_pronounce: val,
    })
    showToast(val ? '已开启自动朗读' : '已关闭自动朗读')
  } catch (err) {
    showToast(err.message, 'error')
  }
}

function onOpenReadingFromVocab(payload = {}) {
  navigate('reading', {
    passageId: payload.passageId || '',
    sentence: payload.sentence || '',
  })
}

// 前台专注学习 1 分钟轻量上报
let activeSeconds = 0
let lastInputAt = Date.now()
let tickTimer = null
function markActive() {
  lastInputAt = Date.now()
}

const activeEvents = ['keydown', 'pointerdown', 'wheel']

onMounted(() => {
  syncHash()
  window.addEventListener('hashchange', syncHash)
  activeEvents.forEach((ev) => window.addEventListener(ev, markActive, { passive: true }))
  refreshDashboard()

  tickTimer = setInterval(async () => {
    if (document.hidden || !document.hasFocus()) return
    if (Date.now() - lastInputAt > 120000) return
    if (!['vocab', 'reading'].includes(page.value)) return
    activeSeconds += 1
    if (activeSeconds >= 60) {
      activeSeconds = 0
      try {
        const res = await api.tickActivity()
        if (dashboard.value) {
          dashboard.value.today.minutes = res.minutes_today
          dashboard.value.streak = res.streak
        }
      } catch {
        // 心跳上报失败不影响当前学习
      }
    }
  }, 1000)
})

onUnmounted(() => {
  window.removeEventListener('hashchange', syncHash)
  activeEvents.forEach((ev) => window.removeEventListener(ev, markActive))
  clearInterval(tickTimer)
  clearTimeout(toastTimer)
})
</script>

<template>
  <div class="app-layout" :class="{ collapsed: sidebarCollapsed }">
    <!-- 左侧暖纸可收起导航栏 -->
    <aside class="sidebar">
      <div class="sidebar-top">
        <a class="brand" href="#/home" @click.prevent="navigate('home')">
          <div class="brand-logo" aria-hidden="true">6</div>
          <div v-if="!sidebarCollapsed" class="brand-text">
            <strong>CET-6 Folio</strong>
            <small>六级词汇·真题精读</small>
          </div>
        </a>
        <button
          class="collapse-btn"
          :title="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
          :aria-label="sidebarCollapsed ? '展开侧边栏' : '收起侧边栏'"
          @click="sidebarCollapsed = !sidebarCollapsed"
        >
          <Icon name="sidebar" :size="16" />
        </button>
      </div>

      <nav class="nav-list" aria-label="主导航">
        <button
          v-for="item in navItems"
          :key="item.key"
          class="nav-item"
          :class="{ active: page === item.key }"
          :title="sidebarCollapsed ? item.label : ''"
          @click="navigate(item.key)"
        >
          <Icon :name="item.icon" :size="18" />
          <span :class="{ 'sr-only': sidebarCollapsed }">{{ item.label }}</span>
        </button>
      </nav>

      <div class="sidebar-bottom">
        <button
          v-if="activeExam"
          class="exam-alert-pill"
          @click="navigate('reading', { passageId: activeExam.passage_id })"
        >
          <Icon name="clock" :size="15" />
          <span :class="{ 'sr-only': sidebarCollapsed }">考试计时中 · 返回</span>
        </button>

        <div v-if="dashboard" class="streak-panel" :title="`连续学习 ${dashboard.streak} 天`">
          <template v-if="!sidebarCollapsed">
            <div class="streak-line">
              <span>连续学习</span>
              <strong class="num">{{ dashboard.streak }}</strong>
              <span>天</span>
            </div>
            <div v-if="dashboard.weekly?.length === 7" class="streak-bars" aria-hidden="true">
              <span
                v-for="(day, idx) in dashboard.weekly"
                :key="day.date"
                class="streak-bar"
                :class="{
                  today: idx === 6,
                  done: idx !== 6 && isDayStudied(day),
                }"
              ></span>
            </div>
          </template>
          <div v-else class="streak-mini">
            <Icon name="flame" :size="15" />
            <strong class="num">{{ dashboard.streak }}</strong>
          </div>
        </div>
      </div>
    </aside>

    <!-- 主工作区 -->
    <main class="main-stage" :class="{ 'is-reading': page === 'reading' }">
      <section v-if="error && !dashboard" class="card err-box">
        <Icon name="alert" :size="28" class="err-icon" />
        <h2>暂时无法连接本地学习服务</h2>
        <p>{{ error }}</p>
        <button class="btn btn-primary" @click="refreshDashboard">重新连接</button>
      </section>

      <div v-else-if="loading && !dashboard" class="loading-stage">
        正在载入学习工作台…
      </div>

      <template v-else-if="dashboard">
        <HomeView
          v-if="page === 'home'"
          :dashboard="dashboard"
          @navigate="navigate"
          @refresh="refreshDashboard"
          @toast="showToast"
        />
        <VocabView
          v-else-if="page === 'vocab'"
          :initial-mode="vocabInitialMode"
          :auto-pronounce="autoPronounce"
          @open-reading="onOpenReadingFromVocab"
          @toggle-auto-pronounce="onToggleAutoPronounce"
          @toast="showToast"
        />
        <ReadingView
          v-else-if="page === 'reading'"
          :key="`${readingParams.passageId}:${readingParams.view}:${readingParams.sentence}`"
          :initial-passage-id="readingParams.passageId"
          :initial-view="readingParams.view"
          :initial-sentence="readingParams.sentence"
          :sidebar-collapsed="sidebarCollapsed"
          @toggle-sidebar="sidebarCollapsed = !sidebarCollapsed"
          @exam-status="(ex) => (activeExam = ex)"
          @toast="showToast"
        />
        <StatsSettingsView
          v-else
          :initial-tab="statsInitialTab"
          :active-exam="activeExam"
          @settings-updated="(cfg) => { autoPronounce = Boolean(cfg.auto_pronounce); refreshDashboard() }"
          @data-changed="refreshDashboard"
          @toast="showToast"
        />
      </template>
    </main>

    <!-- 轻量提示 Toast -->
    <transition name="toast-fade">
      <div v-if="toast.show" class="toast" :class="toast.type" role="status">
        {{ toast.text }}
      </div>
    </transition>
  </div>
</template>

<style scoped>
.app-layout {
  min-height: 100vh;
  display: flex;
}

.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  width: var(--sidebar-width);
  background: var(--bg);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  padding: 28px 18px 22px;
  transition: width 0.2s ease, padding 0.2s ease;
  z-index: 20;
}

.app-layout.collapsed .sidebar {
  width: var(--sidebar-rail);
  padding: 22px 12px 20px;
}

.sidebar-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 22px;
}

.app-layout.collapsed .sidebar-top {
  flex-direction: column;
  gap: 12px;
  padding-bottom: 18px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}

.brand-logo {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--ink);
  color: var(--surface);
  display: grid;
  place-items: center;
  font-family: var(--font-serif);
  font-style: italic;
  font-size: 19px;
  line-height: 1;
  position: relative;
  flex: none;
  padding-bottom: 2px;
}

.brand-logo::after {
  content: "";
  position: absolute;
  left: 7px;
  right: 7px;
  bottom: 6px;
  height: 3px;
  border-radius: 2px;
  background: var(--marker);
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.brand-text strong {
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ink);
  line-height: 1.2;
  white-space: nowrap;
}

.brand-text small {
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--muted);
  white-space: nowrap;
}

.collapse-btn {
  width: 28px;
  height: 28px;
  border-radius: var(--radius-sm);
  color: var(--muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.collapse-btn:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

.nav-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-item {
  width: 100%;
  height: 40px;
  padding: 0 12px;
  border-radius: 9px;
  border: 1px solid transparent;
  display: flex;
  align-items: center;
  gap: 11px;
  font-size: 14px;
  font-weight: 500;
  color: var(--ink-secondary);
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
  white-space: nowrap;
  position: relative;
}

.app-layout.collapsed .nav-item {
  padding: 0;
  justify-content: center;
}

.nav-item:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

.nav-item.active {
  background: var(--surface);
  border-color: var(--border);
  box-shadow: var(--shadow-sm);
  color: var(--ink);
  font-weight: 600;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.sidebar-bottom {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
}

.exam-alert-pill {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 9px;
  background: var(--surface);
  color: var(--red);
  border: 1px solid var(--red-border);
  font-size: 12.5px;
  font-weight: 600;
  transition: background-color 0.15s ease;
}

.exam-alert-pill:hover {
  background: var(--red-soft);
}

.streak-panel {
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding: 2px 4px;
}

.streak-line {
  display: flex;
  align-items: baseline;
  gap: 4px;
  font-size: 13px;
  color: var(--ink-secondary);
}

.streak-line strong {
  font-size: 18px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1;
}

.streak-bars {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 5px;
}

.streak-bar {
  height: 6px;
  border-radius: 3px;
  background: var(--border);
}

.streak-bar.done {
  background: var(--ink);
}

.streak-bar.today {
  background: var(--marker);
}

.streak-mini {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  color: var(--ink-secondary);
  font-size: 13px;
}

.main-stage {
  flex: 1;
  min-width: 0;
  margin-left: var(--sidebar-width);
  padding: 38px 48px;
  transition: margin-left 0.2s ease, padding 0.2s ease;
}

.main-stage.is-reading {
  padding: 20px 28px;
}

.app-layout.collapsed .main-stage {
  margin-left: var(--sidebar-rail);
}

.loading-stage,
.err-box {
  max-width: 460px;
  margin: 80px auto;
  padding: 36px;
  text-align: center;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.err-box {
  border-color: var(--red-border);
}

.err-icon {
  color: var(--red);
}

.toast {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 80;
  padding: 10px 18px;
  border-radius: var(--radius-md);
  background: var(--ink);
  color: var(--surface);
  font-size: 13.5px;
  font-weight: 500;
  box-shadow: var(--shadow-float);
}

.toast.error {
  background: var(--red);
}

.toast-fade-enter-active,
.toast-fade-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.toast-fade-enter-from,
.toast-fade-leave-to {
  opacity: 0;
  transform: translateY(4px);
}

@media (max-width: 820px) {
  .sidebar {
    width: var(--sidebar-rail);
    padding: 18px 10px;
  }
  .main-stage {
    margin-left: var(--sidebar-rail);
    padding: 20px;
  }
}
</style>
