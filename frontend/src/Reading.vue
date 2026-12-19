<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import ReadingArticle from './ReadingArticle.vue'
import ReadingIndex from './ReadingIndex.vue'
import { clockText, sectionTitle } from './reading.js'

const props = defineProps({ study:Object, busy:Boolean, library:Object })
const emit = defineEmits(['act'])
const view = ref('')
const size = ref('中')
const highlight = ref(false)
const article = ref(null)
const quiz = ref(null)
const index = ref(0)
const pending = ref({})
const prompt = ref('')
const minutes = ref('10')
const now = ref(Date.now())
let timer
onMounted(() => { timer = setInterval(() => { now.value = Date.now() }, 500) })
onUnmounted(() => clearInterval(timer))

const passage = computed(() => props.study.passage)
const paper = computed(() => props.study.papers.find(p => p.label === props.study.label))
const section = computed(() => paper.value.sections.find(s => s.id === passage.value.id))
const timed = computed(() => !!props.study.deadline)
const remaining = computed(() => props.study.deadline - now.value/1000)
const question = computed(() => passage.value.questions[index.value] || passage.value.questions[0])
const result = computed(() => props.study.answers[question.value.num])
const mistake = computed(() => props.study.mistakes.find(m => m.key === result.value?.key))
const choices = computed(() => timed.value ? props.study.picks : {
  ...pending.value, ...Object.fromEntries(Object.entries(props.study.answers).map(([k,r]) => [k,r.chosen])),
})
const picked = computed(() => choices.value[question.value.num])
const left = computed(() => passage.value.questions.filter(q => !props.study.answers[q.num] && !choices.value[q.num]).length)
const next = computed(() => {
  const all = props.study.papers.flatMap(e => e.sections)
  return all[all.findIndex(p => p.id === passage.value.id) + 1]
})

function go(action,value) {
  prompt.value = ''
  view.value = ''
  emit('act',action,value)
}

function select(i) {
  index.value = i
  quiz.value?.scrollTo(0,0)
}
function selectBlank(num) {
  select(passage.value.questions.findIndex(q => q.num===num))
}
watch(() => [passage.value.id, props.study.retry, props.study.deadline, !!props.study.report].join(':'), () => {
  select(Math.max(0, passage.value.questions.findIndex(q => !props.study.answers[q.num] && !props.study.picks[q.num])))
  pending.value = {}
  prompt.value = ''
}, { immediate:true })

// 已判错的词仍可用于其他空位，避免一次失误锁住后续正确答案。
function used(letter) {
  return passage.value.kind === 'cloze' && Object.entries(choices.value).some(([num,value]) =>
    Number(num)!==question.value.num && value===letter && props.study.answers[num]?.correct !== false)
}
function choose(letter) {
  if (props.busy || result.value) return
  const num = question.value.num
  const value = picked.value === letter ? '' : letter
  if (timed.value) emit('act','pick',num+(value || '-'))
  else if (passage.value.kind === 'careful') emit('act','answer',num+letter)
  else pending.value[num] = value
}
function optionClass(letter) {
  return { correct:result.value?.answer===letter, wrong:result.value && !result.value.correct && picked.value===letter,
    chosen:!result.value && picked.value===letter }
}
</script>

