<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
import Icon from './Icon.vue'

const props = defineProps({ word: String })
const synth = window.speechSynthesis
const error = ref('')
let current
function stop() {
  if (current) synth?.cancel()
  current = null
  error.value = ''
}

function speak(slow = false) {
  stop()
  const voices = synth?.getVoices().filter(v => v.localService && /^en[-_]/i.test(v.lang)) || []
  const voice = voices.find(v => v.lang === 'en-US') || voices[0]
  if (!voice) {
    error.value = '本机没有可用的英语语音，请参考音标。'
    return
  }
  const audio = new SpeechSynthesisUtterance(props.word)
  current = audio
  audio.voice = voice
  audio.lang = voice.lang
  audio.rate = slow ? 0.72 : 1
  audio.onerror = e => {
    if (current === audio && !['canceled','interrupted'].includes(e.error)) error.value = '朗读失败，请重试。'
  }
  synth.speak(audio)
}
onMounted(() => synth?.getVoices())
onUnmounted(stop)
watch(() => props.word, stop)
defineExpose({ speak })
</script>

<template>
  <span class="pronounce">
    <button aria-label="朗读单词" title="正常语速" @click="speak()"><Icon name="sound" /></button>
    <button aria-label="慢速朗读" class="slow" @click="speak(true)">慢速</button>
    <span v-if="error" role="status">{{ error }}</span>
  </span>
</template>

<style scoped>
.pronounce { color:var(--blue); vertical-align:middle; font:normal 1rem/1.35 "Segoe UI","Microsoft YaHei",sans-serif; letter-spacing:normal }
.slow { font-size:.78em; padding:.24em .45em; background:#eaf0ff; border-radius:.35em }
button:hover { background:#edf1ff }
[role=status] { display:block; color:var(--muted); font-size:.85rem; margin-top:.5em }
</style>
