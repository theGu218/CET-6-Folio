<script setup>
import { onUnmounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import { speakEnglish, stopSpeaking } from '../utils/speech.js'

const props = defineProps({
  word: { type: String, required: true },
  autoPlay: { type: Boolean, default: false },
  compact: { type: Boolean, default: false },
})

const speaking = ref(false)
const err = ref('')

function play(slow = false) {
  err.value = ''
  speaking.value = true
  const ok = speakEnglish(props.word, {
    slow,
    onEnd: () => { speaking.value = false },
    onError: (msg) => {
      speaking.value = false
      err.value = msg
    },
  })
  if (!ok) speaking.value = false
}

watch(
  () => props.word,
  (next) => {
    stopSpeaking()
    speaking.value = false
    err.value = ''
    if (next && props.autoPlay) {
      // 延迟极短时间，等视图切换稳定再自动播音
      setTimeout(() => {
        if (props.word === next) play(false)
      }, 120)
    }
  },
  { immediate: true },
)

onUnmounted(stopSpeaking)
defineExpose({ play })
</script>

<template>
  <span class="pronounce-wrap">
    <button
      type="button"
      class="speak-btn"
      :class="{ active: speaking, compact }"
      title="正常朗读 (R)"
      aria-label="正常朗读"
      @click="play(false)"
    >
      <Icon name="volume" :size="compact ? 15 : 17" />
      <span v-if="!compact">朗读</span>
    </button>
    <button
      v-if="!compact"
      type="button"
      class="slow-btn"
      title="慢速朗读 (Shift + R)"
      aria-label="慢速朗读"
      @click="play(true)"
    >
      慢速
    </button>
    <span v-if="err" class="speak-err" role="status">{{ err }}</span>
  </span>
</template>

<style scoped>
.pronounce-wrap {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  vertical-align: middle;
}

.speak-btn,
.slow-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--primary);
  background: var(--primary-soft);
  transition: background-color 0.15s ease, transform 0.1s ease;
}

.speak-btn.compact {
  width: 28px;
  height: 28px;
  padding: 0;
  justify-content: center;
}

.speak-btn:hover,
.slow-btn:hover {
  background: #dbe4ff;
}

.speak-btn.active {
  background: var(--primary);
  color: #ffffff;
}

.slow-btn {
  background: var(--surface-subtle);
  color: var(--muted);
  border: 1px solid var(--border);
}

.slow-btn:hover {
  background: #edf2f7;
  color: var(--ink);
}

.speak-err {
  font-size: 12px;
  color: var(--amber);
}
</style>
