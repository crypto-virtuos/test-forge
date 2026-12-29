<script setup>
import { watches, monitorTypes } from './watch.js'
import { Blocks, Server, BookOpen, ChartNoAxesCombined } from 'lucide-vue-next'
const icons = { chain: Blocks, host: Server, ledger: BookOpen, book: ChartNoAxesCombined }
import { computed, ref } from 'vue'
import { Play, Pencil, Activity, Globe, MonitorSmartphone, ArrowRight } from 'lucide-vue-next'
const props = defineProps({ tasks: Array, runs: Array })
defineEmits(['edit', 'open', 'launch', 'create'])
const filter = ref('all')
const stamp = (seconds) =>
  new Date(seconds * 1000).toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
const names = { failed: '异常', error: '中断', passed: '正常', idle: '暂无结果' }
const cards = computed(() =>
  props.tasks
    .filter((t) => Object.hasOwn(monitorTypes, t.kind))
    .map((task) => {
      const all = props.runs.filter((r) => r.taskId === task.id && r.kind === task.kind)
      const samples = all.filter((r) => r.source !== 'retry' && names[r.status])
      const last = samples[0]
      const passed = samples.filter((r) => r.status === 'passed').length
      return {
        task,
        last,
        samples,
        rate: samples.length ? Math.round((100 * passed) / samples.length) + '%' : '—',
        busy: all.some((r) => ['queued', 'running'].includes(r.status)),
        bad: last && last.status !== 'passed',
      }
    }),
)
const tabs = computed(() => [
  ['all', '全部任务', cards.value.length],
  ['bad', '最近异常', cards.value.filter((c) => c.bad).length],
  ['timer', '定时巡检', cards.value.filter((c) => c.task.every).length],
])
const visible = computed(() =>
  cards.value.filter(
    (c) => filter.value === 'all' || (filter.value === 'bad' ? c.bad : c.task.every),
  ),
)
</script>
<template>
  <div class="monitoring">
    <div class="launchers">
      <button @click="$emit('create', 'inspect')">
        <MonitorSmartphone /><span
          >新建页面巡检<small>桌面与手机 · 文案、布局、脚本报错</small></span
        ><ArrowRight />
      </button>
      <button @click="$emit('create', 'httpcheck')">
        <Globe /><span>新建接口巡检<small>只读 GET · HTTP 状态、字段、延迟</small></span
        ><ArrowRight />
      </button>
      <button v-for="(w, k) in watches" :key="k" @click="$emit('create', k)">
        <component :is="icons[k]" /><span
          >新建{{ w.name }}<small>{{ w.desc }}</small></span
        ><ArrowRight />
      </button>
    </div>
    <div class="filters">
      <button
        v-for="[key, name, n] in tabs"
        :key="key"
        :aria-pressed="filter === key"
        @click="filter = key"
      >
        {{ name }} {{ n }}
      </button>
    </div>
    <p>按全站最近 100 条记录统计，排除快照重跑。色块从左到右为最近 24 次结果，点击查看详情。</p>
    <div class="tiles">
      <article class="card" v-for="{ task: t, last, samples, rate, busy } in visible" :key="t.id">
        <div class="row">
          <h2>{{ t.name }}</h2>
          <span class="badge" :class="last?.status || 'queued'">{{
            names[last?.status || 'idle']
          }}</span>
        </div>
        <p>
          {{ monitorTypes[t.kind] }} ·
          {{
            t.kind === 'host'
              ? '执行机实测'
              : t.config.target === 'demo'
                ? '本地演示'
                : '已配置环境'
          }}
          · {{ t.every ? t.every + ' 秒一次' : '手动' }} · 连续
          {{ t.config.failures ?? 1 }} 次异常{{ t.config.notify ? '通知 Lark' : '预览告警' }}
        </p>
        <div class="stats">
          <div>
            通过率<strong>{{ rate }}</strong>
          </div>
          <div>
            执行次数<strong>{{ samples.length }}</strong>
          </div>
          <div>
            上次总耗时<strong>{{ last ? last.duration + ' ms' : '—' }}</strong>
          </div>
        </div>
        <div class="strip">
          <button
            v-for="r in samples.slice(0, 24).reverse()"
            :key="r.id"
            :class="r.status"
            :title="'#' + r.id + ' ' + stamp(r.created) + ' ' + names[r.status]"
            @click="$emit('open', r.id)"
          />
        </div>
        <p>
          {{ last ? '上次提交 ' + stamp(last.created) : '暂无已结束的巡检'
          }}{{ t.every ? ' · 下次 ' + stamp(t.next) : '' }}
        </p>
        <div class="buttons">
          <button class="link" @click="$emit('edit', t)"><Pencil />编辑</button>
          <button v-if="last" class="link" @click="$emit('open', last.id)">
            <Activity />上次详情
          </button>
          <button class="secondary" :disabled="busy" @click="$emit('launch', t.id)">
            <Play />{{ busy ? '处理中' : '立即巡检' }}
          </button>
        </div>
      </article>
    </div>
    <p class="card" v-if="!visible.length">当前筛选下没有巡检任务。</p>
  </div>
</template>
<style scoped>
.launchers,
.tiles {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(380px, 100%), 1fr));
  gap: 16px;
  margin: 16px 0;
}
.launchers button {
  display: flex;
  text-align: left;
  justify-content: space-between;
  background: #103047;
  color: white;
  padding: 22px;
  border-radius: 14px;
  font-size: 16px;
  font-weight: 600;
  gap: 16px;
}
.launchers button:nth-child(even) {
  background: #0a5754;
}
.launchers button:hover {
  filter: brightness(1.13);
}
.launchers span {
  flex: 1;
}
small {
  display: block;
  color: #c0dee4;
  margin-top: 5px;
  font-size: 12px;
  font-weight: 400;
}
.launchers svg {
  width: 24px;
  height: 24px;
  color: #78e8cf;
}
.filters,
.buttons {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 20px;
}
.filters button {
  border-radius: 8px;
  padding: 8px 12px;
  color: #52617a;
  background: white;
}
.filters button[aria-pressed='true'] {
  background: #deeee9;
  color: #126556;
  font-weight: 600;
}
.stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  color: var(--muted);
  font-size: 12px;
  margin: 20px 0 14px;
}
strong {
  display: block;
  color: #132d43;
  font-size: 20px;
}
.strip {
  display: grid;
  grid-template-columns: repeat(24, 1fr);
  gap: 3px;
  min-height: 28px;
  background: #f3f6f9;
  border-radius: 4px;
}
.strip button {
  background: #df6753;
  border-radius: 3px;
}
.strip .passed {
  background: #13ad94;
}
.strip .error {
  background: #e19d45;
  padding: 0;
  margin: 0;
}
.strip button:hover {
  outline: 2px solid #1a3659;
}
.buttons .secondary {
  margin-left: auto;
}
h2 {
  overflow-wrap: anywhere;
}
.row {
  gap: 12px;
}
</style>
