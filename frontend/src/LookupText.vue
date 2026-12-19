<script setup>
import { computed } from 'vue'
import { lookup, tokenize } from './words.js'
const props = defineProps({ text: String, library: Object, passage: String, highlight: Boolean, states: Object })
defineEmits(['lookup'])
const parts = computed(() => tokenize(props.text).map((text, i) => ({
  text,
  word: i % 2 ? lookup(props.library, text, props.passage) : null,
})))
</script>

<template>
  <template v-for="(part,i) in parts" :key="i"><button v-if="i % 2" class="token"
    :class="{ core:highlight && part.word && !states[part.word.word]?.reduced && states[part.word.word]?.status !== '已掌握' }"
    :tabindex="part.word ? 0 : -1" @click="$emit('lookup',part)">{{ part.text }}</button><template v-else>{{ part.text }}</template></template>
</template>

<style scoped>
.token { display:inline; padding:0; vertical-align:baseline; line-height:inherit; text-align:inherit; border-radius:.12em }
.core { background:#dce6ff; color:#183aa4 }
.token:hover,.token:focus-visible { text-decoration:underline; color:var(--blue) }
mark .token { background:transparent }
</style>
