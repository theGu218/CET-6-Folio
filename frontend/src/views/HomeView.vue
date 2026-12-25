<script setup>
import { computed, ref } from 'vue'
import Icon from '../components/Icon.vue'
import { api } from '../api.js'
import {
  formatChineseDate,
  formatMinutesLabel,
  greetingPeriod,
  reviewTargetToday,
} from '../utils/text.js'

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

const formattedDate = computed(() => formatChineseDate(today.value.date))
const periodText = computed(() => greetingPeriod())

const reviewTarget = computed(() => reviewTargetToday(vocab.value, today.value))
const reviewLeft = computed(() => Math.max(0, reviewTarget.value - (vocab.value.reviews_today || 0)))
const newLeft = computed(() => Math.max(0, (today.value.new_words_target || 0) - (vocab.value.new_today || 0)))
const totalRemaining = computed(() => reviewLeft.value + newLeft.value)

const totalTargetToday = computed(() => reviewTarget.value + (today.value.new_words_target || 0))
const totalDoneToday = computed(() => (vocab.value.reviews_today || 0) + (vocab.value.new_today || 0))

const reviewBarWidth = computed(() =>
  totalTargetToday.value ? Math.min(100, (vocab.value.reviews_today / totalTargetToday.value) * 100) : 0,
)
const newBarWidth = computed(() =>
  totalTargetToday.value ? Math.min(100 - reviewBarWidth.value, (vocab.value.new_today / totalTargetToday.value) * 100) : 0,
)

const subtitleLine = computed(() => {
  if (totalRemaining.value === 0) {
    return '今日计划词量已全部完成，可以去做一篇真题阅读巩固语境。'
  }
  const parts = []
  if (reviewLeft.value > 0) parts.push(`到期复习还差 ${reviewLeft.value} 个`)
  if (newLeft.value > 0) parts.push(`新词还差 ${newLeft.value} 个`)
  return `${parts.join('，')}。先复习，再学新词。`
})

const masteredPercent = computed(() =>
  vocab.value.total ? Math.round((vocab.value.mastered / vocab.value.total) * 100) : 0,
)

// 严格基于现有接口字段：不把“待复习”误标为“未学”
const vocabTotal = computed(() => vocab.value.total || 1)
const hasLearning = computed(() => typeof vocab.value.learning === 'number')
const otherVocabCount = computed(() =>
  Math.max(
    0,
    (vocab.value.total || 0) -
      (vocab.value.mastered || 0) -
      (hasLearning.value ? vocab.value.learning : 0) -
      (vocab.value.reduced || 0),
  ),
)
const masteredBarPct = computed(() => Math.min(100, ((vocab.value.mastered || 0) / vocabTotal.value) * 100))
const learningBarPct = computed(() =>
  hasLearning.value ? Math.min(100 - masteredBarPct.value, (vocab.value.learning / vocabTotal.value) * 100) : 0,
)

