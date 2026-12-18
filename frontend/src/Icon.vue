<script setup>
defineProps({ name: String })
const paths = {
  home: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2 M7 3v4m10-4v4M3 10h18',
  vocab: 'M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5',
  reading: 'M12 6Q9 3 2 4v15q7-1 10 2 3-3 10-2V4q-7-1-10 2v15',
  stats: 'M9 4l1-2h4l1 2 3 2 2 .2 2 4-2 2v2l2 2-2 4-3-.3-2 1-1 2h-4l-1-2-2-1-3 .3-2-4 2-2v-2l-2-2 2-4L6 6z M15.5 12a3.5 3.5 0 1 0-7 0 3.5 3.5 0 1 0 7 0',
  streak: 'M10 2c1 6-6 8-6 13a8 8 0 0 0 16 0c0-3-1-5-3-7 0 3-1 4-3 5 2-6-1-9-4-11z',
  arrow: 'M3 12h18m-7-7 7 7-7 7',
  back: 'M21 12H3m7-7-7 7 7 7',
  star: 'M12 2l3 6.5 7 1-5 5 1 7-6-3.4-6 3.4 1-7-5-5 7-1z',
  sound: 'M2 9v6h4l6 5V4L6 9z M16 8q4 4 0 8M19 5q7 7 0 14',
  undo: 'M9 4L3 10l6 6M3 10h12a5 5 0 0 1 0 10H9',
  skip: 'M3 5l9 7-9 7zM12 5l9 7-9 7z',
}
</script>

<template>
  <svg class="icon" viewBox="0 0 24 24" aria-hidden="true" stroke="currentColor"
       stroke-linecap="round" stroke-linejoin="round" stroke-width="1.6" fill="none">
    <path :d="paths[name]" />
  </svg>
</template>