<template>
  <ReadingIndex v-if="view" :study="study" :busy="busy" :view="view" @close="view=''"
    @go="go" @act="(a,v) => emit('act',a,v)" />
  <div v-else class="reader">
    <header>
      <template v-if="!timed">
        <button @click="view='papers'"><Icon name="back" /> 套卷总览</button>
        <button @click="view='mistakes'">错题本 ({{ study.mistakes.length }})</button>
      </template>
      <h1>{{ study.label }}</h1>
      <div class="tools">
        <template v-if="timed">
          <strong role="timer">剩余 {{ clockText(remaining) }}</strong>
          <button class="primary" :disabled="busy" @click="prompt='submit'">交卷</button>
        </template>
        <template v-else-if="study.report">
          <strong>答对 {{ study.report.correct }}/{{ study.report.total }} · 用时 {{ clockText(study.report.seconds) }}</strong>
          <button :disabled="busy" @click="go('learn')">返回学习</button>
        </template>
        <template v-else-if="study.retry">
          <strong>错题重练</strong>
          <button @click="go('learn')">返回学习</button>
        </template>
        <template v-else>
          <button v-if="section.tested" @click="go('report',passage.id)">最近成绩</button>
          <button v-else-if="Object.keys(study.answers).length===passage.questions.length" @click="view='papers'">
            本篇答对 {{ Object.values(study.answers).filter(r=>r.correct).length }} 题
          </button>
          <button class="outline" @click="prompt='exam'">考试模式</button>
        </template>
        <select v-model="size" aria-label="正文字号">
          <option v-for="s in ['小','中','大']" :key="s" :value="s">字号{{ s }}</option>
        </select>
      </div>
    </header>
    <div v-if="prompt" class="confirm panel">
      <template v-if="prompt==='exam'">
        <label>本篇限时 <select aria-label="本篇限时" v-model="minutes">
          <option v-for="n in [5,10,15,20]" :key="n" :value="String(n)">{{ n }} 分钟</option>
        </select></label>
        <span>离开页面仍计时，到时自动交卷。</span>
        <button class="primary" :disabled="busy" @click="go('exam',minutes)">开始考试</button>
      </template>
      <template v-else>
        <span>{{ left ? '还有 ' + left + ' 题未答，未答题按错误计。' : '已全部作答。' }}交卷后统一判分。</span>
        <button class="primary" :disabled="busy" @click="go('submit')">确认交卷</button>
      </template>
      <button @click="prompt=''">取消</button>
    </div>
    <div v-else class="sections">
      <strong v-if="timed || study.retry">{{ sectionTitle(passage) }} · {{ timed ? '考试中' : '第 ' + study.retry + ' 题' }}</strong>
      <template v-else>
        <button v-for="s in paper.sections" :key="s.id" :aria-pressed="passage.id===s.id"
                :disabled="busy" @click="go('open',s.id)">{{ sectionTitle(s) }}</button>
      </template>
      <label v-if="!timed"><input type="checkbox" v-model="highlight"> 标出未掌握词</label>
      <span v-else>已答 {{ Object.keys(study.picks).length }} / {{ passage.questions.length }} 题</span>
    </div>

    <div class="panel columns" :class="{ large:size==='大', small:size==='小' }">
      <ReadingArticle ref="article" :study="study" :library="library" :busy="busy" :question="question"
        :result="result" :choices="choices" :highlight="highlight" @select="selectBlank" @act="(a,v) => emit('act',a,v)" />
      <section class="right">
        <div class="numbers">
          <button v-for="(q,i) in passage.questions" :key="q.num" :aria-pressed="index===i"
            :class="{answered:choices[q.num],missed:study.answers[q.num]?.correct===false}" @click="select(i)">{{ q.num }}</button>
        </div>
        <div ref="quiz" class="quiz">
          <h2 :lang="passage.kind==='cloze' ? 'zh-CN' : 'en'">{{ question.stem }}</h2>
          <template v-if="passage.kind==='careful'">
            <button v-for="(option,i) in question.options" :key="i" class="choice" :disabled="busy || !!result"
              :class="optionClass('ABCD'[i])" @click="choose('ABCD'[i])">
              <span>{{ 'ABCD'[i] }}</span>{{ option }}
              <b v-if="result?.answer==='ABCD'[i]">✓</b><b v-else-if="result?.chosen==='ABCD'[i]">×</b>
            </button>
          </template>
          <div v-else-if="passage.kind==='cloze'" class="bank">
            <button v-for="w in passage.wordbank" :key="w.letter" :class="optionClass(w.letter)"
              :disabled="busy || !!result || used(w.letter)" @click="choose(w.letter)">
              <span>{{ w.letter }}</span> {{ w.word }}<small v-if="used(w.letter)"> ✓</small>
            </button>
          </div>
          <template v-else>
            <div class="letters">
              <button v-for="letter in passage.labels" :key="letter" :class="optionClass(letter)"
                :disabled="busy || !!result" @click="choose(letter)">{{ letter }}</button>
            </div>
            <button v-if="passage.labels.includes(picked)" class="jump" @click="article.locate(picked)">跳至 {{ picked }} 段 ›</button>
          </template>
          <div v-if="result" class="feedback" role="status">
            <strong :class="{incorrect:!result.correct}">
              {{ result.correct ? '回答正确' : (result.chosen==='未作答' ? '未作答，' : '')+'正确答案 '+result.answer }}
            </strong>
            <button @click="article.locate()">定位原文 ›</button>
            <p>{{ result.explanation }}</p>
            <p v-if="result.distractors?.[result.chosen]">{{ result.distractors[result.chosen] }}</p>
            <select v-if="mistake" aria-label="标注错因" :value="mistake.reason" :disabled="busy"
              @change="emit('act','reason',mistake.key+'|'+$event.target.value)">
              <option disabled value="">标注错因</option>
              <option v-for="r in study.reasons" :key="r">{{ r }}</option>
            </select>
          </div>
        </div>
        <footer>
          <button v-if="!timed && !result && passage.kind!=='careful'" class="primary" :disabled="busy || !picked"
            @click="emit('act','answer',question.num+picked)">确认答案</button>
          <button v-else-if="study.retry" class="outline" @click="view='mistakes'">返回错题本</button>
          <button v-else-if="index < passage.questions.length-1" class="primary" @click="select(index+1)">下一题 <Icon name="arrow" /></button>
          <button v-else-if="timed" class="primary" @click="prompt='submit'">检查并交卷</button>
          <button v-else-if="next && !study.report" class="primary" :disabled="busy" @click="go('open',next.id)">下一篇 <Icon name="arrow" /></button>
          <button v-else class="outline" @click="view='papers'">返回总览</button>
          <button v-if="passage.kind==='cloze'" class="jump" @click="article.locate()">定位空位</button>
        </footer>
      </section>
    </div>
  </div>
