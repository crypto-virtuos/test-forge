<script setup>
import { computed } from 'vue'
import Machine from './Machine.vue'
const props = defineProps({ stats: Object, baseline: Object })
const format = (n) =>
  n == null ? '—' : Number(n.toFixed(3)).toLocaleString('zh-CN', { maximumFractionDigits: 3 })
const names = { steady: '恒定负载', step: '阶梯加压', spike: '突增与恢复' }
const fields = [
  ['requests', '请求数'],
  ['rps', 'RPS'],
  ['failed', '失败率 %'],
  ['p50_ms', 'P50 ms'],
  ['p95_ms', 'P95 ms'],
  ['p99_ms', 'P99 ms'],
  ['max_ms', '最长 ms'],
  ['avg_ms', '平均 ms'],
  ['cpu_peak', 'CPU 峰值 %'],
  ['memory_peak', '内存峰值 %'],
]
function value(k, src) {
  return src?.[k] == null ? null : src[k] * (k === 'failed' ? 100 : 1)
}
function delta(k) {
  const a = value(k, props.stats),
    b = value(k, props.baseline)
  if (a == null || b == null) return '—'
  return (a > b ? '+' : '') + format(a - b)
}
const tiles = [
  ['count', '每秒完成请求数', '#148a79'],
  ['p95', '每秒 P95 · ms', '#7261cd'],
  ['cpu', 'CPU · %', '#2381d5'],
  ['memory', '内存 · %', '#d67847'],
  ['disk', '磁盘读写 · MiB/s', '#467287'],
  ['net', '网络收发 · MiB/s', '#9962b4'],
]
const charts = computed(() =>
  tiles.map(([key, label, color]) => {
    const samples = props.stats.series || []
    const vals = samples.map((s) => s[key])
    const peak = Math.max(0, ...vals.filter((v) => v != null))
    const top = ['cpu', 'memory'].includes(key) ? 100 : peak || 1
    return { key, label, color, peak: vals.some((v) => v != null) ? peak : null, vals, top }
  }),
)
const signature = (data) =>
  JSON.stringify([
    data.route,
    data.mode,
    data.stages,
    data.machine.cpu,
    data.machine.cores,
    data.machine.ram,
    data.machine.memory_limit,
    data.machine.os,
  ])
