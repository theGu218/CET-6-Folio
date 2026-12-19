// 启动实际构建产物和独立的测试服务。禁止对已运行的个人学习窗口做写入测试。
const assert = require('node:assert/strict')
const { spawn } = require('node:child_process')
const { once } = require('node:events')
const { mkdtemp, rm } = require('node:fs/promises')
const { tmpdir } = require('node:os')
const { join } = require('node:path')
const { chromium } = require('playwright-core')

const launcher = `
import socket, sys, uvicorn
from pathlib import Path
from api.app import create_app
from api.preview import mount_preview
from repositories.store import ProgressStore

store = ProgressStore(Path(sys.argv[1]) / 'progress.json')
app = create_app(store)
mount_preview(app, store)
with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0))
    print(sock.getsockname()[1], flush=True)
    uvicorn.Server(uvicorn.Config(app, access_log=False)).run(sockets=[sock])
`

async function exercise(browser, url) {
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()) })
  page.setDefaultTimeout(10000)
  await page.goto(url)
  await page.getByRole('heading', { name: '今日学习' }).waitFor()
  await page.getByRole('link', { name: '开始背词' }).click()
  const card = page.locator('.recall article h1')
  const first = await card.textContent()
  await page.keyboard.press('1')
  await page.getByText(/下次复习/).waitFor()
  await page.locator('main[aria-busy=false]').waitFor()
  await page.keyboard.press('z')
  await page.locator('.ratings').waitFor()
  assert.equal(await card.textContent(), first)

  await page.getByRole('navigation').getByText('真题阅读').click()
  await page.locator('.choice').first().click()
  await page.getByRole('button', { name: /定位原文/ }).click()
  await page.locator('article mark').first().waitFor()
  await page.getByRole('navigation').getByText('今日学习').click()
  await page.getByText(/已完成 1 .* 5 题/).waitFor()
  assert.deepEqual(errors, [])
  console.log('首页、背词、撤销、真题答题及定位验证通过')
}

async function main() {
  const folder = await mkdtemp(join(tmpdir(), 'cet6-ci-'))
  const server = spawn('python', ['-B', '-c', launcher, folder], {
    stdio: ['ignore', 'pipe', 'inherit'], windowsHide: true,
  })
  let browser
  try {
    const [port] = await Promise.race([
      once(server.stdout, 'data'),
      once(server, 'exit').then(() => { throw Error('测试服务启动失败') }),
    ])
    const url = 'http://127.0.0.1:' + Number(port) + '/'
    browser = await chromium.launch({ channel: 'chrome' })
    await exercise(browser, url)
  } finally {
    if (server.exitCode === null) {
      const exited = once(server, 'exit')
      server.kill()
      await exited
    }
    await browser?.close()
    await rm(folder, { recursive: true, force: true })
  }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
