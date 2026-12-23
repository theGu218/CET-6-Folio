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
            :checked="autoPronounce"
            @change="emit('toggle-auto-pronounce', $event.target.checked)"
          />
          自动朗读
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
          :disabled="loading"
          @click="loadSession(session.mode)"
        >
          <Icon name="rotate" :size="14" />
        </button>
      </div>
    </div>

    <div v-if="activeTab === 'recall'">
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
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.vocab-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.seg-tabs {
  display: inline-flex;
  padding: 4px;
  border-radius: 10px;
  background: #e9eef7;
  gap: 2px;
}

.seg-btn {
  padding: 6px 14px;
  border-radius: 7px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--muted);
  transition: background-color 0.15s ease, color 0.15s ease;
}

.seg-btn:hover {
  color: var(--ink);
}

.seg-btn.active {
  background: var(--surface);
  color: var(--primary);
  box-shadow: var(--shadow-sm);
}

.bar-controls {
  display: flex;
  align-items: center;
  gap: 10px;
}

.auto-sound {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--ink-secondary);
  cursor: pointer;
}

.auto-sound input {
  accent-color: var(--primary);
}

.loading-card,
.err-card {
  padding: 40px;
  text-align: center;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}
</style>
