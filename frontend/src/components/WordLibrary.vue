<script setup>
import { ref, watch } from 'vue'
import Icon from './Icon.vue'
import PronounceButton from './PronounceButton.vue'
import { api } from '../api.js'
import { splitHighlight } from '../utils/text.js'

const props = defineProps({
  tab: { type: String, required: true }, // all | star | wrong | reduced
})

const emit = defineEmits(['open-reading', 'start-mode', 'toast'])

const query = ref('')
const tier = ref('')
const status = ref('')
const sort = ref('abc')
const page = ref(1)
const pageSize = 40

const loading = ref(false)
const total = ref(0)
const items = ref([])
const selected = ref(null)
const busy = ref(false)

let debounceTimer = null

async function fetchWords(append = false) {
  loading.value = true
  try {
    const res = await api.listWords({
      tab: props.tab,
      q: query.value.trim(),
      tier: tier.value,
      status: props.tab === 'reduced' ? '' : status.value,
      sort: sort.value,
      page: page.value,
      page_size: pageSize,
    })
    total.value = res.total
    items.value = append ? [...items.value, ...res.items] : res.items
    if (!append) {
      selected.value = items.value[0] || null
    } else if (!selected.value && items.value.length) {
      selected.value = items.value[0]
    }
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    loading.value = false
  }
}

function triggerSearch() {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    page.value = 1
    fetchWords(false)
  }, 180)
}

watch(() => props.tab, () => {
  query.value = ''
  tier.value = ''
  status.value = ''
  sort.value = props.tab === 'wrong' ? 'wrong' : 'abc'
  page.value = 1
  fetchWords(false)
}, { immediate: true })

watch([tier, status, sort], () => {
  page.value = 1
  fetchWords(false)
})

function loadMore() {
  page.value += 1
  fetchWords(true)
}

