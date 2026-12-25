<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import WordPopover from './WordPopover.vue'
import { api } from '../api.js'
import { splitClozePieces, splitEvidenceParagraph, tokenizeWords } from '../utils/text.js'

const props = defineProps({
  passage: { type: Object, required: true },
  activeQid: { type: String, default: '' },
  choices: { type: Object, default: () => ({}) },
  evidence: { type: String, default: '' },
  evidenceParagraph: { type: Number, default: 0 },
  fontSize: { type: String, default: 'md' }, // sm | md | lg
  highlightCore: { type: Boolean, default: false },
  coreForms: { type: Object, default: () => new Set() },
  disabledLookup: { type: Boolean, default: false },
})

const emit = defineEmits(['select-blank', 'toast'])

const scrollRef = ref(null)
const auxTab = ref('') // '' | zh | vocab | sentence

// 轻量悬浮查词气泡状态
const popOpen = ref(false)
const popLoading = ref(false)
const popResult = ref(null)
const popAnchor = ref({ x: 0, y: 0 })

const wordbankMap = computed(() =>
  Object.fromEntries((props.passage.wordbank || []).map((w) => [w.letter, w.word])),
)

const renderedParagraphs = computed(() => {
  const list = props.passage.paragraphs || []
  return list.map((raw) => {
    const segs = splitEvidenceParagraph(raw, props.evidence)
    return segs.map((segText, segIdx) => ({
      highlighted: segIdx === 1 && segs.length === 3,
      pieces: splitClozePieces(segText).map((piece) => {
        if (piece.num) return piece
        return {
          tokens: tokenizeWords(piece.text).map((tok, tIdx) => ({
            text: tok,
            isWord: tIdx % 2 === 1,
            isCore: tIdx % 2 === 1 && props.highlightCore && props.coreForms.has(tok.toLowerCase()),
          })),
        }
      }),
    }))
  })
})

const auxTabs = computed(() => {
  if (props.disabledLookup) return []
  const list = []
  if (props.passage.passage_zh) list.push({ id: 'zh', label: '参考译文' })
  if (props.passage.vocabulary?.length) list.push({ id: 'vocab', label: '重点词汇' })
  if (props.passage.long_sentence?.sentence) list.push({ id: 'sentence', label: '长难句' })
  return list
})

async function handleArticleClick(e) {
  if (props.disabledLookup) return
  const selection = window.getSelection()?.toString() || ''
  if (selection.trim().length > 0) return

  const span = e.target.closest?.('[data-word]')
  if (!span) return
  const wordText = span.getAttribute('data-word')
  if (!wordText) return

  const rect = span.getBoundingClientRect()
  popAnchor.value = { x: rect.left, y: rect.bottom }
  popOpen.value = true
  popLoading.value = true
  popResult.value = { found: false, query: wordText }
  try {
    popResult.value = await api.lookupWord(wordText, props.passage.passage_id || '')
  } catch (err) {
    popOpen.value = false
    emit('toast', err.message, 'error')
  } finally {
    popLoading.value = false
  }
}

async function locate(paragraphLabel = '') {
  auxTab.value = ''
  await nextTick()
  const box = scrollRef.value
  if (!box) return
  let target = null
  if (paragraphLabel) {
    target = box.querySelector(`[data-para-label="${paragraphLabel}"]`)
  } else {
    target =
      box.querySelector('mark.evidence-mark') ||
      box.querySelector('.cloze-pill.current') ||
      (props.evidenceParagraph > 0 ? box.querySelectorAll('p.article-para')[props.evidenceParagraph - 1] : null)
  }
  target?.scrollIntoView({ block: 'center', behavior: 'smooth' })
}

function toggleZh() {
  if (!props.passage.passage_zh) return
  auxTab.value = auxTab.value === 'zh' ? '' : 'zh'
}

watch(
  () => props.passage.passage_id,
  async () => {
    auxTab.value = ''
    popOpen.value = false
    await nextTick()
    scrollRef.value?.scrollTo(0, 0)
  },
)

defineExpose({ locate, toggleZh })
</script>

