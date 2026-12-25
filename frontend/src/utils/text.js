/**
 * 文本处理、时间格式化与高亮切分工具函数（纯函数，可直接单测）
 */

export const VOCAB_MODES = {
  daily: '今日背词',
  review: '到期复习',
  new: '只学新词',
  wrong: '错词强化',
  star: '生词复习',
}

const WEEKDAYS = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六']

export function formatChineseDate(isoDate) {
  if (!isoDate || !/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) return isoDate || ''
  const [y, m, d] = isoDate.split('-').map(Number)
  const dt = new Date(y, m - 1, d)
  return `${m} 月 ${d} 日 · ${WEEKDAYS[dt.getDay()]}`
}

export function greetingPeriod(hour = new Date().getHours()) {
  if (hour >= 5 && hour < 11) return '早上'
  if (hour >= 11 && hour < 13) return '中午'
  if (hour >= 13 && hour < 18) return '下午'
  return '晚上'
}

export function formatMinutesLabel(minutes) {
  const safe = Math.max(0, Math.round(Number(minutes) || 0))
  const h = Math.floor(safe / 60)
  const m = safe % 60
  if (!h) return `${m} 分钟`
  return m ? `${h} 小时 ${m} 分钟` : `${h} 小时`
}

export function clockText(seconds) {
  const safe = Math.max(0, Math.ceil(Number(seconds) || 0))
  const m = String(Math.floor(safe / 60)).padStart(2, '0')
  const s = String(safe % 60).padStart(2, '0')
  return `${m}:${s}`
}

export function formatDuration(seconds) {
  const safe = Math.max(0, Math.round(Number(seconds) || 0))
  const m = Math.floor(safe / 60)
  const s = safe % 60
  if (!m) return `${s} 秒`
  return s ? `${m} 分 ${s} 秒` : `${m} 分钟`
}

export function cleanDisplayText(text) {
  return (text || '')
    .replace(/_([^_]+)_/g, '$1')
    .replace(/([a-z)][.!?])(?=[A-Z])/g, '$1 ')
}

export function splitHighlight(sentence, target) {
  const text = cleanDisplayText(sentence || '')
  if (!target) return [text, '', '']
  const idx = text.toLowerCase().indexOf(target.toLowerCase())
  if (idx < 0) return [text, '', '']
  return [text.slice(0, idx), text.slice(idx, idx + target.length), text.slice(idx + target.length)]
}

export function splitEvidenceParagraph(paragraph, evidence) {
  if (!evidence) return [cleanDisplayText(paragraph)]
  const idx = paragraph.indexOf(evidence)
  if (idx < 0) return [cleanDisplayText(paragraph)]
  const rawParts = [
    paragraph.slice(0, idx),
    evidence,
    paragraph.slice(idx + evidence.length),
  ]
  return rawParts.map((part, i) => {
    const needSpace = /[a-z)][.!?]$/.test(part) && /^[A-Z]/.test(rawParts[i + 1] || '')
    return cleanDisplayText(part) + (needSpace ? ' ' : '')
  })
}

export function splitClozePieces(text) {
  return (text || '').split(/\{(\d+)\}/).map((piece, i) =>
    i % 2 ? { num: Number(piece) } : { text: piece },
  )
}

export function tokenizeWords(text) {
  return (text || '').split(/(?<![a-z0-9])(air-condition[a-z]*|[a-z]+(?:-[a-z]+)?)(?![a-z0-9])/gi)
}

export function reviewTargetToday(vocab, today) {
  const done = vocab?.reviews_today || 0
  const due = vocab?.due || 0
  const limit = today?.review_limit || 60
  return Math.max(done, Math.min(limit, done + due))
}
