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
  know: { label: '认识', cls: 'know', key: '1', tip: '推迟下次复习' },
  fuzzy: { label: '模糊', cls: 'fuzzy', key: '2', tip: '本轮稍后再现' },
  forget: { label: '忘记', cls: 'forget', key: '3', tip: '很快重现' },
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
    <!-- 顶栏：模式名 + 细进度条 + 数字 + 星标 -->
    <div class="recall-head">
      <span class="mode-text">{{ VOCAB_MODES[session.mode] || session.mode }}</span>
      <div class="head-bar">
        <div class="thin-track">
          <div class="thin-fill" :style="{ width: progressPercent + '%' }"></div>
        </div>
      </div>
      <div class="head-right">
        <span class="progress-num num">
          {{ session.done }}<small> / {{ session.total }}</small>
        </span>
        <button
          v-if="activeWord"
          class="star-icon-btn"
          :disabled="busy"
          :title="activeWord.starred ? '移出生词本 (S)' : '加入生词本 (S)'"
          :aria-label="activeWord.starred ? '移出生词本' : '加入生词本'"
          :aria-pressed="activeWord.starred"
          @click="toggleStar"
        >
          <Icon name="star" :size="18" :class="{ 'star-filled': activeWord.starred }" />
        </button>
      </div>
    </div>

    <!-- 主内容区 -->
    <div v-if="activeWord" class="recall-body">
      <div class="word-hero">
        <div class="word-tags">
          <span v-if="activeWord.tier" class="badge">{{ activeWord.tier }}</span>
          <span v-if="activeWord.exam_freq > 0" class="badge">
            近3年真题出现 {{ activeWord.exam_freq }} 次
          </span>
        </div>

        <div class="word-line">
          <h1 lang="en" class="headword">{{ activeWord.word }}</h1>
          <PronounceButton
            ref="pronouncer"
            :word="activeWord.word"
            :auto-play="autoPronounce && !isDetail"
          />
        </div>

        <div class="word-meta-row">
          <span v-if="activeWord.phonetic" class="phonetic" lang="en">/{{ activeWord.phonetic }}/</span>
          <span v-if="activeWord.pos" class="pos-tag" lang="en">{{ activeWord.pos }}</span>
        </div>
      </div>

      <div class="dashed-divider" aria-hidden="true"></div>

      <!-- 回忆态 -->
      <div v-if="!isDetail" class="recall-stage">
        <div v-if="showHint" class="hint-box">
          <div class="hint-title">
            {{ primaryExample ? '真题语境' : '例句提示' }}
          </div>
          <template v-if="hintParts[0] || hintParts[1]">
            <p class="sentence-en" lang="en">
              {{ hintParts[0] }}<mark v-if="hintParts[1]" class="hl">{{ hintParts[1] }}</mark>{{ hintParts[2] }}
            </p>
            <div v-if="primaryExample" class="source-row">
              <button
                class="source-link"
                @click="emit('open-reading', { passageId: primaryExample.passage_id, sentence: primaryExample.sentence })"
              >
                {{ primaryExample.exam_label }} · {{ primaryExample.section }}
                <Icon name="external" :size="12" />
              </button>
            </div>
          </template>
          <p v-else class="no-hint">该词暂无内置真题例句，可直接根据单词与音标评定。</p>
        </div>

        <div v-else class="prompt-actions">
          <div class="masked-box">
            <p class="recall-tip">先在脑中回想中文意思，再按下方按钮评定熟练度</p>
          </div>
          <button
            v-if="primaryExample || activeWord.example"
            class="btn btn-soft btn-sm"
            @click="showHint = true"
          >
            真题语境提示
            <kbd>H</kbd>
          </button>
        </div>
      </div>

      <!-- 详情确认态 -->
      <div v-else class="detail-stage">
        <div v-if="lastRated" class="rated-banner">
          <span class="rated-left">
            <i class="sem-dot" :class="lastRated.rating"></i>
            <strong>已评定：{{ ratingMeta[lastRated.rating]?.label }}</strong>
            <span class="rated-sep">·</span>
            <span class="rated-desc">
              <template v-if="lastRated.requeued">
                本轮稍后再次强化，跨日安排 {{ lastRated.next_review }}
              </template>
              <template v-else>
                {{ lastRated.status }} · 下次复习 {{ lastRated.next_review }}
              </template>
            </span>
          </span>
          <button v-if="session.can_undo" class="btn btn-ghost btn-sm" :disabled="busy" @click="undoLast">
            撤销 <kbd>Z</kbd>
          </button>
        </div>

        <div class="meaning-card">
          <div class="block-label">核心释义</div>
          <p class="meaning-text">{{ activeWord.meaning }}</p>
        </div>

        <div v-if="examExamples.length" class="examples-block">
          <div class="block-label">真题语境（{{ examExamples.length }} 句）</div>
          <div v-for="(ex, idx) in examExamples" :key="idx" class="example-row">
            <p class="sentence-detail" lang="en">
              <template v-for="(part, pIdx) in [splitHighlight(ex.sentence, ex.matched_word || activeWord.word)]" :key="pIdx">
                {{ part[0] }}<mark v-if="part[1]" class="hl">{{ part[1] }}</mark>{{ part[2] }}
              </template>
            </p>
            <div class="source-row">
              <button
                class="source-link"
                @click="emit('open-reading', { passageId: ex.passage_id, sentence: ex.sentence })"
              >
                {{ ex.exam_label }} · {{ ex.section }}
                <Icon name="external" :size="12" />
              </button>
            </div>
          </div>
        </div>

        <div v-else-if="activeWord.example" class="examples-block">
          <div class="block-label">例句</div>
          <div class="example-row">
            <p class="sentence-detail" lang="en">{{ activeWord.example }}</p>
            <p v-if="activeWord.example_zh" class="sentence-zh">{{ activeWord.example_zh }}</p>
          </div>
        </div>

        <div v-if="activeWord.exam_notes?.length" class="notes-block">
          <div class="block-label">真题常考搭配</div>
          <div class="notes-badges">
            <span v-for="(note, nIdx) in activeWord.exam_notes" :key="nIdx" class="badge note-pill">
              {{ note }}
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- 队列完成空态 -->
    <div v-else class="done-stage">
      <div class="done-check" aria-hidden="true">
        <Icon name="check" :size="48" />
      </div>
      <h2>{{ session.total ? '本轮背词已全部完成' : '当前队列暂无待练单词' }}</h2>
      <p>
        {{
          session.total
            ? `本轮共完成 ${session.total} 个单词，记忆曲线已自动排入后续复习计划。`
            : '可以切换其他专项队列（如只学新词、生词本），或在设置中调整每日目标。'
        }}
      </p>
      <div class="done-actions">
        <button class="btn btn-primary" @click="emit('open-reading', {})">
          去做一篇真题阅读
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
            <i class="sem-dot" :class="key"></i>
            <span class="rate-copy">
              <strong>{{ ratingMeta[key].label }}</strong>
              <small>{{ ratingMeta[key].tip }}</small>
            </span>
            <kbd class="rate-kbd" :class="key">{{ ratingMeta[key].key }}</kbd>
          </button>
        </div>

        <div class="aux-row">
          <button v-if="primaryExample || activeWord.example" class="aux-btn" @click="showHint = true">
            <kbd>H</kbd> 真题提示
          </button>
          <button class="aux-btn" :disabled="busy || !session.can_undo" @click="undoLast">
            <kbd>Z</kbd> 撤销
          </button>
          <button class="aux-btn" :disabled="busy" @click="reduceCurrent">
            <kbd>X</kbd> 太简单
          </button>
          <button class="aux-btn" :disabled="busy" @click="toggleStar">
            <kbd>S</kbd> {{ activeWord.starred ? '移出生词本' : '生词本' }}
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
  width: 100%;
  max-width: 820px;
  margin: 0 auto;
  padding: 24px 40px 26px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.recall-head {
  display: flex;
  align-items: center;
  gap: 16px;
}

