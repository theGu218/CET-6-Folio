async function getJson(path, request, options = {}) {
  let response
  try {
    response = await request(path, { ...options, signal: AbortSignal.timeout(8000), cache: 'no-store' })
  } catch {
    throw new Error('无法连接本地服务，请检查服务是否已启动。')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : '本地服务暂不可用，请稍后重试。')
  }
  if (!data) throw new Error('返回的数据格式有误。')
  return data
}

export function readLibrary() {
  return getJson('/api/preview/library', fetch)
}

export function readOriginal(passage) {
  return getJson('/api/preview/original?passage=' + encodeURIComponent(passage), fetch)
}

export function practice(revision, action, value = '', request = fetch) {
  return getJson('/api/preview', request, action ? {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Coach': 'study' },
    body: JSON.stringify({ revision, action, value }),
  } : {})
}

export async function readOverview(request = fetch) {
  const [health, dashboard] = await Promise.all([
    getJson('/api/health', request),
    getJson('/api/dashboard', request),
  ])
  if (health.status !== 'ok' || !Number.isInteger(health.schema) ||
      !Number.isInteger(dashboard.vocab?.total) || !Number.isInteger(dashboard.reading?.total)) {
    throw new Error('返回的数据格式有误。')
  }
  return { health, dashboard }
}
