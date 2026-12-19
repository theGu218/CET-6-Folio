<script setup>
import { computed, ref } from 'vue'
import { matchesPaper, sectionTitle } from './reading.js'
import Icon from './Icon.vue'

const props = defineProps({ study:Object, busy:Boolean, view:String })
defineEmits(['go','act','close'])
const year = ref('')
const progress = ref('')
const category = ref('')
const years = computed(() => [...new Set(props.study.papers.map(p => p.year))].sort((a,b) => b-a))
const visible = computed(() => props.study.papers.filter(p => matchesPaper(p,year.value,progress.value)))
const mistakes = computed(() => props.study.mistakes.filter(m => !category.value || category.value === m.kind))
</script>

<template>
  <header>
    <button @click="$emit('close')"><Icon name="back" /> 返回练习</button>
    <h1>{{ view === 'papers' ? '套卷总览' : '阅读错题本' }}</h1>
  </header>
  <template v-if="view === 'papers'">
    <div class="filters">
      <select aria-label="按年份筛选" v-model="year">
        <option value="">全部年份</option>
        <option v-for="y in years" :key="y" :value="y">{{ y }} 年</option>
      </select>
      <select aria-label="按进度筛选" v-model="progress">
        <option value="">全部进度</option><option value="remaining">未完成</option><option value="complete">已完成</option>
      </select>
      <span>共 {{ visible.length }} 套</span>
    </div>
    <p v-if="!visible.length" class="panel">当前筛选条件下没有套卷。</p>
    <template v-for="y in years" :key="y">
      <section v-if="visible.some(p => p.year===y)" class="panel">
        <h2>{{ y }} 年</h2>
        <div class="paper" v-for="paper in visible.filter(p => p.year===y)" :key="paper.id">
          <div class="label"><strong>{{ paper.label }}</strong>
            <small>{{ paper.done ? '已答 ' + paper.done + ' 题 · 正确率 ' + Math.round(100*paper.correct/paper.done) + '%' : '尚未开始' }}</small>
          </div>
          <button v-for="s in paper.sections" :key="s.id" :disabled="busy"
                  :class="{ complete:s.total===s.done }"
                  @click="$emit('go',s.tested ? 'report':'open',s.id)">
            {{ sectionTitle(s) }} <small>{{ s.tested ? '考试 ' + s.correct + ' 对' : s.done + ' / ' + s.total }}</small>
          </button>
        </div>
      </section>
    </template>
    <p>每篇优先展示最近一次考试结果，未考试的篇目展示学习进度。正确率只统计已答题和已交卷的题。</p>
  </template>
  <template v-else>
    <div class="filters">
      <select aria-label="按题型筛选" v-model="category">
        <option value="">全部题型</option>
        <option v-for="c in ['选词填空','段落匹配','仔细阅读']" :key="c">{{ c }}</option>
      </select>
      <span>待重练 {{ mistakes.length }} 题</span>
    </div>
    <p v-if="!mistakes.length" class="panel">当前没有待重练的错题。</p>
    <section v-else class="panel">
      <div v-for="m in mistakes" :key="m.key" class="error-row">
        <small>{{ m.label }} · {{ m.kind }} · 第 {{ m.num }} 题　错 {{ m.count }} 次</small>
        <div>{{ m.prompt }}</div>
        <select aria-label="标注错因" :value="m.reason" :disabled="busy"
                @change="$emit('act','reason',m.key+'|'+$event.target.value)">
          <option value="" disabled>标注错因</option>
          <option v-for="r in study.reasons" :key="r">{{ r }}</option>
        </select>
        <button :disabled="busy" class="outline" @click="$emit('go','retry',m.key)">带原文重练</button>
      </div>
    </section>
  </template>
</template>

<style scoped>
header,.filters { display:flex;align-items:center;gap:1em;flex-wrap:wrap;margin-bottom:1em }
h1 { font-size:1.5em }
.filters { font-size:.9em }
.filters span,small,p { color:var(--muted) }
.panel { padding:1em 1.4em; margin-bottom:1em }
h2 { font-size:1.15em; color:var(--blue); margin-bottom:.6em }
.paper { display:grid; grid-template-columns:1.55fr repeat(4,1fr); gap:.6em; align-items:center }
.paper,.error-row { border-top:1px solid var(--line);padding:.75em 0 }
.paper button { background:var(--canvas); border:1px solid var(--line); border-radius:.55em; padding:.55em .25em; font-size:.9em }
.paper button:hover { border-color:var(--blue) }
.paper button.complete { background:#eaf6ee; border-color:#b1d8c0; color:#16633f }
small { display:block;margin-top:.22em }
.error-row { display:grid; grid-template-columns:1fr auto auto; gap:.5em 1em; align-items:center }
.error-row small { grid-column:1/-1 }
.error-row select,.error-row button { font-size:.85em }
@media(max-width:780px) {
  .paper,.error-row { grid-template-columns:1fr 1fr }
  .label,.error-row div { grid-column:1/-1 }
  .panel { padding:.8em }
  .filters { gap:.5em }
}
</style>
