export function clockText(seconds) {
  const safe = Math.max(0, Math.ceil(seconds))
  return [Math.floor(safe / 60), safe % 60].map(n => String(n).padStart(2,'0')).join(':')
}

export function sectionTitle(section) {
  return section.kind === 'cloze' ? '选词填空' : section.kind === 'matching' ? '段落匹配' : section.title
}

export function matchesPaper(paper, year, progress) {
  const total = paper.sections.reduce((n,s) => n+s.total, 0)
  if (year && paper.year !== year) return false
  if (progress === 'complete') return paper.done === total
  if (progress === 'remaining') return paper.done < total
  return true
}

export function passagePieces(text) {
  return text.split(/\{(\d+)\}/).map((piece,i) => i % 2 ? { num:Number(piece) } : { text:piece })
}
