<script setup>
import { ref, computed, watch } from 'vue'
import { filterWords, modes } from './words.js'
import Icon from './Icon.vue'
import Vocabulary from './Vocabulary.vue'
import Original from './Original.vue'
import Pronounce from './Pronounce.vue'

const props = defineProps({ study: Object, library: Object, busy: Boolean })
const emit = defineEmits(['act'])
const tabs = { learn: '开始背词', all: '全部词库', star: '生词本', wrong: '错词本', reduced: '已斩词' }
const empty = {
  star:'在背词卡片或阅读原文中收藏单词，就能在这里复习。',
  wrong:'评为“忘记”的词会进入错词本，再次认出后移出。',
  reduced:'标为“太简单”的词会在这里保留，可随时恢复。',
}
const tab = ref('learn')
const query = ref('')
const tier = ref('')
const status = ref('')
const order = ref('abc')
const selected = ref('')
const list = ref(null)
const original = ref(null)
const limit = ref(40)
const items = computed(() => {
  const rows = filterWords(props.library, props.study, tab.value, query.value, tier.value, status.value)
  if (order.value === 'freq') rows.sort((a,b) => b.exam_freq - a.exam_freq)
  return rows
})
const visible = computed(() => items.value.slice(0, limit.value))
const current = computed(() => visible.value.find(w => w.word === selected.value) || visible.value[0])
const state = computed(() => props.study.states[current.value.word] || {})
const starred = computed(() => props.study.bookmarks.includes(current.value.word))
const filtered = computed(() => query.value || tier.value || status.value)

function resetFilters() {
  query.value = tier.value = status.value = ''
}
watch(tab, resetFilters)
watch([tab, query, tier, status, order], () => {
  selected.value = ''
  limit.value = 40
  list.value?.scrollTo(0, 0)
})

function start(mode) {
  emit('act','mode',mode)
  tab.value = 'learn'
}
</script>

<template>
  <div class="wordbar">
    <div class="sections">
      <button v-for="(name, id) in tabs" :key="id" :aria-pressed="tab===id"
              @click="tab=id">{{ name }}</button>
    </div>
    <select v-if="tab==='learn'" aria-label="选择练习队列" :value="study.mode" :disabled="busy"
            @change="start($event.target.value); $event.target.blur()">
      <option v-for="(label,id) in modes" :key="id" :value="id">{{ label }}</option>
    </select>
    <button v-else-if="['star','wrong'].includes(tab)" class="primary" :disabled="busy || !items.length"
            @click="start(tab)">{{ modes[tab] }} <Icon name="arrow" /></button>
  </div>

  <Vocabulary v-if="tab==='learn'" :study="study" :busy="busy"
              @act="(a,v) => emit('act',a,v)" @source="s => original.show(s)" />
  <section v-else class="panel shelf">
    <div class="filters">
      <input type="search" aria-label="查找单词" placeholder="搜索单词、词形或中文释义" v-model="query">
      <select v-model="tier" aria-label="词汇分层">
        <option value="">全部分层</option>
        <option v-for="t in ['高频核心','基础回顾','六级拓展']" :key="t">{{ t }}</option>
      </select>
      <select v-if="tab !== 'reduced'" v-model="status" aria-label="学习状态">
        <option value="">全部状态</option>
        <option v-for="s in ['未学','学习中','待复习','已掌握','已斩']" :key="s">{{ s }}</option>
      </select>
      <select v-model="order" aria-label="排序">
        <option value="abc">字母顺序</option>
        <option value="freq">考频优先</option>
      </select>
    </div>
    <div v-if="current" class="columns">
      <div ref="list" class="results">
        <div class="count" aria-live="polite">共 {{ items.length }} 词</div>
        <button v-for="w in visible" :key="w.word" :aria-pressed="current.word===w.word"
                @click="selected=w.word">
          <strong>{{ w.word }}</strong>
          <Icon v-if="study.bookmarks.includes(w.word)" name="star" />
          <small>{{ w.short_meaning || w.meaning }}</small>
        </button>
        <button v-if="limit < items.length" class="more" @click="limit+=40">加载更多</button>
      </div>
      <article :key="current.word">
        <div class="meta">{{ current.tier }}　·　真题出现 {{ current.exam_freq }} 次</div>
        <div class="headword"><h1 lang="en">{{ current.word }}</h1><Pronounce :word="current.word" /></div>
        <p>{{ current.phonetic ? '/' + current.phonetic + '/' : '' }}　{{ current.pos }}</p>
        <div class="meaning">{{ current.meaning }}</div>
        <div class="actions">
          <button class="outline" :disabled="busy" @click="emit('act','bookmark',current.word)">
            <Icon name="star" />{{ starred ? '移出生词本' : '加入生词本' }}
          </button>
          <button :disabled="busy" @click="emit('act',state.reduced ? 'restore' : 'markReduced',current.word)">
            {{ state.reduced ? '恢复学习' : '太简单，斩词' }}
          </button>
        </div>
        <p class="meta">{{ state.status || '未学' }}
          <template v-if="state.next_review && !state.reduced">　·　下次复习 {{ state.next_review }}</template>
          <template v-if="state.wrong_count">　·　忘记 {{ state.wrong_count }} 次</template>
        </p>
        <section v-if="current.exam_examples.length">
          <h2>真题语境</h2>
          <div v-for="example in current.exam_examples" :key="example.sentence" class="example">
            <div lang="en">{{ example.sentence }}</div>
            <button class="source" @click="original.show(example)">
              {{ example.exam_label }} · {{ example.section }} ↗
            </button>
          </div>
        </section>
        <section v-else-if="current.example"><h2>词库例句</h2>{{ current.example }}</section>
        <p v-for="note in current.exam_notes" :key="note">{{ note }}</p>
      </article>
    </div>
    <div v-else class="empty">
      <h2>{{ filtered ? '没有匹配的单词' : tabs[tab] + '暂时为空' }}</h2>
      <button v-if="filtered" class="outline" @click="resetFilters">清空筛选</button>
      <p v-else>{{ empty[tab] }}</p>
    </div>
  </section>
  <Original ref="original" :study="study" :library="library" :busy="busy" @act="(a,v) => emit('act',a,v)" />
