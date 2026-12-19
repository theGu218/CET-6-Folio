<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import Icon from './Icon.vue'
import LookupText from './LookupText.vue'
import Definition from './Definition.vue'
import { paragraphParts } from './study.js'

const props = defineProps({ study: Object, busy: Boolean, library: Object })
const definition = ref(null)
const highlight = ref(false)
const emit = defineEmits(['act'])
const passage = computed(() => props.study.passage)
const papers = computed(() => props.study.papers)
const paper = computed(() => papers.value.find(e => e.label === props.study.label))
const index = ref(0)
const question = computed(() => passage.value.questions[index.value])
const result = computed(() => props.study.answers[question.value.num])
const next = computed(() => {
  const all = papers.value.flatMap(e => e.passages)
  return all[all.findIndex(p => p.id === passage.value.id) + 1]
})
const text = ref(null)
const quiz = ref(null)
const tab = ref('')
const large = ref(false)
const paragraphs = computed(() => passage.value.paragraphs.map(p => paragraphParts(p, result.value?.evidence)))

function select(i) {
  index.value = i
  quiz.value?.scrollTo(0, 0)
}
watch(() => passage.value.id, () => {
  const i = passage.value.questions.findIndex(q => !props.study.answers[q.num])
  select(Math.max(i, 0))
  tab.value = ''
  text.value?.scrollTo(0, 0)
}, { immediate: true })

async function locate() {
  tab.value = ''
  await nextTick()
  const target = text.value.querySelector('mark') ||
    text.value.children[result.value.evidence_paragraph - 1]
  target?.scrollIntoView({ block: 'center' })
}
</script>

<template>
  <div class="reader">
    <header>
      <a href="#/home" aria-label="返回今日学习"><Icon name="back" /></a>
      <select aria-label="选择套卷" :value="paper.passages[0].id" :disabled="busy"
              @change="emit('act','open',$event.target.value)">
        <option v-for="e in papers" :key="e.label" :value="e.passages[0].id">{{ e.label }}</option>
      </select>
      <h1>仔细阅读</h1><span>学习模式</span>
      <button :aria-pressed="large" aria-label="放大正文" @click="large=!large">Aa</button>
    </header>
    <div class="passages">
      <button v-for="p in paper.passages" :key="p.id" :aria-pressed="passage.id === p.id"
        :disabled="busy" @click="emit('act','open',p.id)">{{ p.title }}</button>
      <label><input type="checkbox" v-model="highlight"> 标出未掌握词</label>
    </div>
    <div class="panel columns" :class="{ large }">
      <section class="left">
        <article ref="text" tabindex="0" aria-label="阅读原文与辅助材料">
          <template v-if="!tab">
            <p v-for="(parts,i) in paragraphs" :key="i" lang="en">
              <small>{{ String(i+1).padStart(2,'0') }}</small>
              <component v-for="(part,j) in parts" :key="j" :is="j===1 ? 'mark' : 'span'"><LookupText
                :text="part" :passage="passage.id" :library="library" :highlight="highlight"
                :states="study.states" @lookup="entry => definition.show(entry)" /></component>
            </p>
          </template>
          <div v-else-if="tab === '参考译文'">{{ passage.passage_zh }}</div>
          <template v-else-if="tab === '重点词汇'">
            <div v-for="v in passage.vocabulary" :key="v.word"><b>{{ v.word }}</b>　{{ v.meaning }}<br>{{ v.note }}</div>
          </template>
          <div v-else>{{ passage.long_sentence.sentence }}<br><br>{{ passage.long_sentence.analysis }}</div>
        </article>
        <div class="tabs">
          <button v-for="t in ['参考译文','重点词汇','长难句']" :key="t" :aria-pressed="tab === t"
            @click="tab = tab === t ? '' : t">{{ tab === t ? '返回原文' : t }}</button>
        </div>
      </section>
      <section class="right">
        <div class="numbers">
          <button v-for="(q,i) in passage.questions" :key="q.num" :aria-pressed="index === i"
            :class="{ answered:study.answers[q.num] }" @click="select(i)">{{ q.num }}</button>
        </div>
        <div ref="quiz" class="quiz">
          <h2 lang="en">{{ question.stem }}</h2>
          <button v-for="(option,i) in question.options" :key="i" class="choice" :disabled="busy || !!result"
            :class="{ correct:result?.answer === 'ABCD'[i], wrong:result && !result.correct && result.chosen === 'ABCD'[i] }"
            @click="emit('act','answer',question.num + 'ABCD'[i])">
            <span>{{ 'ABCD'[i] }}</span>{{ option }}
            <b v-if="result?.answer === 'ABCD'[i]">✓</b>
            <b v-else-if="result?.chosen === 'ABCD'[i]">×</b>
          </button>
          <div v-if="result" class="feedback" role="status">
            <strong>{{ result.correct ? '回答正确' : '正确答案 ' + result.answer }}</strong>
            <button @click="locate">定位原文 ›</button>
            <p>{{ result.explanation }}</p>
          </div>
        </div>
        <button v-if="index < passage.questions.length-1" class="primary" @click="select(index+1)">下一题 <Icon name="arrow" /></button>
        <button v-else-if="next" class="primary" :disabled="busy" @click="emit('act','open',next.id)">下一篇 <Icon name="arrow" /></button>
        <a v-else class="primary" href="#/home">返回首页</a>
      </section>
    </div>
    <Definition ref="definition" :study="study" :busy="busy" @act="(a,v) => emit('act',a,v)" />
  </div>
