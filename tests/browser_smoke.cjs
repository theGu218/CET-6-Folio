// 启动实际构建产物和独立的测试服务，端到端冒烟验证核心学习链路。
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
from repositories.store import ProgressStore

store = ProgressStore(Path(sys.argv[1]) / 'progress.json')
app = create_app(store)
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

  // 1. 墨墨背词 + 键盘快捷键 + 撤销
  await page.getByRole('button', { name: /开始今日背词|继续今日背词/ }).click()
  const headword = page.locator('.headword')
  await headword.waitFor()
  const firstWord = (await headword.textContent()).trim()
  await page.keyboard.press('1')
  await page.getByText(/已评定：认识/).waitFor()
  await page.keyboard.press('z')
  await page.locator('.rating-row').waitFor()
  assert.equal((await headword.textContent()).trim(), firstWord)

  // 2. 真题阅读：仔细阅读选选项 + 提交 + 完整干扰项 + 原文定位 + 重做本篇
  await page.locator('.nav-list').getByText('真题阅读').click()
  await page.locator('.opt-btn').first().click()
  await page.getByRole('button', { name: '提交本题' }).click()
  await page.locator('.analysis-box').waitFor()
  await page.locator('.distractor-list').waitFor()
  await page.getByRole('button', { name: /定位原文/ }).click()
  await page.locator('mark.evidence-mark').first().waitFor()

  // 3. 悬浮查词气泡（不弹全屏黑遮罩）
  await page.locator('.w-tok').first().click()
  await page.locator('.word-popover').waitFor()
  await page.keyboard.press('Escape')

  // 4. 18 套真题总览与计时考试
  await page.getByRole('button', { name: /套卷总览/ }).click()
  assert.equal(await page.locator('.paper-row').count(), 18)
  await page.getByRole('button', { name: /返回当前精读/ }).click()
  await page.getByRole('button', { name: /考试模式/ }).click()
  await page.getByRole('button', { name: '立即开始' }).click()
  await page.locator('.exam-clock').waitFor()
  await page.locator('.opt-btn').first().click()
  await page.getByRole('button', { name: '交卷评分' }).click()
  await page.getByRole('button', { name: '确认交卷' }).click()
  await page.getByText(/考试成绩/).waitFor()

  // 5. 统计与设置 + 备份导出
  await page.locator('.nav-list').getByText('统计与设置').click()
  await page.getByText('词汇掌握分布').waitFor()
  await page.getByRole('button', { name: '计划与存档' }).click()
  const dlPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: /导出 JSON 备份/ }).click()
  await dlPromise

  assert.deepEqual(errors, [])
  console.log('端到端冒烟测试：背词撤销、阅读完整解析、悬浮查词、考试交卷与备份全部通过')
}

async function main() {
  const folder = await mkdtemp(join(tmpdir(), 'cet6-ci-'))
  const packaged = process.env.CET6_TEST_EXE
  const server = packaged ? spawn(packaged, [], {
    windowsHide: true,
    env: {
      ...process.env,
      APPDATA: folder,
      CET6FOLIO_NO_BROWSER: '1',
      CET6FOLIO_PORT: process.env.CET6_TEST_PORT,
      CET6FOLIO_AUTOCLOSE: '60',
    },
  }) : spawn('python', ['-B', '-c', launcher, folder], {
    stdio: ['ignore', 'pipe', 'inherit'],
    windowsHide: true,
  })

  let browser
  try {
    const [port] = packaged ? [process.env.CET6_TEST_PORT] : await Promise.race([
      once(server.stdout, 'data'),
      once(server, 'exit').then(() => { throw Error('测试服务启动失败') }),
    ])
    const url = 'http://127.0.0.1:' + Number(port) + '/'
    if (packaged) {
      for (let retry = 0; ; retry++) {
        try {
          const response = await fetch(url + 'api/health')
          assert.equal((await response.json()).desktop, true)
          break
        } catch (err) {
          if (server.exitCode !== null || retry === 80) throw err
          await new Promise(resolve => setTimeout(resolve, 200))
        }
      }
    }
    browser = await chromium.launch({ channel: 'chrome' })
    await exercise(browser, url)
    if (packaged) {
      await browser.close()
      await Promise.race([
        once(server, 'exit'),
        new Promise((_, reject) => setTimeout(() => reject(Error('关窗后未退出')), 18000).unref()),
      ])
      assert.equal(server.exitCode, 0)
      console.log('关窗自动退出通过')
    }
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
