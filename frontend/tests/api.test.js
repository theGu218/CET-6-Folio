import test from 'node:test'
import assert from 'node:assert/strict'
import { readOverview } from '../src/api.js'
import {
  cleanDisplayText,
  clockText,
  formatChineseDate,
  formatDuration,
  formatMinutesLabel,
  greetingPeriod,
  reviewTargetToday,
  splitClozePieces,
  splitEvidenceParagraph,
  splitHighlight,
  tokenizeWords,
} from '../src/utils/text.js'

test('readOverview 同时请求健康检查与首页概览', async () => {
  const seen = []
  const fakeFetch = async (url) => {
    seen.push(url)
    const body = url === '/api/health'
      ? { status: 'ok', schema: 5, frontend_ready: true }
      : { today: { date: '2026-12-23' }, vocab: { total: 2163 }, reading: { total: 18 } }
    return {
      ok: true,
      headers: new Headers({ 'content-type': 'application/json' }),
      json: async () => body,
    }
  }
  const res = await readOverview(fakeFetch)
  assert.deepEqual(seen, ['/api/health', '/api/dashboard'])
  assert.equal(res.health.schema, 5)
  assert.equal(res.dashboard.vocab.total, 2163)
})

test('readOverview 对非 JSON 或服务端报错给出清晰提示', async () => {
  const errFetch = async () => ({
    ok: false,
    status: 503,
    headers: new Headers({ 'content-type': 'application/json' }),
    json: async () => ({ detail: '学习记录无法读取，原文件已保留。' }),
  })
  await assert.rejects(() => readOverview(errFetch), /学习记录无法读取/)
})

test('文本处理：证据句高亮、去印刷标记与补空格', () => {
  assert.equal(cleanDisplayText('The _carnivores_ ran.Then stopped.'), 'The carnivores ran. Then stopped.')
  const parts = splitEvidenceParagraph('First sentence.Second target sentence.Third one.', 'Second target sentence.')
  assert.equal(parts.length, 3)
  assert.equal(parts[1], 'Second target sentence. ')
})

test('选词填空分段与英文单词切分', () => {
  const pieces = splitClozePieces('We must {26} our goals and {27} quickly.')
  assert.equal(pieces[1].num, 26)
  assert.equal(pieces[3].num, 27)
  const tokens = tokenizeWords('AI-driven tools help air-conditioned rooms.')
  assert.ok(tokens.includes('air-conditioned'))
  assert.ok(tokens.includes('tools'))
})

test('时间格式化、目标词高亮与今日复习上限计算', () => {
  assert.equal(clockText(65.2), '01:06')
  assert.equal(clockText(-5), '00:00')
  assert.equal(formatDuration(125), '2 分 5 秒')
  assert.deepEqual(splitHighlight('We should implement this.', 'implement'), ['We should ', 'implement', ' this.'])
  assert.equal(reviewTargetToday({ reviews_today: 10, due: 80 }, { review_limit: 60 }), 60)
  assert.equal(reviewTargetToday({ reviews_today: 10, due: 5 }, { review_limit: 60 }), 15)
})

test('日期、问候时段与分钟汇总格式化', () => {
  assert.equal(formatChineseDate('2026-12-23'), '12 月 23 日 · 星期三')
  assert.equal(greetingPeriod(8), '早上')
  assert.equal(greetingPeriod(12), '中午')
  assert.equal(greetingPeriod(15), '下午')
  assert.equal(greetingPeriod(21), '晚上')
  assert.equal(formatMinutesLabel(0), '0 分钟')
  assert.equal(formatMinutesLabel(45), '45 分钟')
  assert.equal(formatMinutesLabel(192), '3 小时 12 分钟')
})
