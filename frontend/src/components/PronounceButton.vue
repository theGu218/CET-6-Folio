<script setup>
import { onUnmounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import { speakEnglish, stopSpeaking } from '../utils/speech.js'

const props = defineProps({
  word: { type: String, required: true },
  autoPlay: { type: Boolean, default: false },
  compact: { type: Boolean, default: false },
  inverted: { type: Boolean, default: false },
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
  <span class="pronounce-wrap" :class="{ inverted }">
    <button
      type="button"
      class="speak-btn"
      :class="{ active: speaking, compact }"
      title="正常朗读 (R)"
      aria-label="正常朗读"
      @click="play(false)"
    >
      <Icon name="volume" :size="compact ? 15 : 17" />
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
  gap: 8px;
  vertical-align: middle;
}

.speak-btn {
  width: 38px;
  height: 38px;
  border-radius: 50%;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--ink-secondary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.speak-btn.compact {
  width: 28px;
  height: 28px;
}

.speak-btn:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

.speak-btn.active {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--surface);
}

.slow-btn {
  height: 28px;
  padding: 0 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  color: var(--muted);
  background: transparent;
  border: 1px solid var(--border);
  transition: background-color 0.15s ease, color 0.15s ease;
}

.slow-btn:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

/* 深墨底浮层（如 WordPopover）反白适配 */
.pronounce-wrap.inverted .speak-btn {
  background: transparent;
  border-color: rgba(245, 243, 238, 0.28);
  color: var(--bg);
}

.pronounce-wrap.inverted .speak-btn:hover {
  background: rgba(245, 243, 238, 0.14);
}

.pronounce-wrap.inverted .speak-btn.active {
  background: var(--marker);
  border-color: var(--marker);
  color: var(--ink);
}

.speak-err {
  font-size: 12px;
  color: var(--amber);
}
</style>
