<script setup>
import { computed, ref } from 'vue'
import Icon from '../components/Icon.vue'
import { api } from '../api.js'
import { reviewTargetToday } from '../utils/text.js'

const props = defineProps({
  dashboard: { type: Object, required: true },
})

const emit = defineEmits(['navigate', 'refresh', 'toast'])

const importingLegacy = ref(false)

const today = computed(() => props.dashboard.today)
const plan = computed(() => props.dashboard.plan)
const vocab = computed(() => props.dashboard.vocab)
const reading = computed(() => props.dashboard.reading)
const weekly = computed(() => props.dashboard.weekly || [])

const reviewTarget = computed(() => reviewTargetToday(vocab.value, today.value))
const reviewPercent = computed(() =>
  reviewTarget.value ? Math.min(100, Math.round((vocab.value.reviews_today / reviewTarget.value) * 100)) : 100,
)
const newPercent = computed(() =>
  today.value.new_words_target
    ? Math.min(100, Math.round((vocab.value.new_today / today.value.new_words_target) * 100))
    : 0,
)

const peakMinutes = computed(() => Math.max(...weekly.value.map((d) => d.minutes), 0))
const startedToday = computed(
  () => vocab.value.session_done > 0 || vocab.value.new_today > 0 || vocab.value.reviews_today > 0,
)

const recentProgressPercent = computed(() => {
  const r = reading.value.recent
  if (!r || !r.total) return 0
  return Math.min(100, Math.round((r.done / r.total) * 100))
})

async function importLegacyNow() {
  if (importingLegacy.value) return
  importingLegacy.value = true
  try {
    await api.importLegacy()
    emit('toast', '已成功迁入旧版学习记录！')
    emit('refresh')
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    importingLegacy.value = false
  }
}
</script>

