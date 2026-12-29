<script setup>
import { watches, monitorTypes } from './watch.js'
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
const examples = {
  health: '{"status":"ok"}',
  order: '{"status":"CANCELED","filled":"3"}',
  balance: '{"frozen":"0"}',
}
const points = computed(() => (Array.isArray(cfg.value?.checkpoints) ? cfg.value.checkpoints : []))
function changePoint(i, key, value) {
  update(
    'checkpoints',
    points.value.map((point, n) => (n === i ? { ...point, [key]: value } : point)),
  )
}
function update(key, value) {
  const c = { ...cfg.value, [key]: value }
  if (
    props.kind === 'httpcheck' &&
    key === 'route' &&
    cfg.value.rules === examples[cfg.value.route]
  )
    c.rules = examples[value]
  if (key === 'mode' && value === 'manual' && !c.cases)
    c.cases = [{ title: '待补充用例', tag: '正常', steps: '', expected: '' }]
  emit('update:code', JSON.stringify(c, null, 2))
}
function updateCase(index, key, value) {
  const arr = cfg.value[props.kind].slice()
  arr[index] = { ...arr[index], [key]: value }
  emit('update:code', JSON.stringify({ [props.kind]: arr }, null, 2))
}
const alerts = [
  ['budget', '耗时上限 ms · 0 不限制', 'number'],
  ['failures', '连续失败告警门槛 · 1–20 次', 'number'],
  ['simulate', '本地故障演练 · 仅演示环境生效', 'bool'],
  ['notify', '启用 Lark 异常及恢复通知（会真实发送）', 'bool'],
]
const specs = {
  ...Object.fromEntries(
    Object.entries(watches).map(([k, v]) => [
      k,
      [
        ...(k === 'host' ? [] : [['target', '目标', ['demo', 'configured']]]),
        ...v.fields.map(([key, title]) => [key, title, 'number']),
        ...alerts.filter(([id]) => k !== 'host' || id !== 'simulate'),
      ],
    ]),
  ),
  httpcheck: [
    ['target', '目标', ['demo', 'configured']],
    ['route', '演示接口 · 外部环境忽略', ['health', 'order', 'balance']],
    ['status', '预期 HTTP 状态', 'number'],
    ['rules', '字段断言 JSON · 支持点路径'],
    ...alerts,
  ],
  inspect: [
    ['target', '目标', ['demo', 'configured']],
    ['selector', '元素选择器'],
    ['expected', '预期文案'],
    ['viewport', '视口', ['desktop', 'mobile']],
    ['screenshot', '保存失败截图 · 报告可能包含页面隐私', 'bool'],
    ...alerts,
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
  desktop: '桌面 960 × 540',
  mobile: '手机 390 × 844',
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
          :value="cfg[key] ?? type[0]"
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
          :value="cfg[key] ?? { budget: 0, failures: 1 }[key]"
          :type="type === 'number' ? 'number' : 'text'"
          step="any"
          @input="
            update(key, type === 'number' ? $event.target.valueAsNumber : $event.target.value)
          "
        />
      </label>
    </template>
    <p v-if="Object.hasOwn(monitorTypes, kind)" class="hint">
      达到门槛时通知一次，持续失败不重复提醒，恢复后再通知一次。发送失败会在下一轮相同状态下重试。修改目标或断言会重置计数。
    </p>
    <section v-if="kind === 'inspect'">
      <div v-for="(point, i) in points" :key="i" class="case">
        <label
          >检查点 {{ i + 2 }} 选择器<input
            :value="point?.selector"
            @input="changePoint(i, 'selector', $event.target.value)"
        /></label>
        <label
          >检查点 {{ i + 2 }} 文案<input
            :value="point?.expected"
            @input="changePoint(i, 'expected', $event.target.value)"
        /></label>
        <button
          class="link"
          type="button"
          @click="
            update(
              'checkpoints',
              points.filter((_, n) => n !== i),
            )
          "
        >
          移除检查点
        </button>
      </div>
      <button
        class="secondary"
        type="button"
        :disabled="points.length >= 4"
        @click="update('checkpoints', [...points, { selector: '', expected: '' }])"
      >
        添加检查点（{{ points.length + 1 }} / 5）
      </button>
    </section>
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
