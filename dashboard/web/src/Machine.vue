<script setup>
import { Cpu, MemoryStick, HardDrive, Network } from 'lucide-vue-next'
defineProps({ host: Object })
</script>
<template>
  <div class="host">
    <div class="machine-grid">
      <div>
        <Cpu />处理器<strong>{{ host.cpu }}</strong
        >{{ host.physical ?? '未知' }} 物理核 / {{ host.logical }} 逻辑核<br />可用上限
        {{ host.cores }} 核
      </div>
      <div>
        <MemoryStick />内存<strong>{{ host.ram }} GiB</strong>可用 {{ host.available }} GiB<br />{{
          host.memory_limit
            ? '配额 ' + host.memory_limit + ' GiB'
            : '占用 ' + host.memory_percent + '%'
        }}
      </div>
      <div>
        <HardDrive />工作磁盘<strong>{{ host.disk }} GiB</strong>空闲
        {{ host.free }} GiB<br />当前工作目录所在卷
      </div>
      <div>
        <Network />网络接口<strong>{{
          host.link_mbps ? host.link_mbps + ' Mbps' : '速率未上报'
        }}</strong
        >活动网卡最高协商值<br />本次走本地回环
      </div>
    </div>
    <p>
      {{ host.scope }} · {{ host.os }} / {{ host.arch }} ·
      {{ new Date(host.captured * 1000).toLocaleString('zh-CN') }} · 物理核为系统可见值，容器配额按
      cgroup v2 读取。
    </p>
  </div>
</template>
<style scoped>
.machine-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(185px, 100%), 1fr));
  gap: 12px;
  margin: 16px 0 10px;
}
.machine-grid > div {
  background: #f5f8fa;
  border-radius: 10px;
  padding: 14px;
  color: #637289;
  font-size: 12px;
  line-height: 1.7;
}
.machine-grid strong {
  display: block;
  font-size: 18px;
  color: #1c2b41;
  margin: 5px 0 4px;
  overflow-wrap: anywhere;
}
.machine-grid svg {
  vertical-align: middle;
  margin-right: 8px;
  color: #08796b;
}
.host p {
  font-size: 12px;
}
</style>
