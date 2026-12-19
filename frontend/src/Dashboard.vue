<script setup>
import { computed } from 'vue'
import Icon from './Icon.vue'
import { reviewPlan } from './study.js'
import { modes, suggestedWords } from './words.js'
import { sectionTitle } from './reading.js'

const props = defineProps({ data: Object, study: Object, days: Number })
const answered = computed(() => Object.keys(props.study.deadline ? props.study.picks : props.study.answers).length)
const reviews = computed(() => reviewPlan(props.data))
const peak = computed(() => Math.max(...props.data.weekly.map(d => d.minutes)))
const started = computed(() => props.study.done || props.study.word?.meaning ||
  props.data.vocab.new_today || props.data.vocab.reviews_today)
</script>

<template>
  <div class="dashboard">
    <header class="welcome">
      <h1>今日学习</h1>
      <a href="#/stats"><Icon name="home" />
        <template v-if="days > 0">距六级考试 <b>{{ days }}</b> 天</template>
        <template v-else-if="days === 0">今天考试，加油！</template>
        <template v-else>设置六级考试日期</template>
      </a>
    </header>
    <section class="panel hero">
      <h2>核心背词 <small v-if="study.mode !== 'daily'">{{ modes[study.mode] }}</small></h2>
      <label>到期复习 <span>{{ reviews ? data.vocab.reviews_today + ' / ' + reviews : '暂无到期词' }}</span>
        <progress :value="data.vocab.reviews_today" :max="reviews || 1"></progress>
      </label>
      <label>今日新词 <span>{{ data.vocab.new_today }} / {{ data.today.new_words_target }}</span>
        <small v-if="days > 0 && study.coreLeft">建议每天 {{ suggestedWords(study.coreLeft,days) }} 个核心词</small>
        <progress :value="data.vocab.new_today" :max="data.today.new_words_target || 1"></progress>
      </label>
      <a class="primary" href="#/vocab">
        {{ !study.word ? '查看本轮结果' : started ? '继续背词' : '开始背词' }}
        <Icon name="arrow" />
      </a>
    </section>
    <section class="panel paper">
      <h2>真题阅读</h2>
      <div><h3>{{ study.label }}</h3>{{ study.passage.kind==='careful' ? '仔细阅读 · ' : '' }}{{ sectionTitle(study.passage) }}</div>
      <label>已完成 {{ answered }} / {{ study.passage.questions.length }} 题
        <progress :value="answered" :max="study.passage.questions.length"></progress>
      </label>
      <a class="outline" href="#/reading">
        {{ study.deadline ? '继续考试' : !answered ? '开始阅读' : answered === study.passage.questions.length ? '查看解析' : '继续阅读' }}
        <Icon name="arrow" />
      </a>
    </section>
    <section class="panel week">
      <h2>近 7 天学习时长</h2>
      <div class="bars">
        <p v-if="!peak">学满 1 分钟后，这里会显示学习时长</p>
        <div v-for="day in data.weekly" :key="day.date" :title="day.date + ' · ' + day.minutes + ' 分钟'">
          <span v-if="day.minutes">{{ day.minutes }} 分</span>
          <i :style="{ height: peak ? 80 * day.minutes / peak + '%' : '0' }"></i>
          <strong>{{ day.label }}</strong>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.dashboard {
  display:grid; min-height:calc(100dvh - 2 * var(--gap)); gap:var(--gap);
  grid-template-columns: 46fr 54fr; grid-template-rows:auto 1.17fr 1fr;
}
.welcome, .hero { grid-column:1/-1 }
.welcome, .welcome a { display:flex; align-items:center; gap:.6em }
.welcome { justify-content:space-between; padding:.2em .85em .4em }
.welcome b { font-size:1.4em }
section { padding:1.1em 1.45em; display:flex; flex-direction:column; gap:.58em; justify-content:space-between }
.hero {
  background:#e6eeff url('./dawn.png') center / 100% 100% no-repeat;
  padding:1.45em 1.8em; align-items:flex-start; gap:1em;
}
.hero h2 { font-size:2em }
.hero h2 small { font-size:.45em; font-weight:500 }
.hero label small { margin-left:1em; color:#344775; white-space:nowrap; font-size:.72em }
.hero label { width:max(15em,39%) }
label span { margin-left:.65em }
.hero .primary { min-width:11em; font-size:1.12em }
h3 { margin:0 0 .15em; font-size:1.28em; color:var(--ink) }
.paper div { font-size:.93em; color:var(--muted) }
.outline { align-self:flex-start; min-width:10em }
.bars { display:flex; position:relative; flex:1; min-height:7em; margin-bottom:2em }
.bars p { position:absolute; width:100%; top:30%; text-align:center; font-size:.9em }
.bars div { display:flex; flex:1; flex-direction:column; justify-content:flex-end; align-items:center;
  position:relative; border-bottom:1px solid #c4cfeb }
.bars span { font-size:.72em; color:var(--muted); margin-bottom:.35em }
.bars strong { font-weight:500; position:absolute; top:calc(100% + .45em) }
.bars i { width:66%; border-radius:.35em .35em 0 0; background:#bfd2fc }
.bars div:last-child i { background:#556ae4 }
.bars div:last-child strong { color:var(--blue); font-weight:bold }
@media(max-width:760px) {
  .dashboard { display:flex;flex-direction:column }
  .welcome { padding:.3em 0 }
  .welcome a { font-size:.85em }
  .hero { background-size:auto 55%;background-position:right bottom;padding:1.2em 1em 8em;
    background-image:linear-gradient(#e6eeff, transparent 30%),url('./dawn.png') }
  .hero label { width:100% }
  .hero h2 { font-size:1.65em }
}
</style>
