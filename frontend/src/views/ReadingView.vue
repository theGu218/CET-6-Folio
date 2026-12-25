<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import Icon from '../components/Icon.vue'
import ArticleViewer from '../components/ArticleViewer.vue'
import { api } from '../api.js'
import { clockText, formatDuration } from '../utils/text.js'

const props = defineProps({
  initialPassageId: { type: String, default: '' },
  initialView: { type: String, default: '' }, // '' | papers | mistakes
  initialSentence: { type: String, default: '' },
  sidebarCollapsed: { type: Boolean, default: false },
})

const emit = defineEmits(['toggle-sidebar', 'toast', 'exam-status'])

const view = ref('practice')
const loading = ref(false)
const busy = ref(false)

const papers = ref([])
const mistakes = ref([])
const reasons = ref([])
const yearFilter = ref('')
const progressFilter = ref('')
const mistakeKindFilter = ref('')

const passage = ref(null)
const currentQIndex = ref(0)
const draftPick = ref({})
const fontSize = ref('md')
const highlightCore = ref(false)
const coreForms = ref(new Set())
const articleRef = ref(null)
const quizScrollRef = ref(null)

const confirmBar = ref('')
const examMinutes = ref(15)
const nowTs = ref(Date.now())
let tickTimer = null

const retryCtx = ref(null)
const retryChoice = ref('')
const retryResult = ref(null)

const jumpEvidence = ref('')

const years = computed(() => [...new Set(papers.value.map((p) => p.year))].sort((a, b) => b - a))

const filteredPapers = computed(() =>
  papers.value.filter((p) => {
    if (yearFilter.value && String(p.year) !== String(yearFilter.value)) return false
    if (progressFilter.value === 'complete' && !p.completed) return false
    if (progressFilter.value === 'remaining' && p.completed) return false
    return true
  }),
)

const filteredMistakes = computed(() =>
  mistakes.value.filter((m) => !mistakeKindFilter.value || m.kind_name === mistakeKindFilter.value),
)

const currentQuestion = computed(() => passage.value?.questions?.[currentQIndex.value] || null)
const currentResult = computed(() => {
  if (!passage.value || !currentQuestion.value) return null
  return passage.value.answers?.[currentQuestion.value.qid] || null
})

const mergedChoices = computed(() => {
  if (!passage.value) return {}
  if (passage.value.exam_mode) return passage.value.exam_draft?.picks || {}
  const answered = Object.fromEntries(
    Object.entries(passage.value.answers || {}).map(([qid, r]) => [qid, r.chosen]),
  )
  return { ...draftPick.value, ...answered }
})

const currentPicked = computed(() =>
  currentQuestion.value ? mergedChoices.value[currentQuestion.value.qid] || '' : '',
)

const examRemaining = computed(() => {
  const deadline = passage.value?.exam_draft?.deadline
  if (!deadline) return 0
  return Math.max(0, deadline - nowTs.value / 1000)
})

const unansweredExamCount = computed(() => {
  if (!passage.value?.exam_mode) return 0
  const picks = passage.value.exam_draft?.picks || {}
  return passage.value.questions.filter((q) => !picks[q.qid]).length
})

const activeEvidence = computed(() => currentResult.value?.evidence || jumpEvidence.value || '')
const activeEvidencePara = computed(() => currentResult.value?.evidence_paragraph || 0)

const allDistractors = computed(() => {
  const d = currentResult.value?.distractors
  if (!d || typeof d !== 'object') return []
  return Object.entries(d)
})

async function loadPapers() {
  const res = await api.listPapers()
  papers.value = res.papers
  emit('exam-status', res.active_exam)
  return res
}

async function loadMistakes() {
  const res = await api.listMistakes()
  mistakes.value = res.items
  reasons.value = res.reasons
}

async function openPassage(passageId, { viewMode = 'learn', sentence = '' } = {}) {
  loading.value = true
  confirmBar.value = ''
  draftPick.value = {}
  jumpEvidence.value = sentence || ''
  try {
    const data = await api.getPassage(passageId, viewMode)
    passage.value = data
    view.value = 'practice'
    examMinutes.value = data.kind === 'cloze' ? 10 : data.kind === 'matching' ? 12 : 15
    const firstUnanswered = data.questions.findIndex((q) => !data.answers?.[q.qid] && !data.exam_draft?.picks?.[q.qid])
    currentQIndex.value = firstUnanswered >= 0 ? firstUnanswered : 0
    emit('exam-status', data.active_exam)
    if (sentence) {
      setTimeout(() => articleRef.value?.locate(), 150)
    }
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    loading.value = false
  }
}

async function ensureCoreForms() {
  if (coreForms.value.size > 0) return
  try {
    const res = await api.getCoreForms()
    coreForms.value = new Set(res.forms || [])
  } catch {
    // 忽略非关键高亮加载失败
  }
}

watch(highlightCore, (val) => {
  if (val) ensureCoreForms()
})

function selectQuestion(idx) {
  currentQIndex.value = idx
  jumpEvidence.value = ''
  quizScrollRef.value?.scrollTo(0, 0)
}

function selectBlankByQid(qid) {
  const idx = passage.value?.questions?.findIndex((q) => q.qid === String(qid))
  if (idx >= 0) selectQuestion(idx)
}

function isClozeLetterUsed(letter) {
  if (passage.value?.kind !== 'cloze') return false
  const curQid = currentQuestion.value?.qid
  return Object.entries(mergedChoices.value).some(([qid, chosen]) => {
    if (qid === curQid || chosen !== letter) return false
    return passage.value.answers?.[qid]?.correct !== false
  })
}

