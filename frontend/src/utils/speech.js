/**
 * 智能英语朗读工具：
 * 放开 Edge/Chrome 自带的高质量自然语音（不再用 localService 一刀切屏蔽），
 * 自动按「自然美音 → 自然英音 → 任意 en-US → 任意英语语音 → 浏览器默认 en-US」优雅降级。
 */

let cachedVoices = []

function loadVoices() {
  if (typeof window === 'undefined' || !window.speechSynthesis) return []
  const list = window.speechSynthesis.getVoices() || []
  if (list.length) cachedVoices = list
  return cachedVoices
}

if (typeof window !== 'undefined' && window.speechSynthesis) {
  loadVoices()
  window.speechSynthesis.addEventListener?.('voiceschanged', loadVoices)
}

function pickBestEnglishVoice() {
  const voices = loadVoices()
  const enVoices = voices.filter((v) => /^en[-_]/i.test(v.lang))
  if (!enVoices.length) return null

  const priorities = [
    (v) => /natural/i.test(v.name) && /aria|jenny|guy/i.test(v.name) && /en[-_]US/i.test(v.lang),
    (v) => /natural/i.test(v.name) && /en[-_]US/i.test(v.lang),
    (v) => /natural/i.test(v.name) && /en[-_]GB/i.test(v.lang),
    (v) => /google us english/i.test(v.name),
    (v) => /en[-_]US/i.test(v.lang) && v.localService,
    (v) => /en[-_]US/i.test(v.lang),
    (v) => /en[-_]GB/i.test(v.lang),
    () => true,
  ]

  for (const matcher of priorities) {
    const found = enVoices.find(matcher)
    if (found) return found
  }
  return enVoices[0]
}

export function stopSpeaking() {
  if (typeof window !== 'undefined' && window.speechSynthesis) {
    window.speechSynthesis.cancel()
  }
}

export function speakEnglish(text, { slow = false, onEnd, onError } = {}) {
  if (typeof window === 'undefined' || !window.speechSynthesis) {
    onError?.('当前环境不支持语音朗读，请参考音标。')
    return false
  }
  const clean = (text || '').trim()
  if (!clean) return false

  try {
    window.speechSynthesis.cancel()
    const utter = new SpeechSynthesisUtterance(clean)
    const voice = pickBestEnglishVoice()
    if (voice) {
      utter.voice = voice
      utter.lang = voice.lang
    } else {
      utter.lang = 'en-US'
    }
    utter.rate = slow ? 0.72 : 0.98
    utter.onend = () => onEnd?.()
    utter.onerror = (event) => {
      if (!['canceled', 'interrupted'].includes(event?.error)) {
        onError?.('朗读未能播放，请稍后重试或参考音标。')
      }
    }
    window.speechSynthesis.speak(utter)
    return true
  } catch {
    onError?.('朗读初始化失败，请参考音标。')
    return false
  }
}
