<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import Icon from './Icon.vue'
import PronounceButton from './PronounceButton.vue'
import { api } from '../api.js'

const props = defineProps({
  open: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  result: { type: Object, default: null },
  anchor: { type: Object, default: () => ({ x: 0, y: 0 }) },
})

const emit = defineEmits(['close', 'starred', 'toast'])

const toggling = ref(false)
const popRef = ref(null)

const positionStyle = computed(() => {
  const width = 264
  const maxX = Math.max(12, window.innerWidth - width - 16)
  const left = Math.max(12, Math.min(props.anchor.x - 24, maxX))
  const placeAbove = props.anchor.y > window.innerHeight - 250
  return {
    left: `${left}px`,
    top: placeAbove ? `${Math.max(12, props.anchor.y - 10)}px` : `${props.anchor.y + 8}px`,
    transform: placeAbove ? 'translateY(-100%)' : 'none',
  }
})

async function toggleStar() {
  const wordObj = props.result?.word
  if (!wordObj || toggling.value) return
  toggling.value = true
  try {
    const res = await api.toggleStar(wordObj.word)
    wordObj.starred = res.starred
    emit('starred', res)
    emit('toast', res.starred ? `已将「${res.word}」加入生词本` : `已从生词本移出「${res.word}」`)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    toggling.value = false
  }
}

function onDocClick(e) {
  if (!props.open) return
  if (popRef.value && !popRef.value.contains(e.target) && !e.target.closest?.('[data-word]')) {
    emit('close')
  }
}

function onKey(e) {
  if (props.open && e.key === 'Escape') emit('close')
}

onMounted(() => {
  document.addEventListener('mousedown', onDocClick)
  window.addEventListener('keydown', onKey)
})

onUnmounted(() => {
  document.removeEventListener('mousedown', onDocClick)
  window.removeEventListener('keydown', onKey)
})
</script>

<template>
  <div v-if="open" ref="popRef" class="word-popover" :style="positionStyle" role="dialog" aria-label="快速查词">
    <div class="pop-head">
      <template v-if="loading">
        <span class="pop-loading">查词中…</span>
      </template>
      <template v-else-if="result?.found && result.word">
        <div class="pop-title">
          <strong lang="en">{{ result.word.word }}</strong>
          <PronounceButton :word="result.word.word" compact inverted />
        </div>
      </template>
      <template v-else>
        <strong lang="en" class="pop-unknown">{{ result?.query }}</strong>
      </template>
      <button class="pop-close" aria-label="关闭" @click="emit('close')">
        <Icon name="x" :size="15" />
      </button>
    </div>

    <div v-if="!loading && result?.found && result.word" class="pop-body">
      <div class="pop-meta">
        <span v-if="result.word.phonetic" class="pop-phonetic" lang="en">/{{ result.word.phonetic }}/</span>
        <span v-if="result.word.pos" class="pop-pos" lang="en">{{ result.word.pos }}</span>
      </div>
      <div
        v-if="result.query && result.query.toLowerCase() !== result.word.word.toLowerCase()"
        class="pop-form"
      >
        原文词形：{{ result.query }}
      </div>
      <p class="pop-meaning">{{ result.word.meaning }}</p>
      <div class="pop-foot">
        <span class="pop-status">
          {{ result.word.state?.status || '未学' }}
          <template v-if="result.word.exam_freq > 0"> · 真题 {{ result.word.exam_freq }} 次</template>
        </span>
        <button class="pop-star-btn" :disabled="toggling" @click="toggleStar">
          <Icon name="star" :size="13" :class="{ filled: result.word.starred }" />
          {{ result.word.starred ? '已在生词本' : '加入生词本' }}
        </button>
      </div>
    </div>

    <div v-else-if="!loading" class="pop-empty">
      内置 2163 六级词库未收录该词（可直接在原文中划词复制）。
    </div>
  </div>
</template>

<style scoped>
.word-popover {
  position: fixed;
  z-index: 60;
  width: 264px;
  max-width: calc(100vw - 24px);
  background: var(--ink);
  color: var(--bg);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-float);
  padding: 14px 16px;
}

.pop-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.pop-title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.pop-title strong,
.pop-unknown {
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 400;
  color: var(--surface);
  overflow-wrap: anywhere;
}

.pop-loading {
  font-size: 12.5px;
  color: var(--muted);
}

.pop-close {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: rgba(245, 243, 238, 0.68);
  transition: background-color 0.15s ease, color 0.15s ease;
}

.pop-close:hover {
  background: rgba(245, 243, 238, 0.12);
  color: var(--surface);
}

.pop-body {
  margin-top: 6px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.pop-meta {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
}

.pop-phonetic {
  font-family: var(--font-serif);
  font-size: 13px;
  color: rgba(245, 243, 238, 0.7);
}

.pop-pos {
  font-family: var(--font-serif);
  font-size: 12.5px;
  font-style: italic;
  color: rgba(245, 243, 238, 0.58);
}

.pop-form {
  font-size: 12px;
  color: rgba(245, 243, 238, 0.62);
}

.pop-meaning {
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--bg);
}

.pop-foot {
  margin-top: 4px;
  padding-top: 8px;
  border-top: 1px solid rgba(245, 243, 238, 0.14);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.pop-status {
  font-size: 11.5px;
  color: rgba(245, 243, 238, 0.62);
}

.pop-star-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--marker);
  transition: opacity 0.15s ease;
}

.pop-star-btn:hover {
  opacity: 0.85;
}

.filled {
  fill: var(--marker);
  color: var(--marker);
}

.pop-empty {
  margin-top: 8px;
  font-size: 12.5px;
  line-height: 1.55;
  color: rgba(245, 243, 238, 0.72);
}
</style>
