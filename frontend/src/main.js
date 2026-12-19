import { createApp } from 'vue'
import App from './App.vue'
import './style.css'

createApp(App).mount('#app')

// 仅桌面进程需要随窗口退出。开发服务可持续运行。
async function connectWindow() {
  const health = await fetch('/api/health', { cache:'no-store' })
  if (!(await health.json()).desktop) return
  let connection = new EventSource('/api/window')
  window.addEventListener('pagehide', () => connection.close())
  window.addEventListener('pageshow', e => {
    if (e.persisted) connection = new EventSource('/api/window')
  })
}
connectWindow().catch(() => {})
