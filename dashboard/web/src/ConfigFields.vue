<script setup>
import { computed } from 'vue'
const props = defineProps({ kind: String, code: String })
const emit = defineEmits(['update:code'])
const cfg = computed(() => {
  try {
    const c = JSON.parse(props.code)
    return c && typeof c === 'object' ? c : null
  } catch {
    return null
  }
})
function update(key, value) {
  const c = { ...cfg.value, [key]: value }
  if (key === 'mode' && value === 'manual' && !c.cases)
    c.cases = [{ title: '待补充用例', tag: '正常', steps: '', expected: '' }]
  emit('update:code', JSON.stringify(c, null, 2))
}
function updateCase(index, key, value) {
  const arr = cfg.value[props.kind].slice()
  arr[index] = { ...arr[index], [key]: value }
  emit('update:code', JSON.stringify({ [props.kind]: arr }, null, 2))
}
const specs = {
  inspect: [
    ['target', '目标', ['demo', 'configured']],
    ['selector', '元素选择器'],
    ['expected', '预期文案'],
    ['notify', '失败时发送 Lark 通知', 'bool'],
  ],
  review: [
    ['mode', '生成模式', ['rules', 'manual', 'llm']],
    ['threshold', '通过分数', 'number'],
    ['requirement', '需求说明'],
    ['assertions', '验收断言（每行一条）', 'lines'],
  ],
  app: [
    ['platform', '设备', ['Android', 'iOS']],
    ['accessibility_id', '元素标识'],
    ['expected', '预期文案'],
  ],
  visual: [
    ['baseline', '基准来源', ['demo', 'mcp']],
    ['shift', '演示偏移量 px', 'number'],
    ['max_ratio', '最大差异比例（0–1）', 'number'],
  ],
  load: [
    ['fleet', '节点池并行执行（总并发均分，默认本机双进程）', 'bool'],
    ['mode', '负载模式', ['steady', 'step', 'spike']],
    ['route', '本机只读接口', ['order', 'balance', 'health']],
    ['vus', '峰值并发（1–20 VU）', 'number'],
    ['seconds', '持续秒数（1–60）', 'number'],
    ['p95_ms', 'P95 上限 ms', 'number'],
    ['min_rps', '最低吞吐量 RPS', 'number'],
    ['max_fail_pct', '允许失败率 %', 'number'],
    ['min_cores', '执行机 · 最少可用逻辑核', 'number'],
    ['min_ram', '执行机 · 最少内存 GiB', 'number'],
    ['min_free', '执行机 · 最少空闲磁盘 GiB', 'number'],
  ],
  ws: [
    ['source', '推送来源', ['demo', 'configured']],
    ['sequence', '消息序号（逗号分隔）', 'seq'],
  ],
}
const labels = {
  steady: '恒定负载',
  step: '阶梯加压',
  spike: '突增与恢复',
  order: '订单查询',
  balance: '资产余额',
  health: '健康检查',
  demo: '本地演示',
  configured: '已配置的环境',
  rules: '离线规则',
  llm: '大模型生成与复审',
  manual: '手工用例评审',
  mcp: 'MCP 设计稿',
}
const records = computed(() =>
  Array.isArray(cfg.value?.[props.kind]) ? cfg.value[props.kind] : [],
)
</script>
<template>
  <div v-if="cfg">
    <template v-for="[key, title, type] in specs[kind]" :key="key">
      <label v-if="type === 'bool'" class="checkbox"
        ><input
          type="checkbox"
          :checked="cfg[key]"
          @change="update(key, $event.target.checked)"
        />{{ title }}</label
      >
      <label v-else
        >{{ title }}
        <select
          v-if="Array.isArray(type)"
          :value="cfg[key]"
          @change="update(key, $event.target.value)"
        >
          <option v-for="v in type" :value="v" :key="v">{{ labels[v] || v }}</option>
        </select>
        <textarea
          v-else-if="type === 'lines'"
          style="height: 86px"
          :value="Array.isArray(cfg[key]) ? cfg[key].join('\n') : ''"
          @input="update(key, $event.target.value.split('\n'))"
        ></textarea>
        <input
          v-else-if="type === 'seq'"
          :value="cfg[key]"
          @change="update(key, $event.target.value.split(/[,，]/).map(Number))"
        />
        <input
          v-else
          :value="cfg[key]"
          :type="type === 'number' ? 'number' : 'text'"
          step="any"
          @input="
            update(key, type === 'number' ? $event.target.valueAsNumber : $event.target.value)
          "
        />
      </label>
    </template>
    <div v-for="(row, i) in records" :key="i" class="case">
      <label
        >用例 {{ i + 1
        }}<input :value="row?.name" @input="updateCase(i, 'name', $event.target.value)"
      /></label>
      <template v-if="kind === 'api'"
        ><label
          >GET 路径<input :value="row?.path" @input="updateCase(i, 'path', $event.target.value)"
        /></label>
        <label
          >状态码<input
            type="number"
            :value="row?.status"
            @input="updateCase(i, 'status', $event.target.valueAsNumber)" /></label
      ></template>
      <template v-else
        ><label
          >委托数量<input :value="row?.qty" @input="updateCase(i, 'qty', $event.target.value)"
        /></label>
        <label
          >限价<input
            :value="row?.limit"
            @input="updateCase(i, 'limit', $event.target.value)" /></label
      ></template>
    </div>
  </div>
</template>