const peakMinutes = computed(() => Math.max(...weekly.value.map((d) => d.minutes), 0))
const weeklyTotalMinutes = computed(() => weekly.value.reduce((sum, d) => sum + (d.minutes || 0), 0))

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
    <!-- 顶部问候与考期倒计时 -->
    <header class="page-head">
      <div class="head-left">
        <div class="date-row">
          <span class="date-text">{{ formattedDate }}</span>
          <span class="sep" aria-hidden="true">·</span>
          <h1 class="page-title">今日学习</h1>
        </div>
        <p class="greeting">
          <template v-if="totalRemaining > 0">
            {{ periodText }}好，今天还剩 <span class="num">{{ totalRemaining }}</span> 个词。
          </template>
          <template v-else>
            {{ periodText }}好，今天的词背完了。
          </template>
        </p>
        <p class="page-sub">{{ subtitleLine }}</p>
      </div>

      <button class="countdown-block" @click="emit('navigate', 'stats', { tab: 'settings' })">
        <template v-if="plan.days_left !== null && plan.days_left > 0">
          <span class="cd-label">距六级考试</span>
          <span class="cd-val"><strong class="num">{{ plan.days_left }}</strong> 天</span>
        </template>
        <template v-else-if="plan.days_left === 0">
          <span class="cd-label">六级考试</span>
          <span class="cd-today">今天考试，沉着发挥</span>
        </template>
        <template v-else>
          <span class="cd-label">备考倒排</span>
          <span class="cd-set">设置六级考试日期 →</span>
        </template>
      </button>
    </header>

    <!-- 旧版存档迁入横幅 -->
    <div v-if="dashboard.legacy_available" class="legacy-banner">
      <div class="legacy-text">
        <span>检测到本机存在旧版 CET-6 Coach 学习记录，可一键迁入当前 3.0 存档（原旧版文件不受影响）。</span>
      </div>
      <button class="btn btn-primary btn-sm" :disabled="importingLegacy" @click="importLegacyNow">
        {{ importingLegacy ? '迁入中…' : '一键迁入旧记录' }}
      </button>
    </div>

    <!-- 主卡：今日背词 + 右侧叠放索引卡 -->
    <section class="hero-card card">
      <div class="hero-main">
        <div class="hero-top">
          <h2>今日背词</h2>
          <span class="badge">间隔复习</span>
          <span v-if="plan.suggested_daily" class="hint-chip">
            剩余 {{ plan.core_left }} 个高频词 · 建议每日 {{ plan.suggested_daily }} 词
          </span>
        </div>

        <div class="hero-metrics">
          <div class="metric-col">
            <span class="metric-label"><i class="dot ink"></i>到期复习</span>
            <div class="metric-val num">
              <template v-if="reviewTarget">
                {{ vocab.reviews_today }}<small> / {{ reviewTarget }}</small>
              </template>
              <template v-else>
                0<small> / 0</small>
              </template>
            </div>
          </div>

          <div class="metric-col">
            <span class="metric-label"><i class="dot marker"></i>今日新词</span>
            <div class="metric-val num">
              {{ vocab.new_today }}<small> / {{ today.new_words_target }}</small>
            </div>
          </div>

          <div v-if="vocab.wrong > 0" class="metric-col">
            <span class="metric-label"><i class="dot red"></i>待强化错词</span>
            <div class="metric-val num">{{ vocab.wrong }}</div>
          </div>
        </div>

        <div class="combo-progress">
          <div class="combo-track">
            <div
              v-if="reviewBarWidth > 0"
              class="combo-seg ink"
              :style="{ width: reviewBarWidth + '%' }"
            ></div>
            <div
              v-if="newBarWidth > 0"
              class="combo-seg marker"
              :style="{ width: newBarWidth + '%' }"
            ></div>
          </div>
          <span class="combo-caption">
            今日进度 <span class="num">{{ totalDoneToday }} / {{ totalTargetToday }}</span>
          </span>
        </div>

        <div class="hero-actions">
          <button class="btn btn-primary btn-lg" @click="emit('navigate', 'vocab', { mode: 'daily' })">
            {{ !vocab.has_current ? '查看本轮总结' : startedToday ? '继续今日背词' : '开始今日背词' }}
            <Icon name="arrowRight" :size="17" />
          </button>
          <button
            v-if="vocab.wrong > 0"
            class="btn"
            @click="emit('navigate', 'vocab', { mode: 'wrong' })"
          >
            专攻错词 {{ vocab.wrong }}
          </button>
          <button
            v-if="vocab.starred > 0"
            class="btn btn-ghost"
            @click="emit('navigate', 'vocab', { mode: 'star' })"
          >
            生词本 {{ vocab.starred }}
          </button>
        </div>
      </div>

      <!-- 右侧：叠放的索引卡片 -->
      <div class="hero-deck">
        <span class="deck-kicker">词库卡片</span>
        <div class="index-stack">
          <div class="stack-card back-2" aria-hidden="true"></div>
          <div class="stack-card back-1" aria-hidden="true"></div>
          <div class="stack-card front">
            <span class="front-label">已掌握</span>
            <div class="front-num num">
              {{ vocab.mastered }}<small> / {{ vocab.total }}</small>
            </div>
            <div class="front-foot">
              <span>核心词库</span>
              <span class="num">{{ masteredPercent }}%</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 下排三卡：真题阅读 / 词库进度 / 近 7 天 -->
    <div class="lower-grid">
      <!-- 卡 1：真题阅读 -->
      <section class="card sub-card">
        <div class="sub-head">
          <span class="sub-kicker">真题阅读 · 上次读到</span>
          <span v-if="reading.active_exam" class="badge badge-red">考试计时中</span>
        </div>

        <div v-if="reading.recent" class="reading-body">
          <div class="recent-label">{{ reading.recent.exam_label }}</div>
          <div class="recent-title" :lang="reading.recent.kind === 'careful' ? 'en' : 'zh-CN'">
            {{ reading.recent.kind === 'careful' ? `仔细阅读 · ${reading.recent.title}` : reading.recent.title }}
          </div>
          <div class="prog-line">
            <span>本篇进度</span>
            <span class="num">{{ reading.recent.done }} / {{ reading.recent.total }} 题</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" :style="{ width: recentProgressPercent + '%' }"></div>
          </div>
        </div>
        <div v-else class="reading-body">
          <div class="recent-label">已完成 {{ reading.completed }} / {{ reading.total }} 套真题</div>
          <p class="sub-meta">2023–2025 年 18 套核对真题与逐题解析已就绪。</p>
        </div>

        <div class="sub-actions">
          <button
            class="btn btn-sm"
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
            <Icon name="arrowRight" :size="14" />
          </button>
          <button class="btn btn-ghost btn-sm" @click="emit('navigate', 'reading', { view: 'papers' })">
            全部 {{ reading.total }} 套
          </button>
          <button
            v-if="reading.mistakes > 0"
            class="btn btn-ghost btn-sm"
            @click="emit('navigate', 'reading', { view: 'mistakes' })"
          >
            错题 {{ reading.mistakes }}
          </button>
        </div>
      </section>

      <!-- 卡 2：词库进度（严格基于现有接口字段） -->
      <section class="card sub-card">
        <span class="sub-kicker">词库进度</span>
        <div class="vocab-big">
          <strong class="num">{{ vocab.mastered }}</strong>
          <span>/ {{ vocab.total }} 已掌握</span>
        </div>

        <div class="vocab-bar">
          <div
            v-if="masteredBarPct > 0"
            class="vseg green"
            :style="{ width: masteredBarPct + '%' }"
          ></div>
          <div
            v-if="learningBarPct > 0"
            class="vseg marker"
            :style="{ width: learningBarPct + '%' }"
          ></div>
        </div>

        <div class="vocab-legend">
          <div class="leg-row">
            <span><i class="dot green"></i>已掌握</span>
            <strong class="num">{{ vocab.mastered }}</strong>
          </div>
          <div v-if="hasLearning" class="leg-row">
            <span><i class="dot marker"></i>学习中</span>
            <strong class="num">{{ vocab.learning }}</strong>
          </div>
          <div v-if="vocab.reduced > 0" class="leg-row">
            <span><i class="dot ink"></i>已斩</span>
            <strong class="num">{{ vocab.reduced }}</strong>
          </div>
          <div class="leg-row">
            <span><i class="dot subtle"></i>待复习与未学</span>
            <strong class="num">{{ otherVocabCount }}</strong>
          </div>
        </div>
      </section>

      <!-- 卡 3：近 7 天学习时长 -->
      <section class="card sub-card">
        <div class="sub-head">
          <span class="sub-kicker">近 7 天</span>
        </div>
        <div class="week-sum">
          <strong class="num">{{ formatMinutesLabel(weeklyTotalMinutes) }}</strong>
        </div>

        <div class="week-chart">
          <div v-if="!peakMinutes" class="chart-empty">
            学满 1 分钟后自动记录
          </div>
          <div class="bars-row">
            <div
              v-for="(day, idx) in weekly"
              :key="day.date"
              class="bar-col"
              :class="{ today: idx === weekly.length - 1 }"
              :title="`${day.date}：学习 ${day.minutes} 分钟，背词 ${day.words} 次，阅读 ${day.questions} 题`"
            >
              <div class="bar-well">
                <div
                  class="bar-stick"
                  :style="{
                    height: peakMinutes
                      ? Math.max(day.minutes ? 12 : 0, Math.round((day.minutes / peakMinutes) * 100)) + '%'
                      : '0%',
                  }"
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
  gap: 22px;
}