</template>

<style scoped>
.reader { display:flex; flex-direction:column; gap:.7em; height:calc(100dvh - 2 * var(--gap)); min-height:31em }
header,.tools,.numbers,.sections,.confirm,footer { display:flex; align-items:center; gap:.65em; flex-wrap:wrap }
header { font-size:.9em }
h1 { font-size:1.24em }
.tools { margin-left:auto }
header button:not(.primary),.numbers button,.sections button { border:1px solid #b8c7e4; background:white;
  border-radius:.38em; padding:.28em .6em }
.sections,.confirm { font-size:.9em }
.sections label,.sections span { margin-left:auto }
.sections input { accent-color:var(--blue); vertical-align:middle }
.confirm { padding:.45em .8em }
.columns { flex:1; min-height:0; display:grid; grid-template-columns:54fr 46fr; overflow:hidden; --body:1.12em }
.columns.large { --body:1.32em }
.columns.small { --body:.96em }
.right { min-width:0; min-height:0; display:flex; flex-direction:column; gap:.8em; padding:1em 1.15em }
.quiz { flex:1; overflow:auto; scrollbar-width:thin; padding-right:.42em }
.numbers { gap:.32em }
.numbers button { padding:.25em .43em; font-size:.86em }
.answered { color:var(--blue); border-color:var(--blue) !important }
.missed { color:#a32b1d; background:#fff3ef !important }
.reader [aria-pressed=true] { background:var(--blue) !important; color:white; border-color:var(--blue) }
.quiz h2,.choice { font-family:Georgia,"Times New Roman",serif; font-size:var(--body); color:#101d38 }
.quiz h2 { margin:0 0 .6em }
.choice,.letters button,.bank button { border:1px solid var(--line); border-radius:.5em; line-height:1.3 }
.choice { width:100%; display:flex; text-align:left; gap:.8em; align-items:baseline; padding:.42em .65em; margin:.35em 0 }
.choice:disabled,.letters button:disabled,.bank button:disabled { opacity:1 }
.quiz button:enabled:hover,.chosen,.correct { background:#e9eeff; border-color:#8698ff }
.choice b { margin-left:auto; color:#147647 }
.wrong { background:#fff2ef; border-color:#e49c97 }
.wrong b { color:#aa2424 }
.bank,.letters { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.4em; font-size:.9em }
.bank button { text-align:left; padding:.42em .58em; overflow-wrap:anywhere }
.bank button:has(small) { background:#eff2f7; color:#697389 }
.bank span { color:var(--muted);font-size:.86em }
.letters { grid-template-columns:repeat(6,1fr) }
.letters button { padding:.55em 0 }
.jump,.feedback button { color:var(--blue); text-decoration:underline }
.jump { margin:.35em 0 }
.feedback { margin-top:1em; font-size:.92em; line-height:1.7 }
.feedback strong { color:#176437; background:#e9f7ec; padding:.25em .45em; margin-right:.65em }
.feedback .incorrect { color:#972920; background:#fff0ec }
.feedback p { margin:.5em 0; color:var(--ink) }
.primary { min-width:6em }
@media(max-width:960px) {
  .reader { height:calc(100dvh - 10em) }
}
@media(max-width:760px) {
  .reader { height:auto; gap:.55em }
  .columns { display:block }
  .right { padding:.75em }
  .quiz { overflow:visible }
  header,.sections,.numbers { gap:.25em; font-size:.84em }
  .tools { margin:0 }
  header button:not(.primary),.sections button { padding:.38em .42em }
  .sections label { margin-left:0 }
}
</style>
