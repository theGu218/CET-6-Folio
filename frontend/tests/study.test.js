import assert from 'node:assert/strict'
import test from 'node:test'
import { daysLeft, reviewPlan, splitEvidence, displayText, paragraphParts } from '../src/study.js'
import { practice } from '../src/api.js'

test('未设置日期、当天、跨闰日', () => {
  assert.equal(daysLeft('2028-02-28', ''), null)
  assert.equal(daysLeft('2028-02-28', '2028-02-28'), 0)
  assert.equal(daysLeft('2028-02-28', '2028-03-01'), 2)
})

test('到期复习显示实际任务数，受每日上限限制', () => {
  const plan = (reviews_today, due) => reviewPlan({ vocab: { reviews_today, due }, today: { review_limit: 60 } })
  assert.equal(plan(0, 0), 0)
  assert.equal(plan(5, 7), 12)
  assert.equal(plan(5, 70), 60)
})

test('先按原文切分证据，再去除印刷标记和补句间空格', () => {
  const raw = 'A _syllable_ (音节).But why?'
  const parts = splitEvidence(raw, 'But why?')
  assert.equal(parts.join(''), raw)
  assert.equal(parts[1], 'But why?')
  assert.equal(displayText(raw), 'A syllable (音节). But why?')
  assert.deepEqual(paragraphParts(raw, 'But why?'), ['A syllable (音节). ', 'But why?', ''])
  assert.equal(displayText('U.S. 2.5'), 'U.S. 2.5')
  assert.deepEqual(splitEvidence(raw, '不存在'), [raw])
})

test('练习请求传递版本并提示过期，拒绝静默重发', async () => {
  let calls = 0
  await assert.rejects(practice('old', 'answer', '51A', async (path, opts) => {
    calls++
    assert.equal(path, '/api/preview')
    assert.equal(opts.method, 'POST')
    assert.equal(opts.headers['X-Coach'], 'study')
    assert.equal(JSON.parse(opts.body).revision, 'old')
    return Response.json({ detail: '进度已更新' }, { status: 409 })
  }), /进度已更新/)
  assert.equal(calls, 1)
})
