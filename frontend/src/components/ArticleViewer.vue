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
  coreForms: { type: Object, default: () => new Set() }, // Set<string>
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
  if (props.passage.passage_zh) list.push({ id: 'zh', label: '全文参考译文' })
  if (props.passage.vocabulary?.length) list.push({ id: 'vocab', label: '重点词汇' })
  if (props.passage.long_sentence?.sentence) list.push({ id: 'sentence', label: '长难句拆解' })
  return list
})

async function handleArticleClick(e) {
  if (props.disabledLookup) return
  // 若用户正在划词复制，不弹出查词气泡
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

// 仅在切换不同篇目时才回到文章顶部，同篇答题绝对不跳滚动条！
watch(
  () => props.passage.passage_id,
  async () => {
    auxTab.value = ''
    popOpen.value = false
    await nextTick()
    scrollRef.value?.scrollTo(0, 0)
  },
)

defineExpose({ locate })
</script>

<template>
  <section class="article-pane" :class="`fs-${fontSize}`">
    <div v-show="!auxTab" ref="scrollRef" class="article-scroll" @click="handleArticleClick">
      <div v-if="!disabledLookup" class="article-hint">
        提示：单击任意英文单词即可悬浮查词与收藏，拖选可自由复制句子
      </div>
      <p
        v-for="(segs, pIdx) in renderedParagraphs"
        :key="pIdx"
        class="article-para"
        :data-para-label="passage.labels?.[pIdx] || ''"
        lang="en"
      >
        <span class="para-num" :class="{ letter: !!passage.labels?.[pIdx] }">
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
              <span class="pill-no">{{ piece.num }}</span>
              <span>{{ wordbankMap[choices[String(piece.num)]] || '______' }}</span>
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

    <!-- 同屏辅助材料切换（不再弹窗遮挡） -->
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
      <button
        class="aux-tab"
        :class="{ active: !auxTab }"
        @click="auxTab = ''"
      >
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
  border-right: 1px solid var(--border);
  --para-size: 16.5px;
}

.article-pane.fs-sm {
  --para-size: 15px;
}

.article-pane.fs-lg {
  --para-size: 18.5px;
}

.article-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 20px 26px;
}

.article-hint {
  font-size: 12px;
  color: var(--muted);
  margin-bottom: 14px;
  padding-bottom: 10px;
  border-bottom: 1px dashed var(--border);
}

.article-para {
  position: relative;
  padding-left: 34px;
  margin-bottom: 18px;
  font-family: var(--font-serif);
  font-size: var(--para-size);
  line-height: 1.78;
  color: #1e293b;
}

.para-num {
  position: absolute;
  left: 0;
  top: 4px;
  font-family: var(--font-sans);
  font-size: 12px;
  font-weight: 600;
  color: #94a3b8;
  user-select: none;
}

.para-num.letter {
  width: 24px;
  height: 22px;
  line-height: 22px;
  text-align: center;
  border-radius: 6px;
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 700;
}

.w-tok {
  cursor: pointer;
  border-radius: 3px;
  transition: background-color 0.1s ease, color 0.1s ease;
}

.w-tok:hover {
  background: #e0e7ff;
  color: #1d4ed8;
}

.w-core {
  background: #eef2ff;
  border-bottom: 1.5px solid #818cf8;
  color: #1e3a8a;
}

.evidence-mark {
  background: #fef08a;
  color: inherit;
  padding: 1px 2px;
  border-radius: 4px;
}

.cloze-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin: 0 3px;
  padding: 1px 9px;
  border-radius: 6px;
  border: 1.5px solid #c7d2fe;
  background: #f5f7ff;
  color: var(--primary);
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 600;
  vertical-align: baseline;
  transition: all 0.12s ease;
}

.cloze-pill.filled {
  background: #eef2ff;
  border-color: var(--primary);
}

.cloze-pill.current,
.cloze-pill:hover {
  background: var(--primary);
  border-color: var(--primary);
  color: #ffffff;
}

.pill-no {
  font-size: 11px;
  opacity: 0.85;
}

.aux-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 20px;
  border-top: 1px solid var(--border);
  background: var(--surface-subtle);
}

.aux-tab {
  padding: 5px 12px;
  border-radius: 7px;
  font-size: 13px;
  font-weight: 600;
  color: var(--muted);
}

.aux-tab:hover {
  background: #e9eef7;
  color: var(--ink);
}

.aux-tab.active {
  background: var(--primary-soft);
  color: var(--primary);
}

.aux-title {
  font-size: 16px;
  margin-bottom: 14px;
  color: var(--ink);
}

.aux-zh {
  white-space: pre-line;
  font-size: 15px;
  line-height: 1.85;
  color: var(--ink-secondary);
}

.aux-vocab-item {
  padding: 10px 14px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  background: var(--surface-subtle);
  margin-bottom: 10px;
}

.aux-vocab-top {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}

.aux-vocab-top strong {
  font-size: 15px;
  color: var(--primary);
}

.aux-vocab-note {
  margin-top: 4px;
  font-size: 13px;
  color: var(--muted);
}

.aux-long-en {
  font-family: var(--font-serif);
  font-size: 16px;
  line-height: 1.7;
  padding: 14px 16px;
  border-radius: var(--radius-sm);
  background: #f8faff;
  border: 1px solid #dbe4ff;
  margin-bottom: 14px;
}

.aux-long-zh {
  font-size: 14.5px;
  line-height: 1.8;
  color: var(--ink-secondary);
}
</style>
