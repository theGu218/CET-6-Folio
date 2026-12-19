import assert from 'node:assert/strict'
import test from 'node:test'
import { clockText, matchesPaper, passagePieces } from '../src/reading.js'

test('考试剩余时间向上取整，到时不显示负数', () => {
  assert.equal(clockText(599.5), '10:00')
  assert.equal(clockText(0.1), '00:01')
  assert.equal(clockText(-3), '00:00')
})
test('同句多个填空保留标点与题号', () => {
  assert.deepEqual(passagePieces('a {26}, {27}.'), [
    {text:'a '},{num:26},{text:', '},{num:27},{text:'.'},
  ])
})
test('套卷筛选以全部题型完成为准', () => {
  const paper = {year:2025, done:25, sections:[10,10,5,5].map(total=>({total}))}
  assert.equal(matchesPaper(paper,2025,'remaining'),true)
  assert.equal(matchesPaper(paper,2024,''),false)
  assert.equal(matchesPaper(paper,2025,'complete'),false)
  assert.equal(matchesPaper({...paper,done:30},'','complete'),true)
})