.page-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
}

.date-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.date-text {
  font-size: 12px;
  color: var(--muted);
}

.sep {
  font-size: 12px;
  color: var(--border-strong);
}

.page-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.greeting {
  margin-top: 6px;
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.25;
  color: var(--ink);
}

.page-sub {
  margin-top: 6px;
  font-size: 14px;
  color: var(--ink-secondary);
}

.countdown-block {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  padding: 4px 2px;
  text-align: right;
  transition: opacity 0.15s ease;
}

.countdown-block:hover {
  opacity: 0.78;
}

.cd-label {
  font-size: 12px;
  color: var(--muted);
}

.cd-val {
  font-size: 15px;
  color: var(--ink-secondary);
  line-height: 1;
}

.cd-val strong {
  font-size: 48px;
  font-weight: 400;
  color: var(--ink);
  letter-spacing: -0.02em;
  margin-right: 4px;
}

.cd-today,
.cd-set {
  font-size: 15px;
  font-weight: 600;
  color: var(--ink);
  margin-top: 4px;
}

.legacy-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 18px;
  border-radius: var(--radius-md);
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--marker);
  font-size: 13.5px;
  color: var(--ink-secondary);
  flex-wrap: wrap;
}

/* 主卡 */
.hero-card {
  display: grid;
  grid-template-columns: 1fr 330px;
  overflow: hidden;
}

