<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { practice, readOverview } from './api.js'
import { daysLeft } from './study.js'
import Icon from './Icon.vue'
import Dashboard from './Dashboard.vue'
import Vocabulary from './Vocabulary.vue'
import Reading from './Reading.vue'
import ConnectionCheck from './ConnectionCheck.vue'

const pages = { home: '今日学习', vocab: '核心背词', reading: '真题阅读', stats: '统计与设置' }
const page = ref('home')
const snapshot = ref(null)
const study = ref(null)
const error = ref('')
const busy = ref(false)
const exam = ref(sessionStorage.getItem('examDate') || '')
const countdown = computed(() => daysLeft(snapshot.value.dashboard.today.date, exam.value))

function navigate() {
  const next = location.hash.slice(2)
  page.value = Object.hasOwn(pages, next) ? next : 'home'
  document.title = 'CET-6 Coach · ' + pages[page.value]
  window.scrollTo(0, 0)
}

function setDate(event) {
  if (!event.target.validity.valid) return
  exam.value = event.target.value
  sessionStorage.setItem('examDate', exam.value)
}

async function refresh() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const [overview, state] = await Promise.all([readOverview(), practice()])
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
    if (!['open', 'star', 'next'].includes(action)) snapshot.value = await readOverview()
  } catch (reason) {
    error.value = reason.message
  } finally {
    busy.value = false
  }
}

let timer
let seconds = 0
onMounted(() => {
  navigate()
  refresh()
  window.addEventListener('hashchange', navigate)
  timer = setInterval(() => {
    if (!study.value || busy.value || error.value || document.hidden) return
    const now = new Date()
    const today = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0,10)
    if (today !== snapshot.value.dashboard.today.date) {
      seconds = 0
      refresh()
      return
    }
    if (document.hasFocus() && (page.value === 'reading' || (page.value === 'vocab' && study.value.word))) {
      if (++seconds === 60) {
        seconds = 0
        act('minute')
      }
    }
  }, 1000)
})
onUnmounted(() => {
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
    <div class="temporary">临时练习 · 关闭服务后清空</div>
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
      <Vocabulary v-else-if="page === 'vocab'" :study="study" :busy="busy" @act="act" />
      <Reading v-else-if="page === 'reading'" :study="study" :busy="busy" @act="act" />
      <template v-else>
        <h1>统计与设置</h1>
        <section class="panel settings">
          <h2>学习进度</h2>
          <dl>
            <dt>已掌握</dt><dd>{{ snapshot.dashboard.vocab.mastered }} 词</dd>
            <dt>待强化</dt><dd>{{ snapshot.dashboard.vocab.wrong }} 词</dd>
            <dt>今日阅读</dt><dd>{{ snapshot.dashboard.today.questions }} 题</dd>
            <dt>今日学习时长</dt><dd>{{ snapshot.dashboard.weekly.at(-1).minutes }} 分钟</dd>
          </dl>
          <label>六级考试日期
            <input type="date" :value="exam" :min="snapshot.dashboard.today.date" @change="setDate">
          </label>
          <p>日期仅保留在当前标签页，首页将显示倒计时。</p>
        </section>
        <ConnectionCheck :snapshot="snapshot" :checking="busy" @refresh="refresh" />
      </template>
    </template>
  </main>
</template>
