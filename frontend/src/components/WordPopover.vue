<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import Icon from './Icon.vue'
import PronounceButton from './PronounceButton.vue'
import { api } from '../api.js'

const props = defineProps({
  open: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  result: { type: Object, default: null }, // { found, query, word }
  anchor: { type: Object, default: () => ({ x: 0, y: 0 }) },
})

const emit = defineEmits(['close', 'starred', 'toast'])

const toggling = ref(false)
const popRef = ref(null)

const positionStyle = computed(() => {
  const width = 330
  const maxX = Math.max(12, window.innerWidth - width - 16)
  const left = Math.max(12, Math.min(props.anchor.x - 40, maxX))
  const placeAbove = props.anchor.y > window.innerHeight - 280
  return {
    left: `${left}px`,
    top: placeAbove ? `${Math.max(12, props.anchor.y - 12)}px` : `${props.anchor.y + 10}px`,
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
          <PronounceButton :word="result.word.word" compact />
        </div>
      </template>
      <template v-else>
        <strong lang="en">{{ result?.query }}</strong>
      </template>
      <button class="pop-close" aria-label="关闭" @click="emit('close')">
        <Icon name="x" :size="15" />
      </button>
    </div>

    <div v-if="!loading && result?.found && result.word" class="pop-body">
      <div class="pop-meta">
        <span v-if="result.word.phonetic" class="pop-phonetic">/{{ result.word.phonetic }}/</span>
        <span v-if="result.word.pos" class="pop-pos">{{ result.word.pos }}</span>
        <span class="badge badge-primary">{{ result.word.state?.status || '未学' }}</span>
        <span v-if="result.word.exam_freq > 0" class="badge">真题 {{ result.word.exam_freq }} 次</span>
      </div>
      <div
        v-if="result.query && result.query.toLowerCase() !== result.word.word.toLowerCase()"
        class="pop-form"
      >
        原文词形：{{ result.query }}
      </div>
      <p class="pop-meaning">{{ result.word.meaning }}</p>
      <div class="pop-foot">
        <button
          class="btn btn-sm"
          :class="result.word.starred ? 'btn-soft' : 'btn-primary'"
          :disabled="toggling"
          @click="toggleStar"
        >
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
  width: 330px;
  max-width: calc(100vw - 24px);
  background: var(--surface);
  border: 1px solid var(--border-strong);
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
}

.pop-title strong {
  font-size: 18px;
  color: var(--ink);
}

.pop-loading {
  font-size: 13px;
  color: var(--muted);
}

.pop-close {
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--muted);
}

.pop-close:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

.pop-body {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pop-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.pop-phonetic {
  font-size: 12.5px;
  color: var(--muted);
}

.pop-pos {
  font-size: 12.5px;
  font-style: italic;
  color: var(--ink-secondary);
}

.pop-form {
  font-size: 12px;
  color: var(--muted);
}

.pop-meaning {
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--ink);
}

.pop-foot {
  margin-top: 2px;
  display: flex;
  justify-content: flex-end;
}

.filled {
  fill: #f59e0b;
  color: #d97706;
}

.pop-empty {
  margin-top: 8px;
  font-size: 13px;
  color: var(--muted);
}
</style>
