export const modes = {
  daily: '今日背词', new: '只学新词', review: '到期复习', wrong: '错词强化', star: '生词复习',
}

export function lookup(library, token, passage) {
  if (passage && library.excluded[passage] === token) return
  const form = token.toLowerCase()
  if (Object.hasOwn(library.forms, form)) return library.words[library.forms[form]]
}

export function tokenize(text) {
  return text.split(/(?<![a-z0-9])(air-condition[a-z]*|[a-z]+)(?![a-z0-9])/gi)
}

export function filterWords(library, study, section, query, tier, status) {
  const search = query.trim().toLowerCase()
  const match = lookup(library, search)
  const starred = new Set(study.bookmarks)
  return Object.values(library.words).filter(item => {
    const state = study.states[item.word]
    if (section === 'star' && !starred.has(item.word)) return false
    if (section === 'wrong' && (!state?.needs_review || state.reduced)) return false
    if (section === 'reduced' && !state?.reduced) return false
    if (tier && item.tier !== tier) return false
    if (status && (state?.status || '未学') !== status) return false
    return match?.word === item.word || item.word.toLowerCase().includes(search) || item.meaning.includes(search)
  }).sort((a, b) => Number(b.word === match?.word) - Number(a.word === match?.word))
}

export function suggestedWords(remaining, days) {
  return days > 0 ? Math.ceil(remaining / days) : null
}
