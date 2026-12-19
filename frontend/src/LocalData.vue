<script setup>
import { computed, ref } from 'vue'
import { practice } from './api.js'

const props = defineProps({ study: Object, snapshot: Object, checking: Boolean })
const emit = defineEmits(['refresh'])
const working = ref(false)
const message = ref('')
const file = ref(null)
const busy = computed(() => props.checking || working.value)
const locked = computed(() => busy.value || !!props.study.deadline)
const sections = computed(() => props.study.papers.flatMap(p => p.sections))
const done = computed(() => sections.value.reduce((n, s) => n + s.done, 0))
const correct = computed(() => sections.value.reduce((n, s) => n + s.correct, 0))
const reasons = computed(() => [...props.study.reasons, '未标注'].map(reason => ({
  reason, count: props.study.mistakes.filter(m => (m.reason || '未标注') === reason).length,
})).filter(r => r.count))

async function manage(action, source) {
  if (busy.value || (action === 'restoreBackup' && !source)) return
  if (action !== 'backup') {
    const change = source ? '用「' + source.name + '」替换当前进度' : '清空学习记录，保留复习计划'
    if (!window.confirm('确定要' + change + '吗？操作前会在当前存档旁自动备份。')) return
  }
  working.value = true
  message.value = ''
  try {
    const revision = props.study.revision
    const result = await practice(revision, action, source ? await source.text() : action === 'reset' ? 'RESET' : '')
    if (action === 'backup') {
      const link = document.createElement('a')
      link.href = URL.createObjectURL(new Blob([JSON.stringify(result)], { type: 'application/json' }))
      link.download = 'CET6Coach-' + props.snapshot.dashboard.today.date + '.json'
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 30000)
      message.value = '已请求下载，请在下载目录查看备份。'
    } else {
      message.value = source ? '已恢复备份' : '已重置学习记录'
      emit('refresh')
    }
  } catch (error) {
    message.value = error.message
  } finally {
    working.value = false
  }
}
function restore(event) {
  const source = event.target.files[0]
  event.target.value = ''
  manage('restoreBackup', source)
}
</script>

<template>
  <section class="panel settings">
    <h2>阅读复盘</h2>
    <p v-if="done">已答 {{ done }} 题，答对 {{ correct }} 题，正确率 <b>{{ Math.round(100 * correct / done) }}%</b>。每篇优先采用最近考试成绩，错题重练不改分。</p>
    <p v-else>完成第一道阅读题后，这里会显示正确率和错因分布。</p>
    <div class="groups">
      <span v-for="r in reasons" :key="r.reason">{{ r.reason }} <b>{{ r.count }}</b> 题</span>
    </div>
  </section>
  <section class="panel settings">
    <h2>本地存档</h2>
    <p>可选择旧版 progress.json 或新版备份恢复。恢复会替换当前进度，原文件仍保留在本机。</p>
    <div class="groups">
      <button class="outline" :disabled="busy" @click="manage('backup')">导出备份</button>
      <button class="outline" :disabled="locked" @click="file.click()">恢复备份</button>
      <input hidden type="file" accept=".json" ref="file" @change="restore">
      <button class="reset" :disabled="locked" @click="manage('reset')">重置学习记录</button>
    </div>
    <p v-if="study.deadline">考试进行中，交卷后可恢复或重置。</p>
    <p role="status">{{ message }}</p>
    <small>CET-6 Coach 3.0.0 · {{ snapshot.dashboard.vocab.total }} 词 · {{ study.papers.length }} 套真题 · 存档格式 v{{ snapshot.health.schema }}</small>
  </section>
</template>

<style scoped>
.groups { display:flex; flex-wrap:wrap; gap:.7em 1em }
.reset { color:#ac362e }
small { color:var(--muted) }
</style>