</template>

<style scoped>
.wordbar,.sections,.filters,.actions { display:flex; align-items:center; gap:.8em; flex-wrap:wrap }
.wordbar { justify-content:space-between; min-height:2.8em; margin-bottom:.65em }
.wordbar select,.primary { font-size:.87em }
.sections button { padding:.45em .4em; border-bottom:3px solid transparent }
.sections [aria-pressed=true] { color:var(--blue); font-weight:bold; border-color:currentColor }
.shelf { display:flex; flex-direction:column; height:calc(100dvh - 2 * var(--gap) - 3.6em); min-height:23em }
.filters { padding:1.25em 1.4em; font-size:.88em; border-bottom:1px solid var(--line) }
.filters input { flex:1; min-width:12em; background:var(--canvas); padding:.58em .85em }
.filters select { padding:.5em }
.columns { display:grid; grid-template-columns:32% 68%; flex:1; min-height:0 }
.results,article { overflow:auto; scrollbar-width:thin }
.results { padding:.3em; border-right:1px solid var(--line) }
.results button { text-align:left; width:100%; padding:.55em .85em; border-radius:.4em }
.results strong { font-size:1.1em }
.results small { display:block; color:var(--muted); text-overflow:ellipsis; overflow:hidden; white-space:nowrap }
.results .icon { float:right; color:#ab6809; fill:#ffde77; width:1em }
.results button:hover { background:var(--canvas) }
.results [aria-pressed=true] { color:var(--blue); background:#e7edff }
.count,.meta { color:var(--muted); font-size:.84em }
.count { margin:.7em 1em }
article { padding:1.4em 1.8em }
h1 { font-size:2.4em; margin:.16em 0; overflow-wrap:anywhere }
.headword { display:flex; align-items:center; gap:.6em; flex-wrap:wrap }
.meaning { margin:1em 0; font-size:1.12em; line-height:1.65 }
.actions { margin-bottom:1.2em; font-size:.88em }
article section { margin-top:1.25em; padding-top:1em; border-top:1px solid var(--line) }
h2 { font-size:1.18em; margin-bottom:.75em }
.example { margin-bottom:1.15em; line-height:1.55 }
.source { color:var(--blue); padding:.45em 0; text-align:left; font-size:.82em }
.source:hover { text-decoration:underline }
.empty { margin:auto; text-align:center; padding:1em }
@media(max-width:960px) {
  .shelf { height:calc(100dvh - 13em) }
  .sections { gap:.25em; font-size:.9em }
}
@media(max-width:720px) {
  .shelf { height:auto }
  .sections { gap:.18em; font-size:.82em }
  .sections button { padding:.45em .2em }
  .filters { padding:.8em; gap:.4em }
  .filters input { flex-basis:100% }
  .filters select { flex:1; font-size:.91em; padding:.4em 0 }
  .columns { display:block }
  .results { height:12em; border-bottom:1px solid var(--line) }
  article { padding:1em }
}
</style>