.hero-main {
  padding: 28px 32px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.hero-top {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.hero-top h2 {
  font-size: 18px;
  font-weight: 700;
  color: var(--ink);
}

.hint-chip {
  font-size: 12.5px;
  color: var(--muted);
}

.hero-metrics {
  display: flex;
  align-items: flex-start;
  gap: 44px;
  flex-wrap: wrap;
}

.metric-col {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.metric-label {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 12.5px;
  color: var(--muted);
}

.dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: none;
}

.dot.ink { background: var(--ink); }
.dot.marker { background: var(--marker-strong); }
.dot.red { background: var(--red); }
.dot.green { background: var(--green); }
.dot.subtle { background: var(--border-strong); }

.metric-val {
  font-size: 36px;
  font-weight: 400;
  line-height: 1.1;
  letter-spacing: -0.02em;
  color: var(--ink);
}

.metric-val small {
  font-size: 16px;
  color: var(--muted);
}

.combo-progress {
  max-width: 560px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.combo-track {
  height: 8px;
  border-radius: 4px;
  background: var(--surface-subtle);
  display: flex;
  gap: 2px;
  overflow: hidden;
}

.combo-seg {
  height: 100%;
  border-radius: 4px;
  transition: width 0.25s ease;
}

.combo-seg.ink { background: var(--ink); }
.combo-seg.marker { background: var(--marker-strong); }

.combo-caption {
  font-size: 12px;
  color: var(--muted);
}

.hero-actions {
  margin-top: 2px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

/* 右侧叠放索引卡 */
.hero-deck {
  background: var(--surface-subtle);
  border-left: 1px solid var(--border);
  padding: 20px 24px 28px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  position: relative;
}

.deck-kicker {
  position: absolute;
  top: 18px;
  left: 22px;
  font-size: 12px;
  color: var(--muted);
}

.index-stack {
  position: relative;
  width: 228px;
  height: 150px;
  margin-top: 14px;
}

.stack-card {
  position: absolute;
  inset: 0;
  border-radius: 12px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
}

.stack-card.back-2 {
  transform: rotate(-7deg) translate(-4px, 4px);
  opacity: 0.72;
}

.stack-card.back-1 {
  transform: rotate(4deg) translate(3px, 2px);
  opacity: 0.88;
}

.stack-card.front {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  box-shadow: var(--shadow-sm);
}

.front-label {
  font-size: 12px;
  color: var(--muted);
}

.front-num {
  font-size: 34px;
  font-weight: 400;
  line-height: 1.1;
  letter-spacing: -0.02em;
  color: var(--ink);
}

.front-num small {
  font-size: 15px;
  color: var(--muted);
}

.front-foot {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--muted);
  padding-top: 10px;
  border-top: 1px solid var(--border);
}

/* 下排三卡 */
.lower-grid {
  display: grid;
  grid-template-columns: 1.15fr 1fr 1fr;
  gap: 18px;
}

.sub-card {
  padding: 22px 24px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.sub-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sub-kicker {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--muted);
}

.reading-body {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.recent-label {
  font-size: 16px;
  font-weight: 600;
  color: var(--ink);
}

.recent-title {
  font-size: 14px;
  color: var(--ink-secondary);
}

.recent-title[lang="en"] {
  font-family: var(--font-serif);
}

.sub-meta {
  font-size: 13px;
  color: var(--muted);
}

.prog-line {
  margin-top: 8px;
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  color: var(--muted);
}

.sub-actions {
  margin-top: auto;
  padding-top: 8px;
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

/* 词库进度卡 */
.vocab-big {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.vocab-big strong {
  font-size: 32px;
  font-weight: 400;
  line-height: 1;
  letter-spacing: -0.02em;
  color: var(--ink);
}

.vocab-big span {
  font-size: 13px;
  color: var(--muted);
}

.vocab-bar {
  height: 8px;
  border-radius: 4px;
  background: var(--surface-subtle);
  display: flex;
  gap: 2px;
  overflow: hidden;
}

.vseg {
  height: 100%;
  border-radius: 4px;
}

.vseg.green { background: var(--green); }
.vseg.marker { background: var(--marker-strong); }

.vocab-legend {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.leg-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: var(--ink-secondary);
}

.leg-row span {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.leg-row strong {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}

/* 近 7 天柱状图 */
.week-sum strong {
  font-size: 24px;
  font-weight: 400;
  color: var(--ink);
  letter-spacing: -0.02em;
}

.week-chart {
  position: relative;
  flex: 1;
  min-height: 118px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
}

.chart-empty {
  position: absolute;
  inset: 0 0 24px 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12.5px;
  color: var(--muted);
  pointer-events: none;
}

.bars-row {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 8px;
  height: 112px;
  align-items: end;
}

.bar-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  height: 100%;
  gap: 6px;
}

.bar-well {
  flex: 1;
  width: 100%;
  max-width: 22px;
  display: flex;
  align-items: flex-end;
}

.bar-stick {
  width: 100%;
  border-radius: 4px 4px 2px 2px;
  background: var(--border-strong);
  transition: height 0.25s ease;
}

.bar-col.today .bar-stick {
  background: var(--ink);
}

.bar-day {
  font-size: 12px;
  color: var(--muted);
}

.bar-col.today .bar-day {
  color: var(--ink);
  font-weight: 700;
}

@media (max-width: 1024px) {
  .hero-card {
    grid-template-columns: 1fr;
  }
  .hero-deck {
    display: none;
  }
  .lower-grid {
    grid-template-columns: 1fr;
  }
}
</style>
