export function daysLeft(today, exam) {
  if (!exam) return null
  return Math.round((Date.parse(exam) - Date.parse(today)) / 86400000)
}

export function reviewPlan({ vocab, today }) {
  const done = vocab.reviews_today
  return Math.max(done, Math.min(today.review_limit, done + vocab.due))
}

export function splitEvidence(paragraph, evidence) {
  const start = evidence ? paragraph.indexOf(evidence) : -1
  if (start < 0) return [paragraph]
  return [paragraph.slice(0, start), evidence, paragraph.slice(start + evidence.length)]
}

export function displayText(text) {
  return text.replace(/_([^_]+)_/g, '$1').replace(/([a-z)][.!?])(?=[A-Z])/g, '$1 ')
}

export function paragraphParts(paragraph, evidence) {
  const parts = splitEvidence(paragraph, evidence)
  // 根据原文确定命中范围，再处理高亮边界缺失的空格。
  return parts.map((part, i) => {
    const space = /[a-z)][.!?]$/.test(part) && /^[A-Z]/.test(parts[i+1] || '')
    return displayText(part) + (space ? ' ' : '')
  })
}
