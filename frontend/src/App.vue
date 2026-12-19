<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { practice, readOverview, readLibrary } from './api.js'
import { suggestedWords } from './words.js'
import { daysLeft } from './study.js'
import Icon from './Icon.vue'
import Dashboard from './Dashboard.vue'
import WordShelf from './WordShelf.vue'
import Reading from './Reading.vue'
import LocalData from './LocalData.vue'

const pages = { home: '今日学习', vocab: '核心背词', reading: '真题阅读', stats: '统计与设置' }
const page = ref('home')
const snapshot = ref(null)
const study = ref(null)
const error = ref('')
const busy = ref(false)
const library = ref(null)
const exam = ref('')
const newTarget = ref(20)
const reviewLimit = ref(60)
const planMessage = ref('')
const countdown = computed(() => daysLeft(snapshot.value.dashboard.today.date, study.value.examDate))
const suggested = computed(() => suggestedWords(study.value.coreLeft, countdown.value))

function navigate() {
  const next = location.hash.slice(2)
  page.value = Object.hasOwn(pages, next) ? next : 'home'
  document.title = 'CET-6 Coach · ' + pages[page.value]
  window.scrollTo(0, 0)
}

async function savePlan() {
  planMessage.value = ''
  await act('plan', [exam.value,newTarget.value,reviewLimit.value].join('|'))
  if (!error.value) planMessage.value = '计划已保存'
}

async function refresh() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const [overview, state, catalogue] = await Promise.all([readOverview(), practice(), library.value || readLibrary()])
    library.value = catalogue
    exam.value = state.examDate
    newTarget.value = overview.dashboard.today.new_words_target
    reviewLimit.value = overview.dashboard.today.review_limit
    snapshot.value = overview
    study.value = state
  } catch (reason) {
    error.value = reason.message
  } finally {
    busy.value = false
  }
}

async function act(action, value) {
  if (busy.value) return
  busy.value = true
  try {
    const result = await practice(study.value.revision, action, value)
    study.value = result
    if (['know','fuzzy','forget','reduce','restore','markReduced','undo','minute','plan','answer','submit'].includes(action)) {
      snapshot.value = await readOverview()
    }
  } catch (reason) {
    error.value = reason.message
  } finally {
    busy.value = false
  }
}

let timer
let seconds = 0
let lastActive = Date.now()
function active() { lastActive = Date.now() }
const interactions = ['keydown','pointerdown','wheel','touchmove']
onMounted(() => {
  interactions.forEach(name => window.addEventListener(name,active,{ passive:true }))
  navigate()
  refresh()
  window.addEventListener('hashchange', navigate)
  timer = setInterval(() => {
    if (!study.value || busy.value || error.value) return
    if (study.value.deadline && Date.now() >= study.value.deadline * 1000) {
      act('submit')
      return
    }
    if (document.hidden) return
    const now = new Date()
    const today = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0,10)
    if (today !== snapshot.value.dashboard.today.date) {
      seconds = 0
      refresh()
      return
    }
    if (document.hasFocus() && Date.now() - lastActive < 120000 &&
        (page.value === 'reading' || page.value === 'vocab')) {
      if (++seconds === 60) {
        seconds = 0
        act('minute')
      }
    }
  }, 1000)
})
onUnmounted(() => {
  interactions.forEach(name => window.removeEventListener(name,active))
  window.removeEventListener('hashchange', navigate)
  clearInterval(timer)
})
</script>

<template>
  <aside>
    <a class="brand" href="#/home">
      <img src="./book.svg?no-inline" alt="">CET-6 Coach
    </a>
    <nav aria-label="学习导航">
      <a v-for="(name, key) in pages" :key="key" :href="'#/' + key"
         :aria-current="page === key ? 'page' : undefined"><Icon :name="key" />{{ name }}</a>
    </nav>
    <a v-if="study?.deadline" class="temporary" href="#/reading"><b>考试计时中 · 返回答题</b></a>
    <div v-else class="temporary">新版独立存档 · 保存在本机</div>
    <div v-if="study" class="streak"><Icon name="streak" />连续学习 <b>{{ study.streak }}</b> 天</div>
  </aside>
  <main :aria-busy="busy">
    <section v-if="error" role="alert" class="panel message">
      <h1>暂时无法继续学习</h1><p>{{ error }}</p>
      <button class="primary" @click="refresh">重试</button>
    </section>
    <p v-else-if="!study" role="status">正在读取学习记录…</p>
    <template v-else>
      <Dashboard v-if="page === 'home'" :data="snapshot.dashboard" :study="study" :days="countdown" />
      <WordShelf v-else-if="page === 'vocab'" :study="study" :library="library" :busy="busy" @act="act" />
      <Reading v-else-if="page === 'reading'" :study="study" :library="library" :busy="busy" @act="act" />
      <template v-else>
        <h1>统计与设置</h1>
        <section class="panel settings">
          <h2>学习进度</h2>
          <dl>
            <dt>已掌握</dt><dd>{{ snapshot.dashboard.vocab.mastered }} 词</dd>
            <dt>学习中</dt><dd>{{ snapshot.dashboard.vocab.learning }} 词</dd>
            <dt>待强化</dt><dd>{{ snapshot.dashboard.vocab.wrong }} 词</dd>
            <dt>今日阅读</dt><dd>{{ snapshot.dashboard.today.questions }} 题</dd>
            <dt>已完成套卷</dt><dd>{{ snapshot.dashboard.reading.completed }} / {{ snapshot.dashboard.reading.total }} 套</dd>
            <dt>今日学习时长</dt><dd>{{ snapshot.dashboard.weekly.at(-1).minutes }} 分钟</dd>
          </dl>
        </section>
        <form class="panel settings" @submit.prevent="savePlan" @input="planMessage=''">
          <h2>复习计划</h2>
          <div class="targets">
            <label>六级考试日期 <input type="date" v-model="exam"></label>
            <label>每日新词 <input type="number" min="1" max="200" required v-model.number="newTarget"></label>
            <label>复习上限 <input type="number" min="1" max="500" required v-model.number="reviewLimit"></label>
          </div>
          <p>调整词量会按今天已学的进度重新安排队列。</p>
          <p v-if="suggested !== null">未学高频核心词 {{ study.coreLeft }} 个，按已保存的考期每天至少学 {{ suggested }} 个高频核心词。</p>
          <button class="primary" :disabled="busy">保存计划</button> <span role="status">{{ planMessage }}</span>
        </form>
        <LocalData :snapshot="snapshot" :study="study" :checking="busy" @refresh="refresh" />
      </template>
    </template>
  </main>
</template>
