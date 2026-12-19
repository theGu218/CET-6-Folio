<script setup>
defineProps({ snapshot: Object, checking: Boolean })
defineEmits(['refresh'])
</script>

<template>
  <section class="panel settings">
    <h2>本地服务已连接</h2>
    <p>新版学习记录单独保存在本机。重启服务后可继续练习，旧版存档保持原样。</p>
    <dl>
      <dt>内置词库</dt><dd>{{ snapshot.dashboard.vocab.total.toLocaleString('zh-CN') }} 词</dd>
      <dt>真题阅读</dt><dd>{{ snapshot.dashboard.reading.total }} 套</dd>
      <dt>存档格式</dt><dd>v{{ snapshot.health.schema }}</dd>
    </dl>
    <button class="outline" :disabled="checking" @click="$emit('refresh')">重新检查</button>
  </section>
</template>