.mode-text {
  font-size: 13px;
  color: var(--muted);
  white-space: nowrap;
}

.head-bar {
  flex: 1;
}

.thin-track {
  height: 4px;
  border-radius: 2px;
  background: var(--surface-subtle);
  overflow: hidden;
}

.thin-fill {
  height: 100%;
  background: var(--ink);
  border-radius: 2px;
  transition: width 0.25s ease;
}

.head-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.progress-num {
  font-size: 15px;
  color: var(--ink);
  white-space: nowrap;
}

.progress-num small {
  font-size: 14px;
  color: var(--muted);
}

.star-icon-btn {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  color: var(--muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.star-icon-btn:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

.star-filled {
  fill: var(--marker-strong);
  color: var(--marker-strong);
}

.recall-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.word-hero {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.word-tags {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.word-line {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.headword {
  font-family: var(--font-serif);
  font-size: clamp(46px, 5.4vw, 74px);
  font-weight: 400;
  letter-spacing: -0.025em;
  line-height: 1.04;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.word-meta-row {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
}

.phonetic {
  font-family: var(--font-serif);
  font-size: 18px;
  color: var(--ink-secondary);
}

.pos-tag {
  margin-left: 14px;
  font-family: var(--font-serif);
  font-size: 16px;
  font-style: italic;
  color: var(--muted);
}

.dashed-divider {
  border-top: 1px dashed var(--border-strong);
}

/* 回忆态 */
.recall-stage {
  min-height: 112px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.prompt-actions {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 14px;
}

.masked-box {
  width: 100%;
  height: 64px;
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 16px;
  background: repeating-linear-gradient(
    -45deg,
    transparent 0 8px,
    rgba(213, 206, 191, 0.18) 8px 9px
  );
}

.recall-tip {
  font-size: 13px;
  color: var(--muted);
  text-align: center;
}

.hint-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.hint-title {
  font-size: 12px;
  color: var(--muted);
}

.sentence-en {
  font-family: var(--font-serif);
  font-size: 20px;
  line-height: 1.6;
  color: var(--ink);
}

.source-row {
  margin-top: 2px;
}

.source-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  color: var(--muted);
  padding-bottom: 2px;
  border-bottom: 1px solid var(--border-strong);
  transition: color 0.15s ease, border-color 0.15s ease;
}

.source-link:hover {
  color: var(--ink);
  border-bottom-color: var(--ink);
}

.no-hint {
  font-size: 13.5px;
  color: var(--muted);
}

/* 详情确认态 */
.detail-stage {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.rated-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--ink);
}

.rated-left {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.rated-sep,
.rated-desc {
  color: var(--muted);
}

.sem-dot {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex: none;
}

.sem-dot.know { background: var(--green); }
.sem-dot.fuzzy { background: var(--amber); }
.sem-dot.forget { background: var(--red); }

.meaning-card {
  padding: 14px 18px;
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
}

.block-label {
  font-size: 12px;
  color: var(--muted);
  margin-bottom: 6px;
}

.meaning-text {
  font-size: 17px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.6;
}

.examples-block,
.notes-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.example-row {
  padding: 10px 0;
  border-top: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.example-row:first-of-type {
  border-top: none;
  padding-top: 2px;
}

.sentence-detail {
  font-family: var(--font-serif);
  font-size: 18px;
  line-height: 1.6;
  color: var(--ink);
}

.sentence-zh {
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.notes-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.note-pill {
  height: auto;
  padding: 5px 10px;
  line-height: 1.4;
}

/* 完成态 */
.done-stage {
  padding: 44px 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 12px;
}

.done-check {
  color: var(--green);
}

.done-stage h2 {
  font-size: 22px;
  font-weight: 700;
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

/* 底部评分按钮 */
.recall-foot {
  padding-top: 4px;
}

.rating-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.rate-btn {
  height: 62px;
  padding: 0 16px;
  border-radius: 12px;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  display: flex;
  align-items: center;
  gap: 12px;
  text-align: left;
  transition: background-color 0.15s ease, border-color 0.15s ease, transform 0.1s ease;
}

.rate-btn:enabled:active {
  transform: translateY(1px);
}

.rate-btn.know:enabled:hover {
  background: var(--green-soft);
  border-color: var(--green-border);
}

.rate-btn.fuzzy:enabled:hover {
  background: var(--amber-soft);
  border-color: var(--amber-border);
}

.rate-btn.forget:enabled:hover {
  background: var(--red-soft);
  border-color: var(--red-border);
}

.rate-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.rate-copy strong {
  font-size: 15.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.2;
}

.rate-copy small {
  font-size: 12px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rate-kbd {
  margin-left: auto;
}

.rate-kbd.know { color: var(--green); }
.rate-kbd.fuzzy { color: var(--amber); }
.rate-kbd.forget { color: var(--red); }

.aux-row {
  margin-top: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 22px;
  flex-wrap: wrap;
}

.aux-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--muted);
  transition: color 0.15s ease;
}

.aux-btn:enabled:hover {
  color: var(--ink);
}

.next-row {
  display: flex;
  justify-content: flex-end;
}

.next-btn {
  min-width: 210px;
}

@media (max-width: 720px) {
  .recall-shell {
    padding: 20px;
  }
  .rating-row {
    grid-template-columns: 1fr;
  }
}
</style>
