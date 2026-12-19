<script setup>
import { ref, nextTick } from 'vue'
import { readOriginal } from './api.js'
import { paragraphParts } from './study.js'
import Definition from './Definition.vue'
import LookupText from './LookupText.vue'
defineProps({ study: Object, library: Object, busy: Boolean })
defineEmits(['act'])
const dialog = ref(null)
const definition = ref(null)
const source = ref(null)
const parts = ref([])
const error = ref('')
let request = 0
async function show(example) {
  const id = ++request
  source.value = example
  parts.value = []
  error.value = ''
  dialog.value.showModal()
  try {
    const article = await readOriginal(example.passage_id)
    if (id !== request) return
    parts.value = article.paragraphs.map((p,i) => paragraphParts(p, i+1 === example.paragraph ? example.sentence : ''))
    await nextTick()
    dialog.value?.querySelector('mark')?.scrollIntoView({ block:'center' })
  } catch (e) {
    if (id === request) error.value = e.message
  }
}
defineExpose({ show })
</script>

<template>
  <dialog ref="dialog" aria-label="真题原文" @click.self="dialog.close()">
    <header v-if="source">
      <strong>{{ source.exam_label }} · {{ source.section }}</strong>
      <button @click="dialog.close()">返回背词</button>
    </header>
    <article v-if="source">
      <p v-if="error" role="alert">{{ error }}</p>
      <p v-else-if="!parts.length">正在读取原文…</p>
      <small v-else-if="source.section === '选词填空'">已按题库答案还原空缺</small>
      <p v-for="(row,i) in parts" :key="i" lang="en">
        <component :is="j===1 ? 'mark' : 'span'" v-for="(text,j) in row" :key="j"><LookupText
          :text="text" :library="library" :states="study.states" :passage="source.passage_id"
          @lookup="part => definition.show(part)" /></component>
      </p>
    </article>
    <Definition ref="definition" :study="study" :busy="busy" @act="(a,v) => $emit('act',a,v)" />
  </dialog>
</template>

<style scoped>
dialog { width:min(44em,94vw); padding:0 }
header { padding:.75em 1.1em; display:flex; align-items:center; justify-content:space-between; gap:.5em; border-bottom:1px solid var(--line) }
header button { color:var(--blue); white-space:nowrap }
article { padding:1em 1.35em; overflow:auto; max-height:65dvh }
p { color:var(--ink); margin-bottom:1em; font:1.12em/1.6 Georgia,serif }
mark { background:#ffed9c; color:inherit }
</style>
