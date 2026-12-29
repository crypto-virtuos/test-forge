<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RefreshCw, Play } from 'lucide-vue-next'
import Machine from './Machine.vue'
import LoadResult from './LoadResult.vue'
const props = defineProps({ tasks: Array, runs: Array, api: Function })
defineEmits(['edit', 'open', 'launch'])
const host = ref(),
  error = ref(''),
  primary = ref(0),
  base = ref(0),
  current = ref(),
  compare = ref(),
  fault = ref('')
const records = computed(() => props.runs.filter((r) => r.kind === 'load' && r.total > 0))
const plans = computed(() => props.tasks.filter((t) => t.kind === 'load'))
const active = computed(() => props.runs.filter((r) => r.kind === 'load' && !r.total))
async function detect() {
  error.value = ''
  try {
    host.value = await props.api('machine')
  } catch (e) {
    error.value = e.message
  }
}
const nodes = ref([])
const stamp = ref('')
let timer
async function ping() {
  try {
    const data = await props.api('machine?fleet=1')
    nodes.value = Array.isArray(data) ? data : []
    stamp.value = new Date().toLocaleTimeString('zh-CN')
  } catch {
    nodes.value = []
    stamp.value = '探测失败'
  }
}
onMounted(() => {
  detect()
  ping()
  timer = setInterval(ping, 15000)
})
onBeforeUnmount(() => clearInterval(timer))
watch(
  () => records.value[0]?.id,
  (id) => {
    primary.value = id || 0
    if (base.value === id) base.value = 0
  },
  { immediate: true },
)
watch(
  [primary, base],
  async ([id, b], old, cleanup) => {
    let stale = false
    cleanup(() => (stale = true))
    fault.value = ''
    compare.value = null
    current.value = null
    if (!id) return
    try {
      const [a, other] = await Promise.all([
        props.api('runs/' + id),
        b ? props.api('runs/' + b) : null,
      ])
      if (stale) return
      current.value = a
      compare.value = other?.result?.[0]?.detail
      if (b && Boolean(a.result?.[0]?.detail?.nodes) !== Boolean(compare.value?.nodes)) {
        fault.value = '请使用相同执行方式的报告作为基准。'
        compare.value = null
        return
      }
      if (b && compare.value?.nodes && !compare.value.requests) {
        fault.value = '基准没有完整的节点采样。'
        compare.value = null
        return
      }
      if (b && !compare.value?.series && !compare.value?.nodes?.length)
        fault.value = '基准没有有效采样，请选择其他记录。'
    } catch (e) {
      if (!stale) fault.value = e.message
    }
  },
  { immediate: true },
)
const report = computed(() => current.value?.result?.[0])
function title(r) {
  return (
    '#' + r.id + ' · ' + r.name + ' · ' + new Date(r.created * 1000).toLocaleTimeString('zh-CN')
  )
}
</script>
<template>
  <div class="bench">
    <section class="card">
      <div class="row">
        <h2>执行节点</h2>
        <button class="link" @click="detect"><RefreshCw />重新探测</button>
      </div>
      <p v-if="error" class="error">{{ error }}</p>
      <Machine v-if="host" :host="host" />
      <p v-else-if="!error">读取 CPU、内存、磁盘和网络配置…</p>
    </section>
    <section class="card">
      <div class="row">
        <h2>并行节点池 · {{ nodes.filter((n) => n.online).length }} / {{ nodes.length }} 在线</h2>
        <button class="link" @click="ping"><RefreshCw />检查连接</button>
      </div>
      <p>
        {{ stamp || '探测中' }} · 每 15 秒检查一次。{{
          nodes[0]?.local ? '演示模式，两个进程共享本机资源。' : 'SSH 节点使用各自的本地 Mock。'
        }}
      </p>
      <p v-if="stamp && !nodes.length" class="error">
        节点不可用，请检查 TF_LOAD_HOSTS 和执行器环境。
      </p>
      <details v-for="node in nodes" :key="node.name" class="peer">
        <summary>
          {{ node.name }} · {{ node.online ? '在线' : '离线' }} · 探测 {{ node.elapsed }} ms
          <span v-if="node.host">
            · {{ node.host.cores }} 核 · {{ node.host.memory_limit || node.host.ram }} GiB</span
          >
        </summary>
        <Machine v-if="node.host" :host="node.host" />
      </details>
    </section>
    <section class="card">
      <h2>负载计划</h2>
      <p v-if="!plans.length">点击右上角「新建压测」，选择并发模式、硬件下限和验收指标。</p>
      <div v-for="t in plans" :key="t.id" class="plan">
        <button @click="$emit('edit', t)">{{ t.name }}</button
        ><span>{{ t.config.vus }} VU · {{ t.config.seconds }} s</span>
        <button
          class="link"
          :disabled="active.some((r) => r.taskId === t.id)"
          @click="$emit('launch', t.id)"
        >
          <Play />{{ active.some((r) => r.taskId === t.id) ? '执行中' : '执行' }}
        </button>
      </div>
    </section>
    <section class="card">
      <div class="row">
        <h2>压测报告</h2>
        <button class="link" v-if="primary" @click="$emit('open', primary)">详情与导出</button>
      </div>
      <p v-if="!records.length">暂无已结束的压测。执行后可对比两轮延迟、吞吐量和机器资源。</p>
      <template v-else>
        <div class="choices">
          <label
            >当前记录<select v-model="primary" @change="base = 0">
              <option v-for="r in records" :key="r.id" :value="r.id">{{ title(r) }}</option>
            </select></label
          >
          <label
            >对比基准<select v-model="base">
              <option :value="0">不对比</option>
              <option
                v-for="r in records.filter((r) => r.id !== primary)"
                :key="r.id"
                :value="r.id"
              >
                {{ title(r) }}
              </option>
            </select></label
          >
        </div>
        <p v-if="fault" class="error">{{ fault }}</p>
        <div v-if="report">
          <b>{{ report.name }}</b>
          <p v-for="e in report.errors" :key="e" class="error">{{ e }}</p>
          <LoadResult
            v-if="report.detail?.machine || report.detail?.nodes"
            :stats="report.detail"
            :baseline="compare?.series || compare?.nodes ? compare : null"
          />
          <p v-else-if="report.detail">历史版本没有机器快照，点击详情查看原报告。</p>
        </div>
      </template>
    </section>
  </div>
</template>
<style scoped>
.peer {
  padding: 12px 0;
  border-top: 1px solid #e3eaf1;
  cursor: pointer;
  color: #236767;
  overflow-wrap: anywhere;
}
.bench {
  display: grid;
  gap: 18px;
  grid-template-columns: minmax(0, 1fr);
}
.choices {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(310px, 100%), 1fr));
  gap: 14px;
  margin: 16px 0;
}
.choices label {
  min-width: 0;
  font-size: 12px;
  color: #637289;
}
.choices select {
  width: 100%;
  display: block;
  margin-top: 6px;
  color: #1f3046;
  font-size: 14px;
}
.plan {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  margin-top: 12px;
  align-items: center;
}
.plan span {
  color: #637289;
  font-size: 13px;
  margin-left: auto;
}
.plan button:hover {
  color: var(--brand);
}
</style>