<template>
  <div class="home-page">
    <!-- 顶部栏 -->
    <header class="page-head">
      <div>
        <h1 class="page-title">今日学习</h1>
        <p class="page-sub">{{ today.date }} · 已专注 {{ today.minutes }} 分钟 · 背词 {{ today.words }} 次 · 阅读 {{ today.questions }} 题</p>
      </div>
      <div class="head-right">
        <button class="countdown-pill" @click="emit('navigate', 'stats', { tab: 'settings' })">
          <Icon name="calendar" :size="16" />
          <template v-if="plan.days_left !== null && plan.days_left > 0">
            距六级考试 <strong>{{ plan.days_left }}</strong> 天
          </template>
          <template v-else-if="plan.days_left === 0">
            <strong>今天考试，沉着发挥！</strong>
          </template>
          <template v-else>
            设置六级考试日期
          </template>
        </button>
      </div>
    </header>

    <!-- 检测到旧版存档提示 -->
    <div v-if="dashboard.legacy_available" class="legacy-banner">
      <div class="legacy-text">
        <Icon name="sparkles" :size="18" />
        <span>检测到本机存在旧版 CET-6 Coach 学习记录，可一键迁入当前 3.0 存档（原旧版文件不受影响）。</span>
      </div>
      <button class="btn btn-primary btn-sm" :disabled="importingLegacy" @click="importLegacyNow">
        {{ importingLegacy ? '迁入中…' : '一键迁入旧记录' }}
      </button>
    </div>

    <!-- 主卡：核心背词 -->
    <section class="hero-card card">
      <div class="hero-main">
        <div class="hero-top">
          <span class="badge badge-primary">墨墨式间隔复习</span>
          <span v-if="vocab.wrong > 0" class="badge badge-amber">{{ vocab.wrong }} 个待强化错词</span>
          <span v-if="plan.suggested_daily" class="hint-chip">
            剩余 {{ plan.core_left }} 个高频词 · 建议每日 {{ plan.suggested_daily }} 词
          </span>
        </div>
        <h2>核心背词</h2>
        <p class="hero-desc">先巩固到期旧词与错词，再稳步推进高频新词，结合近三年六级真题原句加深记忆。</p>

        <div class="progress-grid">
          <div class="prog-item">
            <div class="prog-head">
              <span>到期复习</span>
              <strong>{{ reviewTarget ? `${vocab.reviews_today} / ${reviewTarget}` : '今日无到期词' }}</strong>
            </div>
            <div class="progress-track">
              <div class="progress-fill" :style="{ width: reviewPercent + '%' }"></div>
            </div>
          </div>

          <div class="prog-item">
            <div class="prog-head">
              <span>今日新词</span>
              <strong>{{ vocab.new_today }} / {{ today.new_words_target }}</strong>
            </div>
            <div class="progress-track">
              <div class="progress-fill green" :style="{ width: newPercent + '%' }"></div>
            </div>
          </div>
        </div>

        <div class="hero-actions">
          <button class="btn btn-primary btn-lg" @click="emit('navigate', 'vocab', { mode: 'daily' })">
            {{ !vocab.has_current ? '查看本轮总结' : startedToday ? '继续今日背词' : '开始今日背词' }}
            <Icon name="arrowRight" :size="17" />
          </button>
          <button
            v-if="vocab.wrong > 0"
            class="btn btn-soft"
            @click="emit('navigate', 'vocab', { mode: 'wrong' })"
          >
            专攻错词 ({{ vocab.wrong }})
          </button>
          <button
            v-if="vocab.starred > 0"
            class="btn btn-ghost"
            @click="emit('navigate', 'vocab', { mode: 'star' })"
          >
            复习生词本 ({{ vocab.starred }})
          </button>
        </div>
      </div>

      <!-- 清爽纯矢量几何装饰，告别拉伸变形大图 -->
      <div class="hero-visual" aria-hidden="true">
        <svg viewBox="0 0 260 210" fill="none">
          <defs>
            <linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#dbeafe" />
              <stop offset="100%" stop-color="#e0e7ff" />
            </linearGradient>
            <linearGradient id="g2" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#4c6ef5" />
              <stop offset="100%" stop-color="#3b5bdb" />
            </linearGradient>
          </defs>
          <circle cx="196" cy="54" r="46" fill="url(#g1)" opacity="0.85" />
          <circle cx="72" cy="158" r="32" fill="#e0e7ff" opacity="0.6" />
          <rect x="34" y="42" width="166" height="122" rx="16" fill="#ffffff" stroke="#dbe4ff" stroke-width="2" />
          <rect x="54" y="66" width="84" height="12" rx="6" fill="url(#g2)" />
          <rect x="54" y="88" width="124" height="8" rx="4" fill="#e2e8f0" />
          <rect x="54" y="104" width="102" height="8" rx="4" fill="#eef2ff" />
          <rect x="54" y="128" width="38" height="18" rx="6" fill="#dcfce7" />
          <rect x="98" y="128" width="38" height="18" rx="6" fill="#fef3c7" />
          <rect x="142" y="128" width="38" height="18" rx="6" fill="#ffe4e6" />
        </svg>
        <div class="hero-stat-float">
          <span>已掌握词量</span>
          <strong>{{ vocab.mastered }} <small>/ {{ vocab.total }}</small></strong>
        </div>
      </div>
    </section>

    <!-- 下方双栏：真题阅读 + 近 7 天学习节奏 -->
    <div class="lower-grid">
      <section class="card sub-card">
        <div class="sub-head">
          <div>
            <h3>真题阅读精读</h3>
            <p class="sub-meta">已完成 {{ reading.completed }} / {{ reading.total }} 套真题 · 待重练错题 {{ reading.mistakes }} 道</p>
          </div>
          <span v-if="reading.active_exam" class="badge badge-red">考试计时中</span>
        </div>

        <div v-if="reading.recent" class="recent-box">
          <div class="recent-label">{{ reading.recent.exam_label }}</div>
          <div class="recent-title">{{ reading.recent.title }}</div>
          <div class="prog-head" style="margin-top: 10px">
            <span>本篇进度</span>
            <strong>{{ reading.recent.done }} / {{ reading.recent.total }} 题</strong>
          </div>
          <div class="progress-track">
            <div class="progress-fill" :style="{ width: recentProgressPercent + '%' }"></div>
          </div>
        </div>

        <div class="sub-actions">
          <button
            class="btn"
            :class="reading.active_exam ? 'btn-danger' : 'btn-primary'"
            @click="emit('navigate', 'reading', { passageId: reading.recent?.passage_id })"
          >
            {{
              reading.active_exam
                ? '返回计时考试'
                : reading.recent?.done
                  ? '继续精读本篇'
                  : '开始真题阅读'
            }}
            <Icon name="arrowRight" :size="16" />
          </button>
          <button class="btn" @click="emit('navigate', 'reading', { view: 'papers' })">
            全部 18 套真题
          </button>
          <button
            v-if="reading.mistakes > 0"
            class="btn btn-ghost"
            @click="emit('navigate', 'reading', { view: 'mistakes' })"
          >
            错题本 ({{ reading.mistakes }})
          </button>
        </div>
      </section>

      <section class="card sub-card">
        <div class="sub-head">
          <div>
            <h3>近 7 天学习节奏</h3>
            <p class="sub-meta">前台专注背词与阅读自动按分钟累计</p>
          </div>
          <span class="streak-pill">
            <Icon name="flame" :size="15" />
            连续 <strong>{{ dashboard.streak }}</strong> 天
          </span>
        </div>

        <div class="week-chart">
          <div v-if="!peakMinutes" class="chart-empty">
            专注学习满 1 分钟后，这里会自动绘出你的每日学习曲线
          </div>
          <div class="bars-row">
            <div
              v-for="(day, idx) in weekly"
              :key="day.date"
              class="bar-col"
              :class="{ today: idx === weekly.length - 1 }"
              :title="`${day.date}：学习 ${day.minutes} 分钟，背词 ${day.words} 次，阅读 ${day.questions} 题`"
            >
              <span class="bar-val">{{ day.minutes ? day.minutes + 'm' : '' }}</span>
              <div class="bar-well">
                <div
                  class="bar-stick"
                  :style="{ height: peakMinutes ? Math.max(day.minutes ? 10 : 0, Math.round((day.minutes / peakMinutes) * 100)) + '%' : '0%' }"
                ></div>
              </div>
              <span class="bar-day">{{ idx === weekly.length - 1 ? '今' : day.label }}</span>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.home-page {
  max-width: 1120px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.page-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.page-title {
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.page-sub {
  margin-top: 4px;
  font-size: 13.5px;
  color: var(--muted);
}

.countdown-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 8px 14px;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
  font-size: 13.5px;
  color: var(--ink-secondary);
  transition: border-color 0.15s ease, color 0.15s ease;
}

.countdown-pill:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.countdown-pill strong {
  color: var(--primary);
  font-size: 15px;
}

.legacy-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 18px;
  border-radius: var(--radius-md);
  background: var(--primary-soft);
  border: 1px solid #c7d2fe;
  font-size: 13.5px;
  color: var(--ink-secondary);
  flex-wrap: wrap;
}