</template>

<style scoped>
.reader { display:flex; flex-direction:column; gap:.7em; height:calc(100dvh - 2 * var(--gap)); min-height:31em }
header,.numbers,.tabs { display:flex; align-items:center; gap:.65em }
header span { margin-left:auto; font-size:.9em }
h1,select { font-size:1.12em }
select { font-weight:600; border-color:transparent; background:transparent }
.passages button,.numbers button,header button { border:1px solid #b8c7e4; background:white;
  border-radius:.38em; padding:.23em 1em }
.passages button:first-child { border-radius:.38em 0 0 .38em }
.passages button:last-of-type { border-radius:0 .38em .38em 0 }
.passages label { margin-left:1em; font-size:.85em; white-space:nowrap; cursor:pointer }
.passages input { accent-color:var(--blue); vertical-align:middle }
@media(max-width:570px) { .passages label { display:block; margin:.6em 0 0 } }
.columns { flex:1; min-height:0; display:grid; grid-template-columns:54fr 46fr; overflow:hidden;
  --body:1.12em }
.columns.large { --body:1.38em }
.left,.right { min-width:0; min-height:0; display:flex; flex-direction:column; gap:.9em; padding:1em 1.15em }
.left { border-right:1px solid var(--line) }
article,.quiz { flex:1; overflow:auto; scrollbar-width:thin; padding-right:.42em }
article p,.quiz h2,.choice { font-family:Georgia,"Times New Roman",serif; font-size:var(--body); color:#101d38 }
article p { position:relative; padding-left:1.95em; line-height:1.46; margin-bottom:1em }
article div { white-space:pre-line; margin-bottom:1em; line-height:1.7; font-size:var(--body) }
article small { position:absolute; left:0; top:.27em; font: .75em "Segoe UI",sans-serif; color:var(--muted) }
mark { background:#fff0ac; color:inherit; border-radius:.15em }
.tabs { border-top:1px solid var(--line); padding-top:.5em; font-size:.94em }
.tabs [aria-pressed=true],.feedback button { color:var(--blue); text-decoration:underline }
.numbers { gap:.4em }
.numbers button { padding:.25em .65em; font-size:.92em }
.answered { color:var(--blue); border-color:var(--blue) !important }
.reader [aria-pressed=true]:not(.tabs button) { background:var(--blue); color:white; border-color:var(--blue) }
.quiz h2 { margin:0 0 .7em }
.choice { width:100%; display:flex; text-align:left; gap:.8em; align-items:baseline;
  border:1px solid var(--line); padding:.42em .65em; border-radius:.5em; margin:.35em 0; line-height:1.3 }
.choice:disabled { opacity:1 }
.choice:enabled:hover,.correct { background:#e9eeff; border-color:#8698ff }
.choice b { margin-left:auto; color:#147647 }
.wrong { background:#fff2ef; border-color:#e49c97 }
.wrong b { color:#aa2424 }
.feedback { margin-top:1em; font-size:.92em; line-height:1.7 }
.feedback strong { color:#176437; background:#e9f7ec; padding:.25em .45em; margin-right:.65em }
.feedback p { margin-top:.5em; color:var(--ink) }
.primary { align-self:flex-start; min-width:10em }
@media(max-width:960px) {
  .reader { height:calc(100dvh - 8em) }
}
@media(max-width:760px) {
  .reader { height:auto }
  header { gap:.3em }
  header span,h1 { display:none }
  header button { margin-left:auto; padding:.25em .6em }
  select { font-size:1em }
  .columns { display:block }
  .left { height:46dvh; border:0; border-bottom:1px solid var(--line) }
  .left,.right { padding:.75em }
  .tabs,.numbers { justify-content:space-between; gap:.1em }
  .quiz { overflow:visible }
}
</style>