async function toggleStar(wordObj) {
  if (busy.value) return
  busy.value = true
  try {
    const res = await api.toggleStar(wordObj.word)
    wordObj.starred = res.starred
    if (props.tab === 'star' && !res.starred) {
      items.value = items.value.filter((x) => x.word !== res.word)
      total.value = Math.max(0, total.value - 1)
      selected.value = items.value[0] || null
    }
    emit('toast', res.starred ? `已收藏「${res.word}」` : `已移出生词本`)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

async function toggleReduce(wordObj) {
  if (busy.value) return
  busy.value = true
  try {
    const nextReduced = !wordObj.state.reduced
    const res = await api.setWordReduced(wordObj.word, nextReduced)
    wordObj.state.reduced = res.reduced
    wordObj.state.status = res.status
    if ((props.tab === 'reduced' && !res.reduced) || (props.tab === 'wrong' && res.reduced)) {
      items.value = items.value.filter((x) => x.word !== res.word)
      total.value = Math.max(0, total.value - 1)
      selected.value = items.value[0] || null
    }
    emit('toast', res.reduced ? `已斩词「${res.word}」` : `已恢复「${res.word}」到学习队列`)
  } catch (err) {
    emit('toast', err.message, 'error')
  } finally {
    busy.value = false
  }
}

const emptyHints = {
  all: '没有匹配到符合条件的单词，可以试试清空筛选。',
  star: '生词本还是空的。在背词卡片或阅读文章中点一下星标即可收藏。',
  wrong: '太棒了，目前没有待强化错词！背词时评为“忘记”的词会自动收录到这里。',
  reduced: '还没有已斩词。背词遇到很熟悉的简单词时按 X 斩词后会在这里保留，随时可恢复。',
}
</script>

<template>
  <section class="library-shell card">
    <!-- 筛选工具栏 -->
    <div class="lib-toolbar">
      <div class="search-box">
        <Icon name="search" :size="16" class="search-icon" />
        <input
          v-model="query"
          type="search"
          class="input search-input"
          placeholder="搜索单词、词形（如 implementing）或中文释义…"
          @input="triggerSearch"
        />
      </div>

      <select v-model="tier" class="select select-sm" aria-label="分层筛选">
        <option value="">全部分层</option>
        <option value="高频核心">高频核心</option>
        <option value="基础回顾">基础回顾</option>
        <option value="六级拓展">六级拓展</option>
      </select>

      <select v-if="tab !== 'reduced'" v-model="status" class="select select-sm" aria-label="状态筛选">
        <option value="">全部状态</option>
        <option value="未学">未学</option>
        <option value="学习中">学习中</option>
        <option value="待复习">待复习</option>
        <option value="已掌握">已掌握</option>
        <option value="已斩">已斩</option>
      </select>

      <select v-model="sort" class="select select-sm" aria-label="排序方式">
        <option value="abc">字母顺序</option>
        <option value="freq">真题考频优先</option>
        <option value="wrong">遗忘次数优先</option>
      </select>

      <button
        v-if="(tab === 'star' || tab === 'wrong') && total > 0"
        class="btn btn-primary btn-sm"
        @click="emit('start-mode', tab)"
      >
        {{ tab === 'star' ? '开始复习生词本' : '开始专攻错词' }}
        <Icon name="arrowRight" :size="14" />
      </button>
    </div>

    <!-- 左右分栏列表与详情 -->
    <div v-if="items.length" class="lib-body">
      <div class="lib-list">
        <div class="list-count">共 {{ total }} 个单词</div>
        <button
          v-for="item in items"
          :key="item.word"
          class="word-row"
          :class="{ active: selected?.word === item.word }"
          @click="selected = item"
        >
          <div class="row-top">
            <strong lang="en">{{ item.word }}</strong>
            <div class="row-tags">
              <span v-if="item.exam_freq > 0" class="freq-mini">{{ item.exam_freq }}次</span>
              <Icon v-if="item.starred" name="star" :size="13" class="mini-star" />
            </div>
          </div>
          <div class="row-meaning">{{ item.short_meaning || item.meaning }}</div>
        </button>

        <button v-if="items.length < total" class="btn btn-ghost btn-sm load-more" :disabled="loading" @click="loadMore">
          {{ loading ? '加载中…' : `加载更多（已显示 ${items.length} / ${total}）` }}
        </button>
      </div>

      <article v-if="selected" class="lib-detail">
        <div class="detail-top">
          <div class="detail-head">
            <h2 lang="en">{{ selected.word }}</h2>
            <PronounceButton :word="selected.word" />
          </div>
          <div class="detail-badges">
            <span v-if="selected.phonetic" class="phonetic">/{{ selected.phonetic }}/</span>
            <span v-if="selected.pos" class="pos">{{ selected.pos }}</span>
            <span class="badge">{{ selected.tier }}</span>
            <span class="badge badge-primary">{{ selected.state.status }}</span>
            <span v-if="selected.exam_freq > 0" class="badge badge-green">
              真题出现 {{ selected.exam_freq }} 次
            </span>
          </div>
        </div>

        <div class="detail-meaning">{{ selected.meaning }}</div>

        <div class="detail-actions">
          <button
            class="btn btn-sm"
            :class="selected.starred ? 'btn-soft' : ''"
            :disabled="busy"
            @click="toggleStar(selected)"
          >
            <Icon name="star" :size="14" :class="{ 'mini-star': selected.starred }" />
            {{ selected.starred ? '移出生词本' : '加入生词本' }}
          </button>
          <button class="btn btn-sm" :disabled="busy" @click="toggleReduce(selected)">
            <Icon :name="selected.state.reduced ? 'rotate' : 'skip'" :size="14" />
            {{ selected.state.reduced ? '恢复到学习队列' : '太简单，斩词' }}
          </button>
        </div>

        <div class="detail-stats">
          <span>累计学习 {{ selected.state.seen }} 次</span>
          <span>遗忘 {{ selected.state.wrong_count }} 次</span>
          <span v-if="selected.state.next_review && !selected.state.reduced">
            下次复习：{{ selected.state.next_review }}
          </span>
        </div>

        <div v-if="selected.exam_examples?.length" class="detail-section">
          <h3>真题原句语境</h3>
          <div v-for="(ex, idx) in selected.exam_examples" :key="idx" class="ex-card">
            <p lang="en">
              <template v-for="(p, pIdx) in [splitHighlight(ex.sentence, ex.matched_word || selected.word)]" :key="pIdx">
                {{ p[0] }}<mark v-if="p[1]">{{ p[1] }}</mark>{{ p[2] }}
              </template>
            </p>
            <div class="ex-foot">
              <span>{{ ex.exam_label }} · {{ ex.section }}</span>
              <button
                class="jump-btn"
                @click="emit('open-reading', { passageId: ex.passage_id, sentence: ex.sentence })"
              >
                去真题精读 <Icon name="external" :size="12" />
              </button>
            </div>
          </div>
        </div>

        <div v-else-if="selected.example" class="detail-section">
          <h3>词库例句</h3>
          <div class="ex-card">
            <p lang="en">{{ selected.example }}</p>
            <p v-if="selected.example_zh" class="ex-zh">{{ selected.example_zh }}</p>
          </div>
        </div>

        <div v-if="selected.exam_notes?.length" class="detail-section">
          <h3>真题考点搭配</h3>
          <ul class="notes-list">
            <li v-for="(n, idx) in selected.exam_notes" :key="idx">{{ n }}</li>
          </ul>
        </div>
      </article>
    </div>

    <div v-else class="lib-empty">
      <p>{{ loading ? '正在加载词库…' : emptyHints[tab] }}</p>
    </div>
  </section>
</template>

<style scoped>
.library-shell {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 148px);
  min-height: 460px;
  overflow: hidden;
}

.lib-toolbar {
  padding: 14px 18px;
  border-bottom: 1px solid var(--border);
  background: var(--surface-subtle);
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.search-box {
  position: relative;
  flex: 1;
  min-width: 220px;
}

.search-icon {
  position: absolute;
  left: 11px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--muted);
  pointer-events: none;
}

.search-input {
  width: 100%;
  height: 34px;
  padding-left: 34px;
}

.lib-body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 300px 1fr;
}

