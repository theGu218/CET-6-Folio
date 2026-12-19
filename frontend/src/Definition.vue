<script setup>
import { ref } from 'vue'
import Icon from './Icon.vue'
import Pronounce from './Pronounce.vue'
defineProps({ study: Object, busy: Boolean })
defineEmits(['act'])
const dialog = ref(null)
const item = ref(null)
const token = ref('')
function show(part) {
  token.value = part.text
  item.value = part.word
  dialog.value.showModal()
}
defineExpose({ show })
</script>

<template>
  <dialog ref="dialog" aria-label="查词" @close="item=null" @click.self="dialog.close()">
    <section>
      <button class="close" aria-label="关闭查词" @click="dialog.close()">×</button>
      <template v-if="item">
        <h2>{{ item.word }} <Pronounce :word="item.word" /></h2>
        <p v-if="token.toLowerCase() !== item.word.toLowerCase()">原文词形　{{ token }}</p>
        <p>{{ item.phonetic ? '/' + item.phonetic + '/' : '' }}　{{ item.pos }}</p>
        <div>{{ item.meaning }}</div>
        <p>真题出现 {{ item.exam_freq }} 次　·　{{ study.states[item.word]?.status || '未学' }}</p>
        <button class="outline" :disabled="busy" @click="$emit('act','bookmark',item.word)">
          <Icon name="star" />{{ study.bookmarks.includes(item.word) ? '移出生词本' : '加入生词本' }}
        </button>
      </template>
      <template v-else>
        <h2>{{ token }}</h2>
        <p>内置六级词库未匹配到这个词。</p>
      </template>
    </section>
  </dialog>
</template>

<style scoped>
dialog { width:min(25em,90vw); padding:0 }
section { padding:1.2em }
.close { font-size:1.4em; float:right; padding:0 .35em }
p { margin:.7em 0; font-size:.9em }
h2 { overflow-wrap:anywhere }
</style>
