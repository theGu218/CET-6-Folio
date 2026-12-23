/**
 * CET-6 Coach 3.0 规范 REST API 客户端
 */

async function requestJson(path, options = {}, customFetch = fetch) {
  let response
  try {
    response = await customFetch(path, {
      ...options,
      cache: 'no-store',
      signal: options.signal || AbortSignal.timeout(12000),
      headers: {
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...(options.headers || {}),
      },
    })
  } catch {
    throw new Error('无法连接本地学习服务，请确认程序仍在运行。')
  }

  const contentType = response.headers.get('content-type') || ''
  const isJson = contentType.includes('application/json')
  const data = isJson ? await response.json().catch(() => null) : null

  if (!response.ok) {
    const msg = typeof data?.detail === 'string'
      ? data.detail
      : (Array.isArray(data?.detail) ? data.detail[0]?.msg : null)
    throw new Error(msg || `请求失败（${response.status}），请稍后重试。`)
  }
  if (!data) {
    throw new Error('本地服务返回了意外的数据格式。')
  }
  return data
}

export const api = {
  // 系统与首页
  health: (f) => requestJson('/api/health', {}, f),
  dashboard: (f) => requestJson('/api/dashboard', {}, f),
  tickActivity: () => requestJson('/api/activity/tick', { method: 'POST' }),

  // 核心背词
  getVocabSession: (mode) =>
    requestJson(mode ? `/api/vocab/session?mode=${encodeURIComponent(mode)}` : '/api/vocab/session'),
  startVocabSession: (mode) =>
    requestJson('/api/vocab/session/start', { method: 'POST', body: JSON.stringify({ mode }) }),
  rateWord: (word, rating) =>
    requestJson('/api/vocab/session/rate', { method: 'POST', body: JSON.stringify({ word, rating }) }),
  reduceSessionWord: (word) =>
    requestJson('/api/vocab/session/reduce', { method: 'POST', body: JSON.stringify({ word }) }),
  undoVocab: () =>
    requestJson('/api/vocab/session/undo', { method: 'POST' }),
  toggleStar: (word) =>
    requestJson(`/api/vocab/words/${encodeURIComponent(word)}/star`, { method: 'POST' }),
  setWordReduced: (word, reduced) =>
    requestJson(`/api/vocab/words/${encodeURIComponent(word)}/reduce`, {
      method: 'POST',
      body: JSON.stringify({ reduced }),
    }),
  listWords: (params = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
    })
    return requestJson(`/api/vocab/words?${qs.toString()}`)
  },
  getWord: (word) => requestJson(`/api/vocab/words/${encodeURIComponent(word)}`),
  lookupWord: (q, passageId = '') =>
    requestJson(`/api/vocab/lookup?q=${encodeURIComponent(q)}&passage_id=${encodeURIComponent(passageId)}`),
  getCoreForms: () => requestJson('/api/vocab/core-forms'),

  // 真题阅读
  listPapers: () => requestJson('/api/reading/papers'),
  getPassage: (passageId, view = 'learn') =>
    requestJson(`/api/reading/passages/${encodeURIComponent(passageId)}?view=${encodeURIComponent(view)}`),
  answerQuestion: (passageId, qid, choice) =>
    requestJson(`/api/reading/passages/${encodeURIComponent(passageId)}/answer`, {
      method: 'POST',
      body: JSON.stringify({ qid: String(qid), choice }),
    }),
  resetPassage: (passageId) =>
    requestJson(`/api/reading/passages/${encodeURIComponent(passageId)}/reset`, { method: 'POST' }),
  startExam: (passageId, minutes) =>
    requestJson(`/api/reading/passages/${encodeURIComponent(passageId)}/exam/start`, {
      method: 'POST',
      body: JSON.stringify({ minutes }),
    }),
  examPick: (passageId, qid, choice) =>
    requestJson(`/api/reading/passages/${encodeURIComponent(passageId)}/exam/pick`, {
      method: 'POST',
      body: JSON.stringify({ qid: String(qid), choice }),
    }),
  submitExam: (passageId) =>
    requestJson(`/api/reading/passages/${encodeURIComponent(passageId)}/exam/submit`, { method: 'POST' }),
  cancelExam: (passageId) =>
    requestJson(`/api/reading/passages/${encodeURIComponent(passageId)}/exam/cancel`, { method: 'POST' }),
  listMistakes: (kind = '') =>
    requestJson(kind ? `/api/reading/mistakes?kind=${encodeURIComponent(kind)}` : '/api/reading/mistakes'),
  getMistakeContext: (questionKey) =>
    requestJson(`/api/reading/mistakes/${encodeURIComponent(questionKey)}/context`),
  retryMistake: (questionKey, choice) =>
    requestJson(`/api/reading/mistakes/${encodeURIComponent(questionKey)}/retry`, {
      method: 'POST',
      body: JSON.stringify({ choice }),
    }),
  setErrorReason: (questionKey, reason) =>
    requestJson(`/api/reading/mistakes/${encodeURIComponent(questionKey)}/reason`, {
      method: 'PUT',
      body: JSON.stringify({ reason }),
    }),
  getOriginal: (passageId) =>
    requestJson(`/api/reading/original/${encodeURIComponent(passageId)}`),

  // 统计与设置
  getStats: () => requestJson('/api/stats/overview'),
  getSettings: () => requestJson('/api/settings'),
  updateSettings: (payload) =>
    requestJson('/api/settings', { method: 'PUT', body: JSON.stringify(payload) }),
  exportBackupUrl: () => '/api/data/export',
  importBackup: (payload) =>
    requestJson('/api/data/import', { method: 'POST', body: JSON.stringify({ payload }) }),
  importLegacy: () =>
    requestJson('/api/data/import-legacy', { method: 'POST' }),
  importWordsCsv: (csvText) =>
    requestJson('/api/data/import-words', { method: 'POST', body: JSON.stringify({ csv_text: csvText }) }),
  resetData: () =>
    requestJson('/api/data/reset', { method: 'POST', body: JSON.stringify({ confirm: 'RESET' }) }),
}

export async function readOverview(customFetch = fetch) {
  const [health, dashboard] = await Promise.all([
    api.health(customFetch),
    api.dashboard(customFetch),
  ])
  if (health.status !== 'ok' || !Number.isInteger(health.schema)) {
    throw new Error('返回的服务状态格式有误。')
  }
  return { health, dashboard }
}
