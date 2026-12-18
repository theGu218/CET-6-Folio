<script setup>
import { onMounted, ref } from 'vue'
import { readOverview } from './api.js'

const snapshot = ref(null)
const error = ref('')
const checking = ref(false)

async function check() {
  checking.value = true
  error.value = ''
  try {
    snapshot.value = await readOverview()
  } catch (reason) {
    snapshot.value = null
    error.value = reason.message
  } finally {
    checking.value = false
  }
}

onMounted(check)
</script>

<template>
  <h1>CET-6 Coach <small>本地连接检查</small></h1>
  <p>当前使用临时存档，不会读取或修改个人学习记录。</p>
  <section aria-live="polite">
    <p v-if="checking">正在检查本地服务…</p>
    <p v-else-if="error" role="alert">{{ error }}</p>
    <template v-else-if="snapshot">
      <p class="ok">本地服务已连接</p>
      <dl>
        <dt>词库</dt><dd>{{ snapshot.dashboard.vocab.total.toLocaleString('zh-CN') }} 词</dd>
        <dt>真题阅读</dt><dd>{{ snapshot.dashboard.reading.total }} 套</dd>
        <dt>存档格式</dt><dd>v{{ snapshot.health.schema }}</dd>
      </dl>
    </template>
  </section>
  <button type="button" :disabled="checking" @click="check">{{ error ? '重试' : '重新检查' }}</button>
</template>

<style>
body { margin: 0; font: 16px/1.6 system-ui, "Microsoft YaHei", sans-serif; color: #182343; }
main { max-width: 32rem; margin: 12vh auto; padding: 0 1.5rem; }
h1 { line-height: 1.3; font-size: 1.65rem; }
small { font-size: 1rem; font-weight: 500; white-space: nowrap; }
p, dt, small { color: #526078; }
section { margin: 2rem 0; }
.ok { color: #07684d; font-weight: 600; }
[role="alert"] { color: #a02c31; }
dl { display: grid; grid-template-columns: auto 1fr; }
dt, dd { padding: .7rem 0; border-top: 1px solid #e1e5ee; }
dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; font-weight: 600; }
button { font: inherit; color: white; background: #3848ac; border: 0; border-radius: .45rem;
  padding: .5rem 1.1rem; cursor: pointer; }
button:hover { background: #293785; }
button:disabled { opacity: .6; cursor: progress; }
</style>
