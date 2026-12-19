<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import LookupText from './LookupText.vue'
import Definition from './Definition.vue'
import { paragraphParts } from './study.js'
import { passagePieces } from './reading.js'

const props = defineProps({
  study:Object, library:Object, busy:Boolean, question:Object, result:Object, choices:Object, highlight:Boolean,
})
defineEmits(['act','select'])
const passage = computed(() => props.study.passage)
const definition = ref(null)
const text = ref(null)
const tab = ref('')
const paragraphs = computed(() => passage.value.paragraphs.map(p =>
  paragraphParts(p, props.result?.evidence).map(passagePieces)))
const bank = computed(() => Object.fromEntries((passage.value.wordbank || []).map(w => [w.letter,w.word])))
const tabs = computed(() => {
  const list = ['参考译文']
  if (passage.value.vocabulary?.length) list.push('重点词汇')
  if (passage.value.long_sentence) list.push('长难句')
  return list
})

async function locate(label) {
  tab.value = ''
  await nextTick()
  const article = text.value
  if (!article) return
  const target = label ? article.querySelector('[data-label="' + label + '"]') :
    article.querySelector('mark') || article.querySelector('.blank.current') ||
    article.children[props.result?.evidence_paragraph - 1]
  target?.scrollIntoView({ block:'center', behavior:matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
}

watch(() => [passage.value.id, props.study.retry, props.study.deadline].join(':'), async () => {
  tab.value = ''
  await nextTick()
  text.value?.scrollTo(0,0)
  if (props.study.retry && passage.value.kind === 'cloze') locate()
}, { immediate:true })

defineExpose({ locate })
</script>

<template>
  <section class="left">
    <article ref="text" tabindex="0" v-show="!tab" aria-label="阅读原文">
      <p v-for="(parts,i) in paragraphs" :key="i" :data-label="passage.labels?.[i]" lang="en">
        <small>{{ passage.labels?.[i] || String(i+1).padStart(2,'0') }}</small>
        <component v-for="(part,j) in parts" :key="j" :is="j===1 ? 'mark' : 'span'"><template
          v-for="(piece,k) in part" :key="k"><button v-if="piece.num" class="blank"
            :class="{ current:question.num===piece.num }"
            :aria-label="'第 ' + piece.num + ' 空'" @click="$emit('select',piece.num)">{{ piece.num }} {{ bank[choices[piece.num]] || '____' }}</button><template
          v-else-if="study.deadline">{{ piece.text }}</template><LookupText v-else
          :text="piece.text" :library="library" :passage="passage.id" :states="study.states"
          :highlight="highlight" @lookup="entry => definition.show(entry)" /></template></component>
      </p>
    </article>
    <article v-if="tab && !study.deadline" :key="tab" tabindex="0" aria-label="辅助材料">
      <div v-if="tab === '参考译文'">{{ passage.passage_zh }}</div>
      <template v-else-if="tab === '重点词汇'">
        <div v-for="v in passage.vocabulary" :key="v.word"><b>{{ v.word }}</b>　{{ v.meaning }}<br>{{ v.note }}</div>
      </template>
      <div v-else>{{ passage.long_sentence.sentence }}<br><br>{{ passage.long_sentence.analysis }}</div>
    </article>
    <div v-if="!study.deadline" class="tabs">
      <button v-for="t in tabs" :key="t" :aria-pressed="tab===t" @click="tab=tab===t?'':t">
        {{ tab===t ? '返回原文' : t }}
      </button>
    </div>
    <Definition v-if="!study.deadline" ref="definition" :study="study" :busy="busy" @act="(a,v) => $emit('act',a,v)" />
  </section>
</template>

<style scoped>
.left { border-right:1px solid var(--line); min-height:0; min-width:0; display:flex; flex-direction:column; gap:.75em; padding:1em }
article { flex:1; overflow:auto; scrollbar-width:thin; padding-right:.4em; overflow-anchor:none }
article p { font:var(--body)/1.48 Georgia,"Times New Roman",serif; color:#101d38;
  position:relative; padding-left:1.9em; margin-bottom:1em }
article div { white-space:pre-line; margin-bottom:1em; line-height:1.7; font-size:var(--body) }
small { position:absolute; left:0; top:.27em; font:.75em "Segoe UI",sans-serif; color:var(--muted) }
[data-label] small { color:var(--blue); font-weight:bold; background:#e8eeff; border-radius:.35em; text-align:center; width:1.65em }
.blank { font:.75em "Segoe UI",sans-serif; color:var(--blue); padding:.16em .55em;
  border:1px solid #b6c5f1; border-radius:.55em; background:#f3f6ff; white-space:nowrap }
.blank.current,.blank:hover { background:var(--blue); color:white }
mark { background:#fff0ac; color:inherit; border-radius:.15em }
.tabs { display:flex; gap:.6em; border-top:1px solid var(--line); padding-top:.5em; font-size:.94em }
.tabs [aria-pressed=true] { color:var(--blue); text-decoration:underline }
@media(max-width:760px) {
  .left { height:48dvh; border:0; border-bottom:1px solid var(--line); padding:.75em }
}
</style>
