<script setup>
import { onMounted, ref, watch } from 'vue'
import VocabRecall from '../components/VocabRecall.vue'
import WordLibrary from '../components/WordLibrary.vue'
import Icon from '../components/Icon.vue'
import { api } from '../api.js'
import { VOCAB_MODES } from '../utils/text.js'

const props = defineProps({
  initialMode: { type: String, default: '' },
  autoPronounce: { type: Boolean, default: true },
})

const emit = defineEmits(['open-reading', 'toggle-auto-pronounce', 'toast'])

const subTabs = [
  { id: 'recall', label: '开始背词' },
  { id: 'all', label: '全部词库' },
  { id: 'star', label: '生词本' },
  { id: 'wrong', label: '错词本' },
  { id: 'reduced', label: '已斩词' },
]

const activeTab = ref('recall')
const session = ref(null)
const loading = ref(false)
const loadError = ref('')

async function loadSession(mode = '') {
  loading.value = true
  loadError.value = ''
  try {
    session.value = mode ? await api.startVocabSession(mode) : await api.getVocabSession()
  } catch (err) {
    loadError.value = err.message
  } finally {
    loading.value = false
  }
}

async function switchMode(mode) {
  activeTab.value = 'recall'
  await loadSession(mode)
}

watch(
  () => props.initialMode,
  (mode) => {
    if (mode) switchMode(mode)
  },
)

onMounted(() => {
  loadSession(props.initialMode || '')
})
</script>

<template>
  <div class="vocab-page">
    <div class="vocab-bar">
      <div class="seg-tabs" role="tablist">
        <button
          v-for="t in subTabs"
          :key="t.id"
          role="tab"
          class="seg-btn"
          :class="{ active: activeTab === t.id }"
          @click="activeTab = t.id"
        >
          {{ t.label }}
        </button>
      </div>

      <div v-if="activeTab === 'recall' && session" class="bar-controls">
        <label class="auto-sound">
          <input
            type="checkbox"
            class="toggle-input"
            :checked="autoPronounce"
            @change="emit('toggle-auto-pronounce', $event.target.checked)"
          />
          <span class="toggle-track" aria-hidden="true"></span>
          <span>自动朗读</span>
        </label>
        <select
          class="select select-sm"
          aria-label="选择背词队列"
          :value="session.mode"
          :disabled="loading"
          @change="switchMode($event.target.value); $event.target.blur()"
        >
          <option v-for="(label, key) in VOCAB_MODES" :key="key" :value="key">{{ label }}</option>
        </select>
        <button
          class="btn btn-ghost btn-sm"
          title="重新生成本模式队列"
          aria-label="重新生成本模式队列"
          :disabled="loading"
          @click="loadSession(session.mode)"
        >
          <Icon name="rotate" :size="14" />
        </button>
      </div>
    </div>

    <div v-if="activeTab === 'recall'" class="recall-center">
      <div v-if="loadError" class="card err-card">
        <p>{{ loadError }}</p>
        <button class="btn btn-primary btn-sm" @click="loadSession()">重试</button>
      </div>
      <div v-else-if="!session" class="card loading-card">正在准备今天的背词队列…</div>
      <VocabRecall
        v-else
        :session="session"
        :auto-pronounce="autoPronounce"
        @update-session="(s) => (session = s)"
        @open-reading="(payload) => emit('open-reading', payload)"
        @toast="(msg, type) => emit('toast', msg, type)"
      />
    </div>

    <WordLibrary
      v-else
      :tab="activeTab"
      @start-mode="switchMode"
      @open-reading="(payload) => emit('open-reading', payload)"
      @toast="(msg, type) => emit('toast', msg, type)"
    />
  </div>
</template>

<style scoped>
.vocab-page {
  max-width: 1120px;
  margin: 0 auto;
  min-height: calc(100vh - 76px);
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.vocab-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  border-bottom: 1px solid var(--border);
}

.seg-tabs {
  display: flex;
  align-items: center;
  gap: 26px;
}

.seg-btn {
  padding: 8px 0 12px;
  font-size: 14px;
  font-weight: 500;
  color: var(--muted);
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
  transition: color 0.15s ease, border-color 0.15s ease;
}

.seg-btn:hover {
  color: var(--ink);
}

.seg-btn.active {
  color: var(--ink);
  font-weight: 600;
  border-bottom-color: var(--ink);
}

.bar-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  padding-bottom: 8px;
}

.auto-sound {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--ink-secondary);
  cursor: pointer;
  position: relative;
}

.toggle-input {
  position: absolute;
  opacity: 0;
  width: 0;
  height: 0;
}

.toggle-track {
  width: 30px;
  height: 18px;
  border-radius: 999px;
  background: var(--border-strong);
  position: relative;
  transition: background-color 0.18s ease;
  flex: none;
}

.toggle-track::after {
  content: "";
  position: absolute;
  top: 2px;
  left: 2px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--surface);
  transition: transform 0.18s ease;
}

.toggle-input:checked + .toggle-track {
  background: var(--ink);
}

.toggle-input:checked + .toggle-track::after {
  transform: translateX(12px);
}

.toggle-input:focus-visible + .toggle-track {
  outline: 2px solid var(--ink);
  outline-offset: 2px;
}

.recall-center {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.loading-card,
.err-card {
  max-width: 540px;
  margin: 40px auto;
  padding: 40px;
  text-align: center;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}
</style>