async function pickOption(letter) {
  if (busy.value || !passage.value || !currentQuestion.value || currentResult.value) return
  const qid = currentQuestion.value.qid
  const nextVal = currentPicked.value === letter ? '' : letter

  if (passage.value.exam_mode) {
    busy.value = true
    try {
      const res = await api.examPick(passage.value.passage_id, qid, nextVal)
      passage.value.exam_draft.picks = res.picks
    } catch (err) {
      emit('toast', err.message, 'error')
    } finally {
      busy.value = false
    }
    return
  }

  if (!nextVal) {
    delete draftPick.value[qid]
  } else {
    draftPick.value[qid] = nextVal
  }
}

async function submitCurrentAnswer() {
  if (busy.value || !passage.value || !currentQuestion.value || currentResult.value) return
  const qid = currentQuestion.value.qid
  const choice = draftPick.value[qid]
  if (!choice) return
  busy.value = true
  try {
    const res = await api.answerQuestion(passage.value.passage_id, qid, choice)
    passage.value.answers = { ...passage.value.answers, [qid]: res.result }
    delete draftPick.value[qid]
    loadMistakes().catch(() => {})
    loadPapers().catch(() => {})
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function resetCurrentPassage() {
  if (busy.value || !passage.value) return
  busy.value = true
  try {
    await api.resetPassage(passage.value.passage_id)
    confirmBar.value = ''
    await openPassage(passage.value.passage_id)
    loadPapers().catch(() => {})
    emit('toast', '已清空本篇学习作答，可以重新练习')
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function startTimedExam() {
  if (busy.value || !passage.value) return
  busy.value = true
  try {
    await api.startExam(passage.value.passage_id, Number(examMinutes.value))
    confirmBar.value = ''
    await openPassage(passage.value.passage_id)
    emit('toast', `已开始 ${examMinutes.value} 分钟计时考试，交卷后统一评分`)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function submitTimedExam() {
  if (busy.value || !passage.value) return
  busy.value = true
  try {
    const report = await api.submitExam(passage.value.passage_id)
    confirmBar.value = ''
    await openPassage(passage.value.passage_id, { viewMode: 'exam' })
    loadPapers().catch(() => {})
    loadMistakes().catch(() => {})
    emit('toast', `交卷完成：答对 ${report.correct} / ${report.total} 题`)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function cancelTimedExam() {
  if (busy.value || !passage.value) return
  busy.value = true
  try {
    await api.cancelExam(passage.value.passage_id)
    confirmBar.value = ''
    await openPassage(passage.value.passage_id)
    loadPapers().catch(() => {})
    emit('toast', '已取消本次计时考试')
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function tagErrorReason(questionKey, reason) {
  if (busy.value || !reason) return
  busy.value = true
  try {
    await api.setErrorReason(questionKey, reason)
    if (currentResult.value && currentResult.value.key === questionKey) {
      currentResult.value.error_reason = reason
    }
    const item = mistakes.value.find((m) => m.key === questionKey)
    if (item) item.reason = reason
    if (retryCtx.value && retryCtx.value.key === questionKey) {
      retryCtx.value.reason = reason
    }
    emit('toast', `已标注错因：${reason}`)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function openRetry(questionKey) {
  loading.value = true
  retryChoice.value = ''
  retryResult.value = null
  try {
    retryCtx.value = await api.getMistakeContext(questionKey)
    view.value = 'retry'
    if (retryCtx.value.kind === 'cloze') {
      setTimeout(() => articleRef.value?.locate(), 120)
    }
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    loading.value = false
  }
}

async function submitRetry() {
  if (busy.value || !retryCtx.value || !retryChoice.value) return
  busy.value = true
  try {
    const res = await api.retryMistake(retryCtx.value.key, retryChoice.value)
    retryResult.value = res.result
    loadMistakes().catch(() => {})
    emit('toast', res.result.correct ? '重练答对，已移出错题本' : '仍未答对，结合原文解析再看看')
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

function optionBtnClass(letter, resultObj, pickedLetter) {
  if (resultObj) {
    if (resultObj.answer === letter) return 'opt-correct'
    if (!resultObj.correct && resultObj.chosen === letter) return 'opt-wrong'
    return 'opt-dim'
  }
  return pickedLetter === letter ? 'opt-selected' : ''
}

onMounted(async () => {
  tickTimer = setInterval(() => {
    nowTs.value = Date.now()
    if (passage.value?.exam_mode && passage.value.exam_draft?.deadline && Date.now() >= passage.value.exam_draft.deadline * 1000) {
      if (!busy.value) submitTimedExam()
    }
  }, 500)

  try {
    const [paperRes] = await Promise.all([loadPapers(), loadMistakes()])
    if (props.initialView === 'papers' || props.initialView === 'mistakes') {
      view.value = props.initialView
    } else {
      const targetId =
        props.initialPassageId ||
        paperRes.active_exam?.passage_id ||
        paperRes.last_passage_id ||
        paperRes.papers[0]?.sections?.[0]?.id
      if (targetId) {
        await openPassage(targetId, { sentence: props.initialSentence })
      } else {
        view.value = 'papers'
      }
    }
  } catch (err) {
    emit('toast', err.message, 'error')
  }
})

onUnmounted(() => {
  clearInterval(tickTimer)
})
</script>

<template>
  <div class="reading-page">
    <!-- ========== 视图 1：18 套真题总览 ========== -->
    <template v-if="view === 'papers'">
      <header class="subpage-head">
        <div class="head-left">
          <button v-if="passage" class="btn btn-sm" @click="view = 'practice'">
            <Icon name="arrowLeft" :size="15" /> 返回当前精读
          </button>
          <h1>真题套卷总览</h1>
          <span class="badge">{{ filteredPapers.length }} 套</span>
        </div>
        <div class="head-filters">
          <select v-model="yearFilter" class="select select-sm" aria-label="年份筛选">
            <option value="">全部年份</option>
            <option v-for="y in years" :key="y" :value="y">{{ y }} 年</option>
          </select>
          <select v-model="progressFilter" class="select select-sm" aria-label="完成状态">
            <option value="">全部进度</option>
            <option value="remaining">未完成</option>
            <option value="complete">已完成</option>
          </select>
          <button class="btn btn-soft btn-sm" @click="view = 'mistakes'">
            错题本 ({{ mistakes.length }})
          </button>
        </div>
      </header>

      <div v-for="y in years" :key="y" class="year-group">
        <template v-if="filteredPapers.some((p) => p.year === y)">
          <h2 class="year-title">{{ y }} 年六级真题</h2>
          <div class="card papers-table">
            <section v-for="p in filteredPapers.filter((x) => x.year === y)" :key="p.id" class="paper-row">
              <div class="paper-info">
                <div class="paper-name">
                  <strong>{{ p.label }}</strong>
                  <span v-if="p.completed" class="badge badge-green">已完成</span>
                </div>
                <span class="paper-stat">
                  {{
                    p.done
                      ? `已做 ${p.done} / ${p.total} 题 · 正确率 ${Math.round((100 * p.correct) / p.done)}%`
                      : '尚未开始'
                  }}
                </span>
              </div>
              <div class="paper-sections">
                <button
                  v-for="s in p.sections"
                  :key="s.id"
                  class="sec-chip"
                  :class="{ done: s.done === s.total && s.total > 0, active: s.active_exam }"
                  @click="openPassage(s.id, { viewMode: s.tested ? 'exam' : 'learn' })"
                >
                  <div class="sec-top">
                    <span>{{ s.title }}</span>
                    <small class="num">
                      {{ s.active_exam ? '考试中' : s.tested ? `${s.correct}/${s.total}` : `${s.done}/${s.total}` }}
                    </small>
                  </div>
                  <div class="mini-track">
                    <div
                      class="mini-fill"
                      :style="{ width: s.total ? Math.round((s.done / s.total) * 100) + '%' : '0%' }"
                    ></div>
                  </div>
                </button>
              </div>
            </section>
          </div>
        </template>
      </div>
    </template>

    <!-- ========== 视图 2：阅读错题本 ========== -->
    <template v-else-if="view === 'mistakes'">
      <header class="subpage-head">
        <div class="head-left">
          <button v-if="passage" class="btn btn-sm" @click="view = 'practice'">
            <Icon name="arrowLeft" :size="15" /> 返回当前精读
          </button>
          <h1>阅读错题本</h1>
          <span class="badge badge-amber">待重练 {{ filteredMistakes.length }} 题</span>
        </div>
        <div class="head-filters">
          <select v-model="mistakeKindFilter" class="select select-sm" aria-label="题型筛选">
            <option value="">全部题型</option>
            <option value="选词填空">选词填空</option>
            <option value="段落匹配">段落匹配</option>
            <option value="仔细阅读">仔细阅读</option>
          </select>
          <button class="btn btn-sm" @click="view = 'papers'">套卷总览</button>
        </div>
      </header>

      <section v-if="filteredMistakes.length" class="card mistakes-card">
        <div v-for="m in filteredMistakes" :key="m.key" class="mistake-item">
          <div class="mistake-main">
            <div class="mistake-meta">
              <span class="badge">{{ m.kind_name }}</span>
              <span v-if="m.reason" class="badge badge-red">{{ m.reason }}</span>
              <span>{{ m.exam_label }} · {{ m.section_title }} · 第 {{ m.qid }} 题</span>
              <span class="wrong-times">错 {{ m.wrong_count }} 次</span>
            </div>
            <p class="mistake-prompt" :lang="m.kind === 'cloze' ? 'zh-CN' : 'en'">{{ m.prompt }}</p>
          </div>
          <div class="mistake-ops">
            <select
              class="select select-sm"
              aria-label="标注错因"
              :value="m.reason"
              :disabled="busy"
              @change="tagErrorReason(m.key, $event.target.value)"
            >
              <option value="" disabled>标注错因</option>
              <option v-for="r in reasons" :key="r" :value="r">{{ r }}</option>
            </select>
            <button class="btn btn-primary btn-sm" @click="openRetry(m.key)">
              带原文重练
            </button>
          </div>
        </div>
      </section>
      <div v-else class="card empty-panel">
        <Icon name="check" :size="40" class="empty-icon" />
        <h3>目前没有待重练的阅读错题</h3>
        <p>做完真题后答错的题目会自动收录到这里，支持带原文重练与错因复盘。</p>
        <button class="btn btn-primary btn-sm" @click="view = 'papers'">去选一套真题练习</button>
      </div>
    </template>

    <!-- ========== 视图 3：带原文错题重练 ========== -->
    <template v-else-if="view === 'retry' && retryCtx">
      <div class="workspace-shell">
        <header class="ws-topbar">
          <div class="ws-left">
            <button class="btn btn-ghost btn-sm" @click="view = 'mistakes'">
              <Icon name="arrowLeft" :size="15" /> 返回错题本
            </button>
            <strong class="ws-title">错题重练 · {{ retryCtx.exam_label }} · {{ retryCtx.title }}</strong>
          </div>
          <div class="ws-right">
            <select v-model="fontSize" class="select select-sm" aria-label="字号">
              <option value="sm">字号：小</option>
              <option value="md">字号：中</option>
              <option value="lg">字号：大</option>
            </select>
          </div>
        </header>

        <div class="dual-pane">
          <ArticleViewer
            ref="articleRef"
            :passage="retryCtx"
            :active-qid="retryCtx.question.qid"
            :choices="retryChoice ? { [retryCtx.question.qid]: retryChoice } : {}"
            :evidence="retryResult?.evidence || ''"
            :evidence-paragraph="retryResult?.evidence_paragraph || 0"
            :font-size="fontSize"
            :highlight-core="highlightCore"
            :core-forms="coreForms"
            @toast="(msg, type) => emit('toast', msg, type)"
          />
          <section class="quiz-pane">
            <div class="quiz-scroll">
              <span class="q-kicker">第 {{ retryCtx.question.qid }} 题 · 错题重练</span>
              <h2 class="q-stem" :lang="retryCtx.kind === 'cloze' ? 'zh-CN' : 'en'">
                {{ retryCtx.question.stem }}
              </h2>

              <div v-if="retryCtx.kind === 'careful'" class="opts-list">
                <button
                  v-for="(opt, idx) in retryCtx.question.options"
                  :key="idx"
                  class="opt-btn"
                  :class="optionBtnClass('ABCD'[idx], retryResult, retryChoice)"
                  :disabled="busy || !!retryResult"
                  @click="retryChoice = 'ABCD'[idx]"
                >
                  <span class="opt-letter">{{ 'ABCD'[idx] }}</span>
                  <span class="opt-text" lang="en">{{ opt }}</span>
                </button>
              </div>

              <div v-else-if="retryCtx.kind === 'cloze'" class="wordbank-grid">
                <button
                  v-for="w in retryCtx.wordbank"
                  :key="w.letter"
                  class="bank-btn"
                  :class="optionBtnClass(w.letter, retryResult, retryChoice)"
                  :disabled="busy || !!retryResult"
                  @click="retryChoice = w.letter"
                >
                  <span class="bank-letter">{{ w.letter }}</span>
                  <span lang="en">{{ w.word }}</span>
                </button>
              </div>

              <div v-else class="match-grid">
                <button
                  v-for="lbl in retryCtx.labels"
                  :key="lbl"
                  class="match-btn"
                  :class="optionBtnClass(lbl, retryResult, retryChoice)"
                  :disabled="busy || !!retryResult"
                  @click="retryChoice = lbl"
                >
                  {{ lbl }}
                </button>
              </div>

              <div v-if="retryResult" class="analysis-box">
                <div class="analysis-head">
                  <span class="ans-status">
                    <i class="sem-dot" :class="retryResult.correct ? 'ok' : 'bad'"></i>
                    <strong>{{ retryResult.correct ? '重练正确 · 已移出错题本' : `重练未对 · 正确答案 ${retryResult.answer}` }}</strong>
                  </span>
                  <button class="locate-btn" @click="articleRef?.locate()">定位原文</button>
                </div>
                <p class="analysis-text">{{ retryResult.explanation }}</p>
                <div v-if="retryResult.distractors && Object.keys(retryResult.distractors).length" class="distractor-list">
                  <div class="dist-title">干扰项逐项拆解</div>
                  <div v-for="(desc, letter) in retryResult.distractors" :key="letter" class="dist-row">
                    <strong class="dist-letter" lang="en">{{ letter }}</strong>
                    <span>{{ desc }}</span>
                  </div>
                </div>
              </div>
            </div>

            <footer class="quiz-foot">
              <button v-if="!retryResult" class="btn btn-primary" :disabled="busy || !retryChoice" @click="submitRetry">
                提交重练答案
              </button>
              <button v-else class="btn btn-primary" @click="view = 'mistakes'">
                返回错题本继续
              </button>
            </footer>
          </section>
        </div>
      </div>
    </template>

    <!-- ========== 视图 4：真题双栏精读 / 考试工作区 ========== -->
    <template v-else-if="passage">
      <div class="workspace-shell">
        <header class="ws-topbar">
          <div class="ws-left">
            <button v-if="!passage.exam_mode" class="btn btn-ghost btn-sm" @click="view = 'papers'">
              <Icon name="arrowLeft" :size="15" /> 套卷总览
            </button>
            <strong class="ws-title">{{ passage.exam_label }}</strong>
            <div v-if="!passage.exam_mode" class="sec-switcher">
              <button
                v-for="s in passage.sections"
                :key="s.id"
                class="sec-pill"
                :class="{ active: s.id === passage.passage_id }"
                @click="openPassage(s.id)"
              >
                {{ s.title }}
              </button>
            </div>
            <span v-else class="badge badge-red">{{ passage.title }} · 计时考试中</span>
          </div>

          <div class="ws-right">
            <template v-if="passage.exam_mode">
              <span class="exam-clock num" :class="{ urgent: examRemaining <= 180 }">
                <Icon name="clock" :size="15" /> {{ clockText(examRemaining) }}
              </span>
              <button class="btn btn-primary btn-sm" :disabled="busy" @click="confirmBar = 'submit'">
                交卷评分
              </button>
              <button class="btn btn-ghost btn-sm" :disabled="busy" @click="confirmBar = 'cancel_exam'">
                放弃
              </button>
            </template>

            <template v-else-if="passage.view_mode === 'exam_report' && passage.exam_report">
              <span class="exam-score-pill">
                考试成绩 <strong class="num">{{ passage.exam_report.correct }} / {{ passage.exam_report.total }}</strong>
                · {{ formatDuration(passage.exam_report.seconds) }}
              </span>
              <button class="btn btn-sm" @click="openPassage(passage.passage_id, { viewMode: 'learn' })">
                切回学习模式
              </button>
            </template>

            <template v-else>
              <button
                v-if="passage.has_exam_report"
                class="btn btn-ghost btn-sm"
                @click="openPassage(passage.passage_id, { viewMode: 'exam' })"
              >
                上次考试成绩
              </button>
              <button
                v-if="Object.keys(passage.answers || {}).length > 0"
                class="btn btn-ghost btn-sm"
                @click="confirmBar = 'reset'"
              >
                <Icon name="rotate" :size="14" /> 重做本篇
              </button>
              <button class="btn btn-sm" @click="confirmBar = 'exam'">
                <Icon name="clock" :size="14" /> 考试模式
              </button>
              <button class="btn btn-ghost btn-sm" @click="view = 'mistakes'">
                错题本 ({{ mistakes.length }})
              </button>
            </template>

            <label v-if="!passage.exam_mode" class="core-toggle" title="浅色标出文中尚未掌握的六级核心词">
              <input v-model="highlightCore" type="checkbox" />
              标核心词
            </label>

            <select v-model="fontSize" class="select select-sm" aria-label="正文字号">
              <option value="sm">Aa 小</option>
              <option value="md">Aa 中</option>
              <option value="lg">Aa 大</option>
            </select>

            <button
              class="btn btn-ghost btn-sm"
              :title="sidebarCollapsed ? '展开左侧导航' : '收起左侧导航以获得宽屏阅读'"
              @click="emit('toggle-sidebar')"
            >
              <Icon name="sidebar" :size="15" />
            </button>
          </div>
        </header>

        <!-- 内联确认条 -->
        <div v-if="confirmBar" class="confirm-strip" :class="{ danger: confirmBar === 'reset' || confirmBar === 'cancel_exam' }">
          <template v-if="confirmBar === 'exam'">
            <span>开启本篇限时考试（交卷前隐藏解析，离开页面仍继续计时）：</span>
            <select v-model.number="examMinutes" class="select select-sm">
              <option :value="5">5 分钟</option>
              <option :value="10">10 分钟</option>
              <option :value="12">12 分钟</option>
              <option :value="15">15 分钟</option>
              <option :value="20">20 分钟</option>
            </select>
            <button class="btn btn-primary btn-sm" :disabled="busy" @click="startTimedExam">立即开始</button>
          </template>
          <template v-else-if="confirmBar === 'submit'">
            <span>
              {{ unansweredExamCount ? `还有 ${unansweredExamCount} 题未作答（未答按错计），确定交卷吗？` : '已全部作答完毕，确定现在交卷评分吗？' }}
            </span>
            <button class="btn btn-primary btn-sm" :disabled="busy" @click="submitTimedExam">确认交卷</button>
          </template>
          <template v-else-if="confirmBar === 'reset'">
            <span>将清空本篇学习模式的已作答记录，方便从头重做（保留历史考试成绩）。</span>
            <button class="btn btn-danger btn-sm" :disabled="busy" @click="resetCurrentPassage">确认重做</button>
          </template>
          <template v-else-if="confirmBar === 'cancel_exam'">
            <span>确定放弃当前计时考试吗？本次未交卷作答将不会计入成绩。</span>
            <button class="btn btn-danger btn-sm" :disabled="busy" @click="cancelTimedExam">确认放弃</button>
          </template>
          <button class="btn btn-ghost btn-sm" @click="confirmBar = ''">取消</button>
        </div>

        <!-- 无框双栏暖纸阅读工作台 -->
        <div class="dual-pane">
          <ArticleViewer
            ref="articleRef"
            :passage="passage"
            :active-qid="currentQuestion?.qid || ''"
            :choices="mergedChoices"
            :evidence="activeEvidence"
            :evidence-paragraph="activeEvidencePara"
            :font-size="fontSize"
            :highlight-core="highlightCore"
            :core-forms="coreForms"
            :disabled-lookup="passage.exam_mode"
            @select-blank="selectBlankByQid"
            @toast="(msg, type) => emit('toast', msg, type)"
          />

          <section class="quiz-pane">
            <!-- 题号导航 -->
            <div class="q-nav">
              <button
                v-for="(q, idx) in passage.questions"
                :key="q.qid"
                class="q-num num"
                :class="{
                  active: idx === currentQIndex,
                  correct: passage.answers?.[q.qid]?.correct === true,
                  wrong: passage.answers?.[q.qid]?.correct === false,
                  picked: !passage.answers?.[q.qid] && !!mergedChoices[q.qid],
                }"
                @click="selectQuestion(idx)"
              >
                {{ q.num }}
                <i
                  v-if="passage.answers?.[q.qid]"
                  class="q-dot"
                  :class="passage.answers[q.qid].correct ? 'ok' : 'bad'"
                ></i>
              </button>
            </div>

            <!-- 题目与解析 -->
            <div v-if="currentQuestion" ref="quizScrollRef" class="quiz-scroll">
              <span class="q-kicker">第 {{ currentQuestion.num }} 题</span>
              <h2 class="q-stem" :lang="passage.kind === 'cloze' ? 'zh-CN' : 'en'">
                {{ passage.kind === 'cloze' ? `请选择第 ${currentQuestion.num} 空最合适的单词` : currentQuestion.stem }}
              </h2>

              <!-- 仔细阅读 -->
              <div v-if="passage.kind === 'careful'" class="opts-list">
                <button
                  v-for="(opt, idx) in currentQuestion.options"
                  :key="idx"
                  class="opt-btn"
                  :class="optionBtnClass('ABCD'[idx], currentResult, currentPicked)"
                  :disabled="busy || !!currentResult"
                  @click="pickOption('ABCD'[idx])"
                >
                  <span class="opt-letter">{{ 'ABCD'[idx] }}</span>
                  <span class="opt-text" lang="en">{{ opt }}</span>
                  <Icon v-if="currentResult?.answer === 'ABCD'[idx]" name="check" :size="16" class="opt-mark ok" />
                  <Icon
                    v-else-if="currentResult && !currentResult.correct && currentResult.chosen === 'ABCD'[idx]"
                    name="x"
                    :size="16"
                    class="opt-mark bad"
                  />
                </button>
              </div>

              <!-- 选词填空 -->
              <div v-else-if="passage.kind === 'cloze'" class="wordbank-grid">
                <button
                  v-for="w in passage.wordbank"
                  :key="w.letter"
                  class="bank-btn"
                  :class="[
                    optionBtnClass(w.letter, currentResult, currentPicked),
                    { used: isClozeLetterUsed(w.letter) },
                  ]"
                  :disabled="busy || !!currentResult || isClozeLetterUsed(w.letter)"
                  @click="pickOption(w.letter)"
                >
                  <span class="bank-letter">{{ w.letter }}</span>
                  <span lang="en">{{ w.word }}</span>
                  <Icon v-if="isClozeLetterUsed(w.letter)" name="check" :size="13" class="used-mark" />
                </button>
              </div>

              <!-- 段落匹配 -->
              <div v-else class="match-wrap">
                <div class="match-grid">
                  <button
                    v-for="lbl in passage.labels"
                    :key="lbl"
                    class="match-btn"
                    :class="optionBtnClass(lbl, currentResult, currentPicked)"
                    :disabled="busy || !!currentResult"
                    @click="pickOption(lbl)"
                  >
                    {{ lbl }}
                  </button>
                </div>
                <button
                  v-if="currentPicked && passage.labels?.includes(currentPicked)"
                  class="locate-btn"
                  style="margin-top: 10px"
                  @click="articleRef?.locate(currentPicked)"
                >
                  跳至左栏 {{ currentPicked }} 段核对
                </button>
              </div>

              <!-- 解析卡片（完整保留全部干扰项分析） -->
              <div v-if="currentResult" class="analysis-box">
                <div class="analysis-head">
                  <span class="ans-status">
                    <i class="sem-dot" :class="currentResult.correct ? 'ok' : 'bad'"></i>
                    <strong>
                      {{
                        currentResult.correct
                          ? `回答正确 · ${currentResult.answer}`
                          : `回答错误 · 你选 ${currentResult.chosen}，正确答案 ${currentResult.answer}`
                      }}
                    </strong>
                  </span>
                  <button class="locate-btn" @click="articleRef?.locate()">定位原文</button>
                </div>

                <div v-if="currentResult.evidence" class="evidence-quote" lang="en">
                  <span class="ev-label">
                    原文依据{{ currentResult.evidence_paragraph ? `（第 ${currentResult.evidence_paragraph} 段）` : '' }}
                  </span>
                  <p>{{ currentResult.evidence }}</p>
                </div>

                <p v-if="currentResult.explanation" class="analysis-text">{{ currentResult.explanation }}</p>

                <div v-if="allDistractors.length" class="distractor-list">
                  <div class="dist-title">干扰项逐项拆解</div>
                  <div
                    v-for="[letter, reasonText] in allDistractors"
                    :key="letter"
                    class="dist-row"
                    :class="{ 'my-wrong': !currentResult.correct && currentResult.chosen === letter }"
                  >
                    <strong class="dist-letter" lang="en">{{ letter }}</strong>
                    <span>{{ reasonText }}</span>
                  </div>
                </div>

                <div v-if="currentResult.in_mistakes" class="reason-row">
                  <span>标注错因：</span>
                  <button
                    v-for="r in passage.reasons"
                    :key="r"
                    class="reason-chip"
                    :class="{ active: currentResult.error_reason === r }"
                    :disabled="busy"
                    @click="tagErrorReason(currentResult.key, r)"
                  >
                    {{ r }}
                  </button>
                </div>
              </div>
            </div>

            <!-- 底部操作栏 -->
            <footer class="quiz-foot">
              <div class="foot-left">
                <button
                  v-if="!passage.exam_mode && passage.passage_zh"
                  class="btn btn-ghost btn-sm"
                  @click="articleRef?.toggleZh()"
                >
                  参考译文
                </button>
                <button
                  v-if="passage.kind === 'cloze'"
                  class="btn btn-ghost btn-sm"
                  @click="articleRef?.locate()"
                >
                  定位第 {{ currentQuestion?.num }} 空
                </button>
                <button
                  class="btn btn-ghost btn-sm"
                  :disabled="currentQIndex <= 0"
                  @click="selectQuestion(currentQIndex - 1)"
                >
                  上一题
                </button>
              </div>
              <div class="foot-right">
                <button
                  v-if="!passage.exam_mode && !currentResult"
                  class="btn btn-primary"
                  :disabled="busy || !currentPicked"
                  @click="submitCurrentAnswer"
                >
                  提交本题
                </button>
                <button
                  v-else-if="currentQIndex < passage.questions.length - 1"
                  class="btn btn-primary"
                  @click="selectQuestion(currentQIndex + 1)"
                >
                  下一题 <Icon name="arrowRight" :size="15" />
                </button>
                <button
                  v-else-if="passage.exam_mode"
                  class="btn btn-primary"
                  @click="confirmBar = 'submit'"
                >
                  检查并交卷
                </button>
                <button v-else class="btn btn-soft" @click="view = 'papers'">
                  返回套卷总览
                </button>
              </div>
            </footer>
          </section>
        </div>
      </div>
    </template>

    <div v-else class="card empty-panel">
      {{ loading ? '正在加载真题内容…' : '暂无可用真题。' }}
    </div>
  </div>
</template>

<style scoped>
.reading-page {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.subpage-head {
  max-width: 1120px;
  width: 100%;
  margin: 0 auto 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.head-left,
.head-filters {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.head-left h1 {
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.year-group {
  max-width: 1120px;
  width: 100%;
  margin: 0 auto 24px;
}

.year-title {
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 400;
  color: var(--ink);
  margin-bottom: 10px;
}

.papers-table {
  overflow: hidden;
}

.paper-row {
  padding: 16px 22px;
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  flex-wrap: wrap;
}

.paper-row:last-child {
  border-bottom: none;
}

.paper-info {
  min-width: 210px;
}

.paper-name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
  color: var(--ink);
}

.paper-stat {
  display: block;
  margin-top: 3px;
  font-size: 12.5px;
  color: var(--muted);
}

.paper-sections {
  display: grid;
  grid-template-columns: repeat(4, minmax(116px, 1fr));
  gap: 10px;
  flex: 1;
  max-width: 640px;
}

.sec-chip {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 9px 11px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  background: var(--surface);
  text-align: left;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.sec-chip:hover {
  border-color: var(--ink);
  background: var(--surface-subtle);
}

.sec-chip.done {
  background: var(--green-soft);
  border-color: var(--green-border);
}

.sec-chip.active {
  background: var(--red-soft);
  border-color: var(--red-border);
}

.sec-top {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
}

.sec-top small {
  font-size: 11.5px;
  font-weight: 500;
  color: var(--muted);
}

.mini-track {
  height: 4px;
  border-radius: 2px;
  background: var(--surface-subtle);
  overflow: hidden;
}

.mini-fill {
  height: 100%;
  background: var(--ink);
  border-radius: 2px;
}

.sec-chip.done .mini-fill {
  background: var(--green);
}

.mistakes-card {
  max-width: 1120px;
  width: 100%;
  margin: 0 auto;
  overflow: hidden;
}

.mistake-item {
  padding: 16px 22px;
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.mistake-item:last-child {
  border-bottom: none;
}

.mistake-main {
  flex: 1;
  min-width: 260px;
}

.mistake-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--muted);
  flex-wrap: wrap;
}

.wrong-times {
  color: var(--red);
  font-weight: 600;
}

.mistake-prompt {
  margin-top: 6px;
  font-size: 14.5px;
  color: var(--ink);
}

.mistake-prompt[lang="en"] {
  font-family: var(--font-serif);
}

.mistake-ops {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* 做题工作台 */
.workspace-shell {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 40px);
  min-height: 520px;
}

.ws-topbar {
  min-height: 58px;
  padding: 8px 16px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.ws-left,
.ws-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ws-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--ink);
}

.sec-switcher {
  display: inline-flex;
  padding: 3px;
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
  gap: 2px;
}

.sec-pill {
  padding: 5px 11px;
  border-radius: 7px;
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-secondary);
  transition: background-color 0.15s ease, color 0.15s ease;
}

.sec-pill:hover {
  color: var(--ink);
}

.sec-pill.active {
  background: var(--surface);
  color: var(--ink);
  font-weight: 600;
  box-shadow: var(--shadow-sm);
}

.core-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  color: var(--ink-secondary);
  cursor: pointer;
}

.core-toggle input {
  accent-color: var(--ink);
}

.exam-clock {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: var(--radius-sm);
  background: var(--surface-subtle);
  color: var(--ink);
  font-size: 16px;
  font-weight: 600;
}

.exam-clock.urgent {
  background: var(--red-soft);
  color: var(--red);
}

.exam-score-pill {
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.exam-score-pill strong {
  font-size: 16px;
  color: var(--ink);
}

.confirm-strip {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 16px;
  border-radius: var(--radius-md);
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--amber);
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.confirm-strip.danger {
  border-left-color: var(--red);
}

/* 双栏暖纸工作区（无外层白卡） */
.dual-pane {
  flex: 1;
  min-height: 0;
  margin-top: 10px;
  border-top: 1px solid var(--border);
  display: grid;
  grid-template-columns: 1fr 440px;
  overflow: hidden;
}

.quiz-pane {
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
  background: var(--bg);
}

.q-nav {
  padding: 16px 26px 12px;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.q-num {
  position: relative;
  min-width: 38px;
  height: 32px;
  padding: 0 8px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: var(--surface);
  font-size: 14px;
  color: var(--ink-secondary);
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.q-num:hover {
  border-color: var(--ink);
  color: var(--ink);
}

.q-num.picked {
  border-color: var(--ink);
  color: var(--ink);
  font-weight: 600;
}

.q-num.active {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--surface);
}

.q-dot {
  position: absolute;
  left: 50%;
  bottom: -4px;
  transform: translateX(-50%);
  width: 5px;
  height: 5px;
  border-radius: 50%;
}

.q-dot.ok { background: var(--green); }
.q-dot.bad { background: var(--red); }

.quiz-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 8px 26px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.q-kicker {
  font-size: 12px;
  color: var(--muted);
}

.q-stem {
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 400;
  line-height: 1.5;
  color: var(--ink);
}

.q-stem[lang="zh-CN"] {
  font-family: var(--font-sans);
  font-size: 16px;
  font-weight: 600;
}

.opts-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.opt-btn {
  width: 100%;
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 11px;
  border: 1px solid var(--border);
  background: var(--surface);
  text-align: left;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.opt-btn:enabled:hover {
  border-color: var(--border-strong);
}

.opt-letter {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  flex: none;
  margin-top: 1px;
}

.opt-text {
  flex: 1;
  font-family: var(--font-serif);
  font-size: 15.5px;
  line-height: 1.5;
  color: var(--ink);
}

.opt-selected {
  border-color: var(--ink) !important;
}

.opt-selected .opt-letter {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--surface);
}

.opt-correct {
  background: var(--green-soft) !important;
  border-color: var(--green-border) !important;
  opacity: 1 !important;
}

.opt-correct .opt-letter {
  background: var(--green);
  border-color: var(--green);
  color: var(--surface);
}

.opt-wrong {
  background: var(--red-soft) !important;
  border-color: var(--red-border) !important;
  opacity: 1 !important;
}

.opt-wrong .opt-letter {
  background: var(--red);
  border-color: var(--red);
  color: var(--surface);
}

.opt-dim {
  opacity: 0.72 !important;
}

.opt-mark {
  flex: none;
  margin-top: 4px;
}

.opt-mark.ok { color: var(--green); }
.opt-mark.bad { color: var(--red); }

.wordbank-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.bank-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--surface);
  font-size: 14.5px;
  text-align: left;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.bank-btn [lang="en"] {
  font-family: var(--font-serif);
}

.bank-btn:enabled:hover {
  border-color: var(--border-strong);
}

.bank-btn.used {
  background: var(--surface-subtle);
  color: var(--muted);
  text-decoration: line-through;
}

.bank-letter {
  font-size: 12px;
  font-weight: 600;
  color: var(--muted);
  min-width: 16px;
}

.used-mark {
  margin-left: auto;
  color: var(--muted);
}

.match-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 8px;
}

.match-btn {
  height: 38px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--surface);
  font-weight: 600;
  font-size: 14px;
  color: var(--ink);
}

.match-btn:enabled:hover {
  border-color: var(--ink);
}

/* 解析区 */
.analysis-box {
  margin-top: 4px;
  padding: 16px 18px;
  border-radius: 12px;
  background: var(--surface);
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.analysis-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.ans-status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13.5px;
  color: var(--ink);
}

.sem-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex: none;
}

.sem-dot.ok { background: var(--green); }
.sem-dot.bad { background: var(--red); }

.locate-btn {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink-secondary);
  padding-bottom: 1px;
  border-bottom: 1px solid var(--border-strong);
  transition: color 0.15s ease, border-color 0.15s ease;
}

.locate-btn:hover {
  color: var(--ink);
  border-bottom-color: var(--ink);
}

.evidence-quote {
  font-family: var(--font-serif);
  font-size: 13.5px;
  line-height: 1.6;
  padding: 9px 12px;
  border-left: 3px solid var(--marker-strong);
  background: var(--marker-soft);
  border-radius: 0 6px 6px 0;
  color: var(--ink);
}

.ev-label {
  display: block;
  font-family: var(--font-sans);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  margin-bottom: 3px;
}

.analysis-text {
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--ink-secondary);
}

.distractor-list {
  display: flex;
  flex-direction: column;
  padding-top: 8px;
  border-top: 1px solid var(--border);
}

.dist-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--muted);
  margin-bottom: 6px;
}

.dist-row {
  display: flex;
  gap: 8px;
  padding: 7px 4px;
  border-top: 1px solid var(--border);
  font-size: 13px;
  line-height: 1.6;
  color: var(--ink-secondary);
}

.dist-row:first-of-type {
  border-top: none;
}

.dist-letter {
  font-family: var(--font-serif);
  font-size: 13.5px;
  color: var(--ink);
  min-width: 14px;
}

.dist-row.my-wrong {
  background: var(--red-soft);
  border-radius: 6px;
  padding: 7px 8px;
  color: var(--ink);
}

.reason-row {
  padding-top: 10px;
  border-top: 1px solid var(--border);
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--muted);
}

.reason-chip {
  padding: 3px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  font-size: 12px;
  color: var(--ink-secondary);
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.reason-chip:hover {
  border-color: var(--ink);
  color: var(--ink);
}

.reason-chip.active {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--surface);
}

.quiz-foot {
  padding: 12px 26px 14px;
  border-top: 1px solid var(--border);
  background: var(--bg);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.foot-left,
.foot-right {
  display: flex;
  align-items: center;
  gap: 6px;
}

.empty-panel {
  max-width: 680px;
  margin: 48px auto;
  padding: 44px;
  text-align: center;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.empty-icon {
  color: var(--border-strong);
}

.empty-panel h3 {
  font-size: 15px;
  font-weight: 600;
  color: var(--ink);
}

@media (max-width: 1360px) {
  .ws-topbar {
    min-height: 50px;
    padding: 6px 12px;
    gap: 6px;
  }
  .ws-left,
  .ws-right {
    gap: 4px;
  }
  .ws-title {
    font-size: 14px;
  }
  .sec-pill {
    padding: 4px 8px;
    font-size: 12.5px;
  }
  .dual-pane {
    grid-template-columns: 1fr 400px;
  }
}

@media (max-width: 1024px) {
  .dual-pane {
    grid-template-columns: 1fr;
    overflow-y: auto;
  }
  .paper-sections {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
