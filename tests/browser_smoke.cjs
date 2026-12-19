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
  await page.getByRole('navigation').getByText('真题阅读').click()
  const button = name => page.getByRole('button', { name, exact: true })
  const ready = () => page.locator('main[aria-busy=false]').waitFor()
  await button('套卷总览').click()
  assert.equal(await page.locator('.paper').count(), 18)
  await button('返回练习').click()
  await button('选词填空').click()
  await page.locator('.bank button').first().click()
  await button('确认答案').click()
  await page.locator('.feedback').waitFor()
  await ready()
  await page.getByRole('button', { name: /错题本/ }).click()
  const clozeError = page.locator('.error-row').filter({ hasText: '选词填空' })
  await clozeError.getByLabel('标注错因').selectOption('词汇不懂')
  await ready()
  await clozeError.getByRole('button', { name: '带原文重练' }).click()
  await page.getByText('错题重练', { exact: true }).waitFor()
  assert.equal(await page.locator('article .blank').count(), 1)
  await page.locator('.bank button').nth(13).click()
  await button('确认答案').click()
  await page.getByText('回答正确').waitFor()
  await ready()
  await button('返回学习').click()
  await button('段落匹配').click()
  await page.locator('.letters').waitFor()
  await button('考试模式').click()
  await button('开始考试').click()
  await page.getByRole('timer').waitFor()
  await button('C').click()
  await ready()
  await page.reload()
  await page.getByRole('timer').waitFor()
  assert.equal(await page.locator('.feedback').count(), 0)
  await button('交卷').click()
  await button('确认交卷').click()
  await page.getByText(/答对 1\/10/).waitFor()
  assert.deepEqual(errors, [])
  await page.getByRole('navigation').getByText('统计与设置').click()
  await page.getByText(/已答 12 题/).waitFor()
  const download = page.waitForEvent('download')
  await button('导出备份').click()
  const backup = await (await download).path()
  page.on('dialog', dialog => dialog.accept())
  await button('重置学习记录').click()
  await page.getByText(/完成第一道阅读题/).waitFor()
  await ready()
  await page.locator('input[type=file]').setInputFiles(backup)
  await page.getByText(/已答 12 题/).waitFor()
  await ready()
  assert.deepEqual(errors, [])
  console.log('背词撤销、三种题型、错题重练、交卷和备份恢复通过')
}

async function main() {
  const folder = await mkdtemp(join(tmpdir(), 'cet6-ci-'))
  const packaged = process.env.CET6_TEST_EXE
  const server = packaged ? spawn(packaged, [], {
    windowsHide: true, env: { ...process.env, APPDATA: folder, CET6COACH_NO_BROWSER: '1',
      CET6COACH_PORT: process.env.CET6_TEST_PORT, CET6COACH_AUTOCLOSE: '60' },
  }) : spawn('python', ['-B', '-c', launcher, folder], {
    stdio: ['ignore', 'pipe', 'inherit'], windowsHide: true,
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