<template>
  <section class="article-pane" :class="`fs-${fontSize}`">
    <div v-show="!auxTab" ref="scrollRef" class="article-scroll" @click="handleArticleClick">
      <div v-if="!disabledLookup" class="article-hint">
        单击英文单词即可悬浮查词与收藏，拖选可自由复制原文
      </div>
      <p
        v-for="(segs, pIdx) in renderedParagraphs"
        :key="pIdx"
        class="article-para"
        :data-para-label="passage.labels?.[pIdx] || ''"
        lang="en"
      >
        <span class="para-num num" :class="{ letter: !!passage.labels?.[pIdx] }">
          {{ passage.labels?.[pIdx] || String(pIdx + 1).padStart(2, '0') }}
        </span>
        <component
          v-for="(seg, sIdx) in segs"
          :key="sIdx"
          :is="seg.highlighted ? 'mark' : 'span'"
          :class="{ 'evidence-mark': seg.highlighted }"
        >
          <template v-for="(piece, pcIdx) in seg.pieces" :key="pcIdx">
            <button
              v-if="piece.num"
              type="button"
              class="cloze-pill"
              :class="{
                current: String(piece.num) === String(activeQid),
                filled: !!choices[String(piece.num)],
              }"
              @click.stop="emit('select-blank', String(piece.num))"
            >
              <span class="pill-no num">{{ piece.num }}</span>
              <span lang="en">{{ wordbankMap[choices[String(piece.num)]] || '______' }}</span>
            </button>
            <template v-else>
              <template v-for="(tok, tIdx) in piece.tokens" :key="tIdx">
                <span
                  v-if="tok.isWord && !disabledLookup"
                  class="w-tok"
                  :class="{ 'w-core': tok.isCore }"
                  :data-word="tok.text"
                >{{ tok.text }}</span>
                <template v-else>{{ tok.text }}</template>
              </template>
            </template>
          </template>
        </component>
      </p>
    </div>

    <!-- 同屏辅助材料 -->
    <div v-if="auxTab && !disabledLookup" class="article-scroll aux-view">
      <template v-if="auxTab === 'zh'">
        <h3 class="aux-title">全文参考译文</h3>
        <div class="aux-zh">{{ passage.passage_zh }}</div>
      </template>
      <template v-else-if="auxTab === 'vocab'">
        <h3 class="aux-title">本篇重点词汇与搭配</h3>
        <div v-for="v in passage.vocabulary" :key="v.word" class="aux-vocab-item">
          <div class="aux-vocab-top">
            <strong lang="en">{{ v.word }}</strong>
            <span>{{ v.meaning }}</span>
          </div>
          <p v-if="v.note" class="aux-vocab-note">{{ v.note }}</p>
        </div>
      </template>
      <template v-else-if="auxTab === 'sentence' && passage.long_sentence">
        <h3 class="aux-title">长难句拆解</h3>
        <p class="aux-long-en" lang="en">{{ passage.long_sentence.sentence }}</p>
        <p class="aux-long-zh">{{ passage.long_sentence.analysis }}</p>
      </template>
    </div>

    <!-- 底部同屏切换标签 -->
    <div v-if="auxTabs.length" class="aux-bar">
      <button class="aux-tab" :class="{ active: !auxTab }" @click="auxTab = ''">
        阅读原文
      </button>
      <button
        v-for="t in auxTabs"
        :key="t.id"
        class="aux-tab"
        :class="{ active: auxTab === t.id }"
        @click="auxTab = auxTab === t.id ? '' : t.id"
      >
        {{ t.label }}
      </button>
    </div>

    <WordPopover
      :open="popOpen"
      :loading="popLoading"
      :result="popResult"
      :anchor="popAnchor"
      @close="popOpen = false"
      @toast="(msg, type) => emit('toast', msg, type)"
    />
  </section>
</template>

<style scoped>
.article-pane {
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
  background: var(--bg);
  border-right: 1px solid var(--border);
  --para-size: 17.5px;
}

.article-pane.fs-sm {
  --para-size: 15.5px;
}

.article-pane.fs-lg {
  --para-size: 19px;
}

.article-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 24px 32px;
}

.article-hint {
  font-size: 12px;
  color: var(--muted);
  margin-bottom: 18px;
  padding-bottom: 10px;
  border-bottom: 1px dashed var(--border-strong);
}

.article-para {
  position: relative;
  padding-left: 34px;
  margin-bottom: 18px;
  font-family: var(--font-serif);
  font-size: var(--para-size);
  line-height: 1.78;
  color: var(--ink-reading);
}

.para-num {
  position: absolute;
  left: 0;
  top: 5px;
  font-size: 13px;
  color: var(--muted);
  user-select: none;
}

.para-num.letter {
  width: 24px;
  height: 22px;
  line-height: 22px;
  text-align: center;
  border-radius: 6px;
  background: var(--surface-subtle);
  color: var(--ink);
  font-weight: 700;
}

.w-tok {
  cursor: pointer;
  border-radius: 2px;
}

.w-tok:hover {
  text-decoration: underline dotted var(--ink) 1.5px;
  text-underline-offset: 3px;
}

.w-core {
  background: var(--surface-subtle);
  border-bottom: 1.5px solid var(--marker-strong);
}

.evidence-mark {
  background: var(--marker-soft);
  box-shadow: inset 0 -2px 0 var(--marker);
  border-radius: 2px;
  color: inherit;
  -webkit-box-decoration-break: clone;
  box-decoration-break: clone;
}

.cloze-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin: 0 3px;
  padding: 1px 10px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--ink);
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 600;
  vertical-align: baseline;
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.cloze-pill [lang="en"] {
  font-family: var(--font-serif);
  font-weight: 400;
}

.cloze-pill.filled {
  background: var(--surface-subtle);
  border-color: var(--ink);
}

.cloze-pill.current,
.cloze-pill:hover {
  background: var(--ink);
  border-color: var(--ink);
  color: var(--surface);
}

.pill-no {
  font-size: 11.5px;
  opacity: 0.72;
}

.aux-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 26px;
  border-top: 1px solid var(--border);
  background: var(--bg);
}

.aux-tab {
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-secondary);
  transition: background-color 0.15s ease, color 0.15s ease;
}

.aux-tab:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

.aux-tab.active {
  background: var(--surface);
  color: var(--ink);
  font-weight: 600;
  box-shadow: var(--shadow-sm);
}

.aux-title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 14px;
  color: var(--ink);
}

.aux-zh {
  white-space: pre-line;
  font-family: var(--font-sans);
  font-size: 15px;
  line-height: 1.8;
  color: var(--ink-secondary);
}

.aux-vocab-item {
  padding: 12px 0;
  border-bottom: 1px solid var(--border);
}

.aux-vocab-top {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}

.aux-vocab-top strong {
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 600;
  color: var(--ink);
}

.aux-vocab-note {
  margin-top: 4px;
  font-size: 13px;
  color: var(--muted);
}

.aux-long-en {
  font-family: var(--font-serif);
  font-size: 17px;
  line-height: 1.7;
  padding: 12px 16px;
  border-left: 2px solid var(--border-strong);
  background: var(--surface);
  margin-bottom: 14px;
  color: var(--ink);
}

.aux-long-zh {
  font-size: 14.5px;
  line-height: 1.8;
  color: var(--ink-secondary);
}
</style>