.legacy-text {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #1e3a8a;
}

.hero-card {
  display: grid;
  grid-template-columns: 1fr 270px;
  gap: 28px;
  padding: 28px 30px;
  background: linear-gradient(135deg, #ffffff 55%, #f5f8ff 100%);
  align-items: center;
}

.hero-top {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.hint-chip {
  font-size: 12.5px;
  color: var(--muted);
}

.hero-main h2 {
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.015em;
}

.hero-desc {
  margin-top: 6px;
  font-size: 14px;
  color: var(--muted);
}

.progress-grid {
  margin-top: 20px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  max-width: 540px;
}

.prog-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  font-size: 13px;
  color: var(--muted);
  margin-bottom: 6px;
}

.prog-head strong {
  color: var(--ink);
  font-weight: 700;
}

.hero-actions {
  margin-top: 22px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.hero-visual {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.hero-visual svg {
  width: 100%;
  max-width: 250px;
  height: auto;
}

.hero-stat-float {
  margin-top: -12px;
  padding: 8px 16px;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 12.5px;
  color: var(--muted);
}

.hero-stat-float strong {
  font-size: 16px;
  color: var(--primary);
}

.hero-stat-float small {
  font-size: 12px;
  font-weight: 500;
  color: var(--muted);
}

.lower-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
}

.sub-card {
  padding: 22px 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.sub-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.sub-head h3 {
  font-size: 16.5px;
  font-weight: 700;
}

.sub-meta {
  margin-top: 3px;
  font-size: 13px;
  color: var(--muted);
}

.recent-box {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
  border: 1px solid var(--border);
}

.recent-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--primary);
}

.recent-title {
  margin-top: 2px;
  font-size: 15px;
  font-weight: 700;
  color: var(--ink);
}

.sub-actions {
  margin-top: auto;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.streak-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--amber-soft);
  color: var(--amber);
  font-size: 12.5px;
  font-weight: 600;
}

.week-chart {
  position: relative;
  flex: 1;
  min-height: 156px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
}

.chart-empty {
  position: absolute;
  inset: 0 0 28px 0;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  font-size: 13px;
  color: var(--muted);
  pointer-events: none;
}

.bars-row {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 10px;
  height: 150px;
  align-items: end;
}

.bar-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  height: 100%;
  gap: 6px;
}

.bar-val {
  height: 16px;
  font-size: 11px;
  color: var(--muted);
}

.bar-well {
  flex: 1;
  width: 100%;
  max-width: 30px;
  border-radius: 6px;
  background: #f1f5f9;
  display: flex;
  align-items: flex-end;
  overflow: hidden;
}

.bar-stick {
  width: 100%;
  border-radius: 6px 6px 2px 2px;
  background: #b6c8fb;
  transition: height 0.3s ease;
}

.bar-col.today .bar-stick {
  background: var(--primary);
}

.bar-day {
  font-size: 12px;
  color: var(--muted);
}

.bar-col.today .bar-day {
  color: var(--primary);
  font-weight: 700;
}

@media (max-width: 920px) {
  .hero-card {
    grid-template-columns: 1fr;
  }
  .hero-visual {
    display: none;
  }
  .lower-grid {
    grid-template-columns: 1fr;
  }
}
</style>
