<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import PronounceButton from './PronounceButton.vue'
import { api } from '../api.js'
import { VOCAB_MODES, splitHighlight } from '../utils/text.js'

const props = defineProps({
  session: { type: Object, required: true },
  autoPronounce: { type: Boolean, default: true },
})

const emit = defineEmits(['update-session', 'open-reading', 'toast'])

// 两段状态：recall（回忆态）→ detail（评定后的详情确认态）
const phase = ref('recall')
const showHint = ref(false)
const busy = ref(false)
const detailWord = ref(null)
const lastRated = ref(null)
const pronouncer = ref(null)

// 当前展示的词（详情态锁定刚刚评完的词，回忆态显示队列队首）
const activeWord = computed(() => (phase.value === 'detail' ? detailWord.value : props.session.current_word))
const isDetail = computed(() => phase.value === 'detail' && !!detailWord.value)

const progressPercent = computed(() => {
  if (!props.session.total) return 100
  return Math.min(100, Math.round((props.session.done / props.session.total) * 100))
})

const examExamples = computed(() => activeWord.value?.exam_examples || [])
const primaryExample = computed(() => examExamples.value[0] || null)

const hintParts = computed(() => {
  if (!activeWord.value) return ['', '', '']
  if (primaryExample.value) {
    return splitHighlight(primaryExample.value.sentence, primaryExample.value.matched_word || activeWord.value.word)
  }
  if (activeWord.value.example) {
    return splitHighlight(activeWord.value.example, activeWord.value.word)
  }
  return ['', '', '']
})

const ratingMeta = {
  know: { label: '认识', cls: 'know', key: '1', tip: '记忆加深，推迟下次复习' },
  fuzzy: { label: '模糊', cls: 'fuzzy', key: '2', tip: '本轮稍后再现，明天继续巩固' },
  forget: { label: '忘记', cls: 'forget', key: '3', tip: '本轮很快重现，加入待强化' },
}

watch(
  () => props.session.mode,
  () => {
    phase.value = 'recall'
    detailWord.value = null
    lastRated.value = null
    showHint.value = false
  },
)

