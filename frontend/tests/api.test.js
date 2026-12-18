import assert from 'node:assert/strict'
import test from 'node:test'
import { readOverview } from '../src/api.js'

test('只请求同源接口并返回服务状态和学习概览', async () => {
  const routes = {
    '/api/health': { status: 'ok', schema: 5 },
    '/api/dashboard': { vocab: { total: 2163 }, reading: { total: 18 } },
  }
  const result = await readOverview(async path => Response.json(routes[path]))
  assert.equal(result.health.schema, 5)
  assert.deepEqual(result.dashboard, routes['/api/dashboard'])
})

test('服务不可用时给出可重试的提示', async () => {
  await assert.rejects(readOverview(async () => { throw new TypeError('offline') }), /本地服务/)
})

test('保留后端存档报错，拒绝把 HTML 当成有效数据', async () => {
  await assert.rejects(readOverview(async () =>
    Response.json({ detail: '无法读取学习记录' }, { status: 503 })), /无法读取学习记录/)
  await assert.rejects(readOverview(async () => new Response('<html>')), /数据格式/)
})

test('缺少学习数据时拒绝返回空概览', async () => {
  await assert.rejects(readOverview(async () => Response.json({ status: 'ok' })), /数据格式/)
})