</script>
<template>
  <div v-if="stats.nodes" class="summary">
    <p>
      {{ stats.nodes[0]?.local ? '同机多进程' : 'SSH 节点池' }} · 独立 Mock · 各节点 RPS
      相加，分位数按全部请求最近秩计算。
    </p>
    <p class="hint" v-if="baseline">请核对节点、负载和机器快照，跨环境差值仅供参考。</p>
    <div v-if="stats.requests" class="readings">
      <div v-for="[key, label] in fields.slice(0, 8)" :key="key">
        <span>{{ label }}</span
        ><strong>{{ format(value(key, stats)) }}</strong>
        <small v-if="baseline?.nodes && baseline.requests"
          >基准 {{ format(value(key, baseline)) }} · 差 {{ delta(key) }}</small
        >
      </div>
    </div>
    <details v-for="node in stats.nodes" :key="node.name" class="peer">
      <summary>
        {{ node.name }} · {{ node.vus }} VU · {{ node.online ? '预检在线' : '离线' }}
        <span v-if="node.stats?.series">
          · {{ node.stats.requests }} 次 · {{ format(node.stats.rps) }} RPS · P95
          {{ format(node.stats.p95_ms) }} ms</span
        >
      </summary>
      <LoadResult
        v-if="node.stats?.series"
        :stats="node.stats"
        :baseline="baseline?.nodes?.find((n) => n.name === node.name && n.stats?.series)?.stats"
      />
      <Machine v-else-if="node.host" :host="node.host" />
    </details>
  </div>
  <div v-else class="summary">
    <p>
      {{ names[stats.mode] }} · GET {{ stats.route }} · 目标并发
      {{ stats.stages.map((s) => s.vus + ' VU / ' + s.seconds + 's').join(' → ') }}
    </p>
    <template v-if="stats.series">
      <p class="hint" v-if="baseline && signature(stats) !== signature(baseline)">
        两轮的负载、接口或运行环境不同，差值仅作参考。
      </p>
      <div class="readings">
        <div v-for="[key, label] in fields" :key="key">
          <span>{{ label }}</span
          ><strong>{{ format(value(key, stats)) }}</strong>
          <small v-if="baseline"
            >基准 {{ format(value(key, baseline)) }} · 差 {{ delta(key) }}</small
          >
        </div>
      </div>
      <div v-if="stats.insights?.length" class="hint">
        <b>排查建议 · 基于采样规则</b>
        <p v-for="note in stats.insights" :key="note">{{ note }}</p>
      </div>
      <div class="plots">
        <section v-for="chart in charts" :key="chart.key">
          <div class="row">
            <b>{{ chart.label }}</b
            ><span>峰值 {{ format(chart.peak) }}</span>
          </div>
          <div v-if="chart.peak != null" class="bars">
            <i
              v-for="(v, i) in chart.vals"
              :key="i"
              :title="'第 ' + (i + 1) + ' 段 · ' + format(v)"
              :style="{ height: ((v || 0) * 100) / chart.top + '%', background: chart.color }"
            ></i>
          </div>
          <p v-else>系统未提供此计数器</p>
          <div class="row">
            <span>0 s</span><span>{{ stats.series.at(-1).second }} s</span>
          </div>
        </section>
      </div>
      <p>
        资源为执行节点可见的整体占用，包含其他进程。按约 1 秒采样，末段可能不足 1
        秒。每秒延迟按最近秩，整轮分位数采用 k6 汇总。
      </p>
      <details>
        <summary>逐秒明细</summary>
        <div class="scroll">
          <table>
            <thead>
              <tr>
                <th>时间 s</th>
                <th>请求</th>
                <th>P95 ms</th>
                <th>CPU %</th>
                <th>内存 %</th>
                <th>磁盘 MiB/s</th>
                <th>网络 MiB/s</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in stats.series" :key="s.second">
                <td
                  v-for="k in ['second', 'count', 'p95', 'cpu', 'memory', 'disk', 'net']"
                  :key="k"
                >
                  {{ format(s[k]) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </details>
    </template>
    <details>
      <summary>执行时机器配置</summary>
      <Machine :host="stats.machine" />
    </details>
    <details v-if="baseline">
      <summary>基准机器配置与负载</summary>
      <p>
        {{ names[baseline.mode] }} · {{ baseline.route }} ·
        {{ baseline.stages.map((s) => s.vus + ' VU / ' + s.seconds + 's').join(' → ') }}
      </p>
      <Machine :host="baseline.machine" />
    </details>
  </div>
</template>
<style scoped>
.peer {
  padding: 14px 0;
  border-bottom: 1px solid #e3eaf1;
  overflow-wrap: anywhere;
}
.peer summary {
  cursor: pointer;
  font-weight: 600;
  color: #187a72;
}
.readings,
.plots {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(166px, 100%), 1fr));
  gap: 10px;
  margin: 18px 0;
}
.readings > div,
.plots section {
  background: #f6f8fa;
  border-radius: 8px;
  padding: 12px;
  font-size: 12px;
  min-width: 0;
  color: #66768a;
}
.readings strong {
  color: #1c2b40;
  font-size: 21px;
  display: block;
}
.plots {
  grid-template-columns: repeat(auto-fit, minmax(min(300px, 100%), 1fr));
}
.plots b {
  color: #21324a;
}
.bars {
  height: 84px;
  display: flex;
  align-items: end;
  gap: 2px;
  margin-top: 16px;
  border-bottom: 1px solid #cad4de;
  background: linear-gradient(transparent 49%, #e2e8ef 50%, transparent 51%);
}
.bars i {
  flex: 1;
  border-radius: 3px 3px 0 0;
}
.bars i:hover {
  opacity: 0.6;
}
td,
th {
  padding: 10px;
  cursor: default;
}
</style>
