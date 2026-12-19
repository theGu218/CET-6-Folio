<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import Pronounce from './Pronounce.vue'
import Icon from './Icon.vue'
import { modes } from './words.js'
import { splitEvidence } from './study.js'

const props = defineProps({ study: Object, busy: Boolean })
const emit = defineEmits(['act','source'])
const word = computed(() => props.study.word)
const hint = ref(false)
const voice = ref(null)
const ratings = [['know', '认识'], ['fuzzy', '模糊'], ['forget', '忘记']]
const example = computed(() => {
  const item = word.value
  const sentence = item.source?.sentence || item.example
  const match = item.source?.matched_word || item.word
  const start = sentence.toLowerCase().indexOf(match.toLowerCase())
  return splitEvidence(sentence, start < 0 ? '' : sentence.slice(start, start + match.length))
})

watch(word, (current, previous) => {
  if (current?.word !== previous?.word || (!current?.meaning && previous?.meaning)) {
    hint.value = false
  }
})

function shortcut(e) {
  if (document.querySelector('dialog[open]') || e.target.closest('input,select,textarea')) return
  if (props.busy || e.ctrlKey || e.altKey || e.metaKey || e.repeat || e.isComposing) return
  const key = e.key.toLowerCase()
  const w = word.value
  if (key === 'z' && props.study.canUndo) emit('act', 'undo')
  else if (!w) return
  else if (key === 's') emit('act', 'star')
  else if (key === 'r') voice.value?.speak(e.shiftKey)
  else if (!w.meaning && key === 'h') hint.value = true
  else if (!w.meaning && key === 'x') emit('act', 'reduce')
  else if (!w.meaning && /^[123]$/.test(key)) emit('act', ratings[Number(key) - 1][0])
  else if (w.meaning && [' ', 'enter'].includes(key) && !e.target.closest('a,button')) emit('act', 'next')
  else return
  e.preventDefault()
}
onMounted(() => window.addEventListener('keydown', shortcut))
onUnmounted(() => window.removeEventListener('keydown', shortcut))
</script>

<template>
  <section class="panel recall">
    <header>
      <a href="#/home"><Icon name="back" /> {{ modes[study.mode] }}</a>
      <div>{{ study.done }} / {{ study.total }}
        <progress :value="study.done" :max="study.total || 1"></progress>
      </div>
      <button v-if="word" title="收藏或取消收藏 (S)" :disabled="busy"
              :aria-pressed="study.starred" @click="emit('act','star')">
        <Icon name="star" /> {{ study.starred ? '已收藏' : '收藏' }}
      </button>
    </header>
    <article v-if="word" aria-live="polite">
      <h1 lang="en">{{ word.word }}
        <Pronounce ref="voice" :word="word.word" />
      </h1>
      <p>{{ word.phonetic ? '/' + word.phonetic + '/' : '' }}　<i>{{ word.pos }}</i>　｜　真题出现 {{ word.exam_freq }} 次</p>
      <h2 v-if="word.meaning">{{ word.meaning }}</h2>
      <template v-if="hint || word.meaning">
        <template v-if="word.source || word.example">
          <div class="sentence" lang="en">{{ example[0] }}<mark v-if="example[1]">{{ example[1] }}</mark>{{ example[2] }}</div>
          <button v-if="word.source" class="source" @click="emit('source',word.source)">
            {{ word.source.exam_label }} · {{ word.source.section }} ↗
          </button>
          <span v-else class="source">词库例句</span>
        </template>
        <p v-else>暂无例句，可直接评定。</p>
      </template>
      <button v-else class="outline" @click="hint=true">查看例句　H</button>
      <p v-for="note in word.notes" :key="note">{{ note }}</p>
      <p v-if="word.meaning">下次复习　{{ word.next_review }}</p>
    </article>
    <article v-else>
      <h2>{{ study.total ? '本轮背词已完成' : '当前队列暂无可练习的词' }}</h2>
      <button v-if="study.mode !== 'daily'" class="primary" :disabled="busy" @click="emit('act','mode','daily')">回到今日背词</button>
      <a v-else class="primary" href="#/home">返回首页</a>
    </article>
    <footer>
      <div v-if="word && !word.meaning" class="ratings">
        <button v-for="([action, name], i) in ratings" :key="action" :class="action"
                :disabled="busy" @click="emit('act',action)"><kbd>{{ i+1 }}</kbd> {{ name }}</button>
      </div>
      <button v-else-if="word" class="primary" :disabled="busy" @click="emit('act','next')">
        {{ study.done === study.total ? '完成本轮' : '下一个' }}　空格 / Enter
      </button>
      <div class="tools">
        <button :disabled="busy || !study.canUndo" @click="emit('act','undo')"><Icon name="undo" /> 撤销 <b>Z</b></button>
        <button v-if="word && !word.meaning" :disabled="busy" @click="emit('act','reduce')"><Icon name="skip" /> 太简单 <b>X</b></button>
      </div>
    </footer>
  </section>
</template>

<style scoped>
.recall { min-height:calc(100dvh - var(--gap) * 2 - 3.6em); padding:1em 1.65em;
  display:flex; flex-direction:column }
header { display:grid;grid-template-columns:1fr 1.2fr 1fr; align-items:center; text-align:center;
  padding-bottom:1em; border-bottom:1px solid var(--line) }
header a { justify-self:start; font-weight:bold }
header button { justify-self:end }
[aria-pressed=true] { color:var(--blue) }
[aria-pressed=true] svg { fill:#ffdc74 }
article { flex:1; padding:1em 0; display:flex; flex-direction:column; align-items:flex-start; gap:.72em }
h1 { font-size:clamp(2.6em,6vw,4.6em); line-height:1.12; max-width:100%; overflow-wrap:anywhere; letter-spacing:-.035em }
h2 { font-size:1.23em }
article p { font-size:1.13em }
.sentence { font-size:1.45em; line-height:1.55; margin-top:.45em }
.source,mark { color:var(--blue) }
.source { padding:0; text-align:left }
.source:hover { text-decoration:underline }
mark { background:#e6ecff; border-radius:.2em; font-weight:bold }
footer { text-align:center; border-top:1px solid var(--line); padding-top:1.5em }
.ratings,.tools { display:flex; justify-content:center; gap:1em }
.ratings button { flex:1; border:1px solid; border-radius:.5em; font-size:1.45em; font-weight:bold; padding:.62em .1em }
.know { background:#effbef; color:#14602b }
.fuzzy { background:#fff7e6; color:#9c5502 }
.forget { background:#ffeded; color:#b51d1d }
.ratings button:enabled:hover { color:inherit; filter:brightness(.95) }
kbd { display:inline-block; border:1px solid; border-radius:.28em; padding:0 .35em; font:inherit; font-size:.85em }
.tools { margin-top:1.3em; gap:2em }
@media(max-width:700px) {
  .recall { margin:0; min-height:70dvh; padding:1em }
  header { font-size:.88em; grid-template-columns: 1fr .9fr 1fr }
  .ratings { gap:.4em }
  .ratings button { font-size:1em }
  .sentence { font-size:1.17em }
  article p { font-size:1em }
}
</style>