async function rate(rating) {
  if (busy.value || !activeWord.value || isDetail.value) return
  const snapshotWord = { ...activeWord.value }
  busy.value = true
  try {
    const res = await api.rateWord(snapshotWord.word, rating)
    detailWord.value = {
      ...snapshotWord,
      state: {
        ...snapshotWord.state,
        status: res.rated.status,
        next_review: res.rated.next_review,
        interval: res.rated.interval,
      },
    }
    lastRated.value = res.rated
    phase.value = 'detail'
    showHint.value = true
    emit('update-session', res.session)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

function goNext() {
  if (!isDetail.value) return
  phase.value = 'recall'
  detailWord.value = null
  lastRated.value = null
  showHint.value = false
}

async function reduceCurrent() {
  if (busy.value || !activeWord.value || isDetail.value) return
  const word = activeWord.value.word
  busy.value = true
  try {
    const nextSession = await api.reduceSessionWord(word)
    showHint.value = false
    emit('update-session', nextSession)
    emit('toast', `已斩词「${word}」，后续不再出现（可在已斩词中恢复）`)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function undoLast() {
  if (busy.value || !props.session.can_undo) return
  busy.value = true
  try {
    const restored = await api.undoVocab()
    phase.value = 'recall'
    detailWord.value = null
    lastRated.value = null
    showHint.value = false
    emit('update-session', restored)
    emit('toast', '已撤销上一步评定')
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function toggleStar() {
  if (busy.value || !activeWord.value) return
  busy.value = true
  try {
    const res = await api.toggleStar(activeWord.value.word)
    if (detailWord.value && detailWord.value.word === res.word) {
      detailWord.value = { ...detailWord.value, starred: res.starred }
    }
    if (props.session.current_word && props.session.current_word.word === res.word) {
      emit('update-session', {
        ...props.session,
        current_word: { ...props.session.current_word, starred: res.starred },
      })
    }
    emit('toast', res.starred ? `已将「${res.word}」加入生词本` : `已从生词本移出「${res.word}」`)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

function handleKeydown(e) {
  if (e.ctrlKey || e.altKey || e.metaKey || e.repeat || e.isComposing) return
  if (e.target.closest('input, select, textarea, dialog')) return
  const key = e.key.toLowerCase()
  if (key === 'z' && props.session.can_undo) {
    e.preventDefault()
    undoLast()
    return
  }
  if (!activeWord.value) return
  if (key === 'r') {
    e.preventDefault()
    pronouncer.value?.play(e.shiftKey)
    return
  }
  if (key === 's') {
    e.preventDefault()
    toggleStar()
    return
  }
  if (!isDetail.value) {
    if (key === 'h') {
      e.preventDefault()
      showHint.value = true
    } else if (key === 'x') {
      e.preventDefault()
      reduceCurrent()
    } else if (key === '1') {
      e.preventDefault()
      rate('know')
    } else if (key === '2') {
      e.preventDefault()
      rate('fuzzy')
    } else if (key === '3') {
      e.preventDefault()
      rate('forget')
    }
  } else if (key === ' ' || key === 'enter') {
    if (!e.target.closest('button, a')) {
      e.preventDefault()
      goNext()
    }
  }
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onUnmounted(() => window.removeEventListener('keydown', handleKeydown))
</script>

<template>
  <section class="recall-shell card">
    <!-- 顶栏：进度与收藏 -->
    <div class="recall-head">
      <div class="head-meta">
        <span class="badge badge-primary">{{ VOCAB_MODES[session.mode] || session.mode }}</span>
        <span class="progress-num">{{ session.done }} / {{ session.total }}</span>
      </div>
      <div class="head-bar">
        <div class="progress-track">
          <div class="progress-fill" :style="{ width: progressPercent + '%' }"></div>
        </div>
      </div>
      <div class="head-right">
        <button
          v-if="activeWord"
          class="btn btn-sm"
          :class="activeWord.starred ? 'btn-soft' : 'btn-ghost'"
          :disabled="busy"
          title="收藏到生词本 (S)"
          @click="toggleStar"
        >
          <Icon name="star" :size="15" :class="{ 'star-filled': activeWord.starred }" />
          {{ activeWord.starred ? '已收藏' : '生词本' }}
        </button>
      </div>
    </div>

    <!-- 主内容区 -->
    <div v-if="activeWord" class="recall-body">
      <div class="word-hero">
        <div class="word-line">
          <h1 lang="en" class="headword">{{ activeWord.word }}</h1>
          <PronounceButton
            ref="pronouncer"
            :word="activeWord.word"
            :auto-play="autoPronounce && !isDetail"
          />
        </div>

        <div class="word-meta-row">
          <span v-if="activeWord.phonetic" class="phonetic">/{{ activeWord.phonetic }}/</span>
          <span v-if="activeWord.pos" class="pos-tag">{{ activeWord.pos }}</span>
          <span v-if="activeWord.tier" class="badge">{{ activeWord.tier }}</span>
          <span v-if="activeWord.exam_freq > 0" class="badge badge-primary">
            近3年真题出现 {{ activeWord.exam_freq }} 次
          </span>
        </div>
      </div>

      <!-- 回忆态：可选真题语境提示 -->
      <div v-if="!isDetail" class="recall-stage">
        <div v-if="showHint" class="hint-box">
          <div class="hint-title">
            <Icon name="sparkles" :size="15" />
            {{ primaryExample ? '六级真题语境提示（结合语境回忆词义）' : '例句提示' }}
          </div>
          <template v-if="hintParts[0] || hintParts[1]">
            <p class="sentence-en" lang="en">
              {{ hintParts[0] }}<mark v-if="hintParts[1]">{{ hintParts[1] }}</mark>{{ hintParts[2] }}
            </p>
            <div v-if="primaryExample" class="source-row">
              <span>{{ primaryExample.exam_label }} · {{ primaryExample.section }}</span>
            </div>
          </template>
          <p v-else class="no-hint">该词暂无内置真题例句，可直接根据单词与音标评定。</p>
        </div>

        <div v-else class="prompt-actions">
          <button
            v-if="primaryExample || activeWord.example"
            class="btn btn-soft"
            @click="showHint = true"
          >
            <Icon name="sparkles" :size="15" />
            先看一句真题原句提示
            <kbd>H</kbd>
          </button>
          <p class="recall-tip">先在脑中回想中文意思，再按下方按钮评定熟练度</p>
        </div>
      </div>

      <!-- 详情确认态：完整释义 + 所有真题原句 + 搭配 + 复习反馈 -->
      <div v-else class="detail-stage">
        <div v-if="lastRated" class="rated-banner" :class="lastRated.rating">
          <span>
            <strong>已评定：{{ ratingMeta[lastRated.rating]?.label }}</strong>
            ·
            <template v-if="lastRated.requeued">
              本轮稍后还会再次出现强化，跨日安排：{{ lastRated.next_review }}
            </template>
            <template v-else>
              当前状态「{{ lastRated.status }}」，下次复习：{{ lastRated.next_review }}
            </template>
          </span>
          <button v-if="session.can_undo" class="undo-inline" :disabled="busy" @click="undoLast">
            点错了？撤销 <kbd>Z</kbd>
          </button>
        </div>

        <div class="meaning-card">
          <div class="block-label">核心释义</div>
          <p class="meaning-text">{{ activeWord.meaning }}</p>
        </div>

        <!-- 全部真题例句（不再只截断第 1 条） -->
        <div v-if="examExamples.length" class="examples-block">
          <div class="block-label">六级真题原句（共 {{ examExamples.length }} 句）</div>
          <div v-for="(ex, idx) in examExamples" :key="idx" class="example-item">
            <p class="sentence-en" lang="en">
              <template v-for="(part, pIdx) in [splitHighlight(ex.sentence, ex.matched_word || activeWord.word)]" :key="pIdx">
                {{ part[0] }}<mark v-if="part[1]">{{ part[1] }}</mark>{{ part[2] }}
              </template>
            </p>
            <div class="example-foot">
              <span class="source-tag">{{ ex.exam_label }} · {{ ex.section }}</span>
              <button
                class="jump-link"
                @click="emit('open-reading', { passageId: ex.passage_id, sentence: ex.sentence })"
              >
                去该篇真题精读
                <Icon name="external" :size="13" />
              </button>
            </div>
          </div>
        </div>

        <!-- 词库双语例句 -->
        <div v-else-if="activeWord.example" class="examples-block">
          <div class="block-label">例句</div>
          <div class="example-item">
            <p class="sentence-en" lang="en">{{ activeWord.example }}</p>
            <p v-if="activeWord.example_zh" class="sentence-zh">{{ activeWord.example_zh }}</p>
          </div>
        </div>

        <!-- 真题考点搭配笔记 -->
        <div v-if="activeWord.exam_notes?.length" class="notes-block">
          <div class="block-label">真题常考搭配</div>
          <ul>
            <li v-for="(note, nIdx) in activeWord.exam_notes" :key="nIdx">{{ note }}</li>
          </ul>
        </div>
      </div>
    </div>

    <!-- 队列完成空态 -->
    <div v-else class="done-stage">
      <div class="done-icon">
        <Icon name="check" :size="30" />
      </div>
      <h2>{{ session.total ? '本轮背词已全部完成！' : '当前队列暂无待练单词' }}</h2>
      <p>
        {{
          session.total
            ? `本轮共完成 ${session.total} 个单词，记忆曲线已自动排入后续复习计划。`
            : '可以切换其他专项队列（如只学新词、生词本），或到统计与设置中调大每日目标。'
        }}
      </p>
      <div class="done-actions">
        <button class="btn btn-primary" @click="emit('open-reading', {})">
          去做一篇真题阅读巩固
          <Icon name="arrowRight" :size="16" />
        </button>
        <button v-if="session.can_undo" class="btn" @click="undoLast">
          <Icon name="undo" :size="15" /> 撤销最后一词
        </button>
      </div>
    </div>

    <!-- 底部操作栏 -->
    <footer class="recall-foot">
      <template v-if="activeWord && !isDetail">
        <div class="rating-row">
          <button
            v-for="key in ['know', 'fuzzy', 'forget']"
            :key="key"
            class="rate-btn"
            :class="ratingMeta[key].cls"
            :disabled="busy"
            @click="rate(key)"
          >
            <span class="rate-top">
              <kbd>{{ ratingMeta[key].key }}</kbd>
              <strong>{{ ratingMeta[key].label }}</strong>
            </span>
            <small>{{ ratingMeta[key].tip }}</small>
          </button>
        </div>
        <div class="aux-row">
          <button class="btn btn-ghost btn-sm" :disabled="busy || !session.can_undo" @click="undoLast">
            <Icon name="undo" :size="14" /> 撤销上一步 <kbd>Z</kbd>
          </button>
          <button class="btn btn-ghost btn-sm" :disabled="busy" @click="reduceCurrent">
            <Icon name="skip" :size="14" /> 太简单，斩词 <kbd>X</kbd>
          </button>
        </div>
      </template>

      <template v-else-if="isDetail">
        <div class="next-row">
          <button class="btn btn-primary btn-lg next-btn" @click="goNext">
            {{ session.remaining ? '继续下一个词' : '完成本轮背词' }}
            <kbd>Space</kbd>
          </button>
        </div>
      </template>
    </footer>
  </section>
</template>

<style scoped>
.recall-shell {
  max-width: 780px;
  margin: 0 auto;
  min-height: calc(100vh - 148px);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.recall-head {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 16px;
  padding: 14px 24px;
  border-bottom: 1px solid var(--border);
  background: var(--surface-subtle);
}

.head-meta {
  display: flex;
  align-items: center;
  gap: 10px;
}

.progress-num {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-secondary);
}

.head-bar {
  max-width: 280px;
  width: 100%;
  margin: 0 auto;
}

.star-filled {
  fill: #f59e0b;
  color: #d97706;
}

.recall-body {
  flex: 1;
  padding: 28px 32px 20px;
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.word-hero {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.word-line {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.headword {
  font-size: clamp(32px, 4.2vw, 44px);
  font-weight: 800;
  letter-spacing: -0.025em;
  line-height: 1.15;
  color: var(--ink);
}

.word-meta-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.phonetic {
  font-size: 15px;
  color: var(--muted);
  font-family: "Segoe UI", Arial, sans-serif;
}

.pos-tag {
  font-size: 13px;
  font-style: italic;
  font-weight: 600;
  color: var(--ink-secondary);
}

.recall-stage {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.prompt-actions {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 0;
}

.recall-tip {
  font-size: 13.5px;
  color: var(--muted);
}

.hint-box {
  padding: 18px 20px;
  border-radius: var(--radius-md);
  background: #f8faff;
  border: 1px solid #dbe4ff;
}

.hint-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--primary);
  margin-bottom: 10px;
}

.sentence-en {
  font-family: var(--font-serif);
  font-size: 16.5px;
  line-height: 1.68;
  color: var(--ink);
}

.sentence-en mark {
  background: #dbe4ff;
  color: #1d4ed8;
  padding: 1px 5px;
  border-radius: 4px;
  font-weight: 700;
}

.sentence-zh {
  margin-top: 6px;
  font-size: 13.5px;
  color: var(--muted);
}

.source-row {
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--muted);
}

.no-hint {
  font-size: 13.5px;
  color: var(--muted);
}

.detail-stage {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.rated-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  flex-wrap: wrap;
}

.rated-banner.know {
  background: var(--green-soft);
  color: var(--green);
  border: 1px solid var(--green-border);
}

.rated-banner.fuzzy {
  background: var(--amber-soft);
  color: var(--amber);
  border: 1px solid var(--amber-border);
}

.rated-banner.forget {
  background: var(--red-soft);
  color: var(--red);
  border: 1px solid var(--red-border);
}

.undo-inline {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  font-weight: 600;
  color: inherit;
  text-decoration: underline;
}

.meaning-card {
  padding: 14px 18px;
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
  border: 1px solid var(--border);
}

.block-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--muted);
  margin-bottom: 6px;
  letter-spacing: 0.02em;
}

.meaning-text {
  font-size: 16px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.65;
}

.examples-block,
.notes-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.example-item {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  background: #ffffff;
  border: 1px solid var(--border);
}

.example-foot {
  margin-top: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.source-tag {
  font-size: 12.5px;
  color: var(--muted);
}

.jump-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--primary);
}

.jump-link:hover {
  text-decoration: underline;
}

.notes-block ul {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.done-stage {
  flex: 1;
  padding: 48px 32px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 12px;
}

.done-icon {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: var(--green-soft);
  color: var(--green);
  display: flex;
  align-items: center;
  justify-content: center;
}

.done-stage h2 {
  font-size: 20px;
}

.done-stage p {
  max-width: 440px;
  font-size: 14px;
  color: var(--muted);
}

.done-actions {
  margin-top: 8px;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.recall-foot {
  padding: 18px 28px 20px;
  border-top: 1px solid var(--border);
  background: var(--surface-subtle);
}

.rating-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.rate-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 13px 10px;
  border-radius: var(--radius-md);
  border: 1.5px solid;
  transition: transform 0.1s ease, filter 0.15s ease;
}

.rate-btn:enabled:hover {
  filter: brightness(0.96);
  transform: translateY(-1px);
}

.rate-top {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 16px;
}

.rate-btn small {
  font-size: 11.5px;
  opacity: 0.85;
}

.rate-btn.know {
  background: var(--green-soft);
  border-color: var(--green-border);
  color: var(--green);
}

.rate-btn.fuzzy {
  background: var(--amber-soft);
  border-color: var(--amber-border);
  color: var(--amber);
}

.rate-btn.forget {
  background: var(--red-soft);
  border-color: var(--red-border);
  color: var(--red);
}

.aux-row {
  margin-top: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 20px;
}

.next-row {
  display: flex;
  justify-content: center;
}

.next-btn {
  min-width: 240px;
}

@media (max-width: 680px) {
  .recall-body {
    padding: 20px 18px;
  }
  .rating-row {
    grid-template-columns: 1fr;
  }
}
</style>