.lib-list {
  border-right: 1px solid var(--border);
  overflow-y: auto;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.list-count {
  padding: 4px 10px 8px;
  font-size: 12px;
  color: var(--muted);
}

.word-row {
  text-align: left;
  padding: 9px 11px;
  border-radius: var(--radius-sm);
  transition: background-color 0.12s ease;
}

.word-row:hover {
  background: var(--surface-subtle);
}

.word-row.active {
  background: var(--primary-soft);
}

.word-row.active strong {
  color: var(--primary);
}

.row-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.row-top strong {
  font-size: 14.5px;
}

.row-tags {
  display: flex;
  align-items: center;
  gap: 5px;
}

.freq-mini {
  font-size: 11px;
  color: var(--primary);
  background: #e0e7ff;
  padding: 1px 6px;
  border-radius: 999px;
  font-weight: 600;
}

.mini-star {
  color: #d97706;
  fill: #f59e0b;
}

.row-meaning {
  margin-top: 2px;
  font-size: 12.5px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.load-more {
  margin-top: 6px;
  width: 100%;
}

.lib-detail {
  overflow-y: auto;
  padding: 26px 30px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.detail-head {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.detail-head h2 {
  font-size: 28px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.detail-badges {
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.phonetic {
  font-size: 14px;
  color: var(--muted);
}

.pos {
  font-size: 13px;
  font-style: italic;
  font-weight: 600;
  color: var(--ink-secondary);
}

.detail-meaning {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  font-size: 15.5px;
  font-weight: 600;
  line-height: 1.65;
}

.detail-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.detail-stats {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--muted);
}

.detail-section {
  padding-top: 14px;
  border-top: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.detail-section h3 {
  font-size: 14px;
  color: var(--ink-secondary);
}

.ex-card {
  padding: 12px 15px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  background: #ffffff;
}

.ex-card p {
  font-family: var(--font-serif);
  font-size: 15px;
  line-height: 1.6;
}

.ex-card mark {
  background: #dbe4ff;
  color: #1d4ed8;
  padding: 0 4px;
  border-radius: 4px;
  font-weight: 700;
}

.ex-zh {
  margin-top: 6px;
  font-family: var(--font-sans) !important;
  font-size: 13px !important;
  color: var(--muted);
}

.ex-foot {
  margin-top: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--muted);
}

.jump-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--primary);
}

.jump-btn:hover {
  text-decoration: underline;
}

.notes-list {
  margin: 0;
  padding-left: 18px;
  font-size: 13.5px;
  color: var(--ink-secondary);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.lib-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px;
  color: var(--muted);
  font-size: 14px;
}

@media (max-width: 820px) {
  .lib-body {
    grid-template-columns: 1fr;
  }
  .lib-list {
    max-height: 220px;
    border-right: none;
    border-bottom: 1px solid var(--border);
  }
}
</style>
