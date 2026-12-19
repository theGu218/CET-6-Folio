import test from 'node:test'
import assert from 'node:assert/strict'
import { lookup, filterWords, tokenize, suggestedWords } from '../src/words.js'

const library = {
  forms: { implemented: 'implement', implement: 'implement', tan: 'tan' },
  words: {
    implement: { word: 'implement', tier: '高频核心', meaning: '实施', exam_freq: 5 },
    tan: { word: 'tan', tier: '六级拓展', meaning: '晒黑', exam_freq: 1 },
  },
  excluded: { sample: 'Tan' },
}
const study = { bookmarks: ['implement'], states: {
  implement: { needs_review: true, status: '学习中' },
  tan: { needs_review: true, reduced: true, status: '已斩' },
} }

test('词形还原保留原文中的大小写、空格和标点，并排除已核实的人名', () => {
  assert.equal(lookup(library, 'Implemented').word, 'implement')
  assert.equal(lookup(library, 'constructor'), undefined)
  assert.equal(lookup(library, 'Tan', 'sample'), undefined)
  assert.equal(lookup(library, 'tan', 'sample').word, 'tan')
  const text = 'Implemented it.  Tan? (注释) air-conditioned'
  const tokens = tokenize(text)
  assert.equal(tokens.join(''), text)
  assert.ok(tokens.includes('air-conditioned'))
})

test('中英文和变形检索，已斩词不进入错词本', () => {
  const find = (section, query = '', tier = '') =>
    filterWords(library, study, section, query, tier, '').map(w => w.word)
  assert.deepEqual(find('all', '实施'), ['implement'])
  assert.deepEqual(find('star', ' IMPLEMENTED '), ['implement'])
  assert.deepEqual(find('wrong'), ['implement'])
  assert.deepEqual(find('reduced'), ['tan'])
  assert.deepEqual(find('all', '', '六级拓展'), ['tan'])
  assert.deepEqual(find('all', 'nothing'), [])
})

test('备考建议向上取整，考试当天、过期或未设置不除以零', () => {
  assert.equal(suggestedWords(201, 10), 21)
  assert.equal(suggestedWords(0, 10), 0)
  for (const day of [0, null, -1]) assert.equal(suggestedWords(201, day), null)
})
