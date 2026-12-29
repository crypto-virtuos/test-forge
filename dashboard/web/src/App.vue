<script setup>
import { watches, monitorTypes } from './watch.js'
import Monitor from './Monitor.vue'
import Toolbox from './Toolbox.vue'
import Bench from './Bench.vue'
import LoadResult from './LoadResult.vue'
import ConfigFields from './ConfigFields.vue'
import { ref, computed, onMounted, onUnmounted } from 'vue'
import {
  Activity,
  Wrench,
  Gauge,
  LayoutDashboard,
  Layers,
  Clock3,
  History,
  Plus,
  Play,
  RefreshCw,
  ChevronRight,
  X,
  Search,
  Database,
  CheckCircle2,
  AlertCircle,
  CalendarClock,
  Pencil,
  Trash2,
  Menu,
  ArrowRight,
  Copy,
  Download,
  PanelLeft,
} from 'lucide-vue-next'

const nav = [
  ['质量概览', LayoutDashboard],
  ['测试任务', Layers],
  ['定时计划', Clock3],
  ['执行记录', History],
  ['性能实验室', Gauge],
  ['测试工具箱', Wrench],
  ['巡检中心', Activity],
]
const kinds = {
  api: '接口回归',
  spot: '资金对账',
  ...monitorTypes,
  review: '用例评审',
  visual: '视觉回归',
  app: 'App 双端',
  ws: '行情推送',
  load: '性能压测',
}
const tips = {
  ...Object.fromEntries(Object.entries(watches).map(([k, v]) => [k, v.tip])),
  httpcheck:
    '演示使用本机 Mock。已配置环境仅读取服务端 TF_INSPECT_URL。断言示例 {"data.status":"ok"}。',
  api: '本地 Mock · 检查 GET 状态码和 JSON 字段',
  spot: '离线快照 · 复算限价买单、成交与解冻',
  inspect: 'demo 为内置页面，configured 使用服务端 TF_PAGE_URL。notify=true 需要 Lark 配置。',
  review: 'rules 离线检查，manual 自定义 cases，llm 调用已配置的模型。评分未达标会退回。',
  visual: 'demo 可修改 shift 模拟按钮偏移。mcp 模式需配置设计稿 PNG 与页面。',
  app: 'Android / iOS · 需 Appium 服务、设备及对应 capabilities',
  ws: 'demo 模拟 WebSocket 推送。configured 接收带 seq 字段的消息。',
  load: '本机只读 Mock · 阶梯和突增至少 2 VU、6 秒。资源要求填 0 表示不限制。',
}
const lessons = {
  ...Object.fromEntries(Object.entries(watches).map(([k, v]) => [k, v.steps])),
  httpcheck: [
    '默认健康检查预期 HTTP 200，字段 status 为 ok。',
    '开启本地故障演练，连续执行两次查看告警预览，第三次验证静默。',
    '关闭故障演练再执行一次，查看恢复预览。演练时请保持 Lark 关闭。',
  ],
  api: [
    '保留四条默认检查，点击「保存并执行」。',
    '未知订单返回 404 也应通过，因为用例预期就是 404。',
    '试将第一条预期状态码改为 201，查看失败详情，再恢复为 200。',
  ],
  spot: [
    '核对两笔成交的 ID。故障模板中两笔都是 T1。',
    '将第二笔改为 T2，保留数量和价格，执行后核对成交 3、撤销 1、冻结 0。',
    '如需保留原始记录，请先关闭编辑页，回到任务列表复制任务。',
  ],
  inspect: [
    '选本地演示，元素选择器填 #order，预期文案填 BTC/USDT。',
    '把文案改成 ETH/USDT，关闭外发，查看失败报告中的通知预览。',
    '恢复原文案。试用定时巡检结束后把周期改回 0。',
  ],
  review: [
    '先用离线规则生成候选，查看每条用例的步骤和预期。',
    '切换手工模式，补齐正常、异常与权限场景，把验收断言写入预期。',
    '评分检查文本覆盖，仍需人工确认业务逻辑。',
  ],
  visual: [
    '先将偏移设为 0，阈值设为 0.005，运行基线。',
    '再将偏移改成 40，查看差异标记。0.005 表示允许 0.5% 的像素变化。',
    '恢复偏移为 0 后复测。外部基准需要同尺寸 PNG 和授权页面。',
  ],
  app: [
    '先启动 Appium，确认设备在线，服务端已配置目标应用。',
    '使用应用中真实的无障碍标识和预期文本。模板值仅为示例。',
    '失败时依次检查会话、元素是否可见、文本是否包含预期值。',
  ],
  ws: [
    '本地演示填 101,102,103,104，执行后查看接收序列。',
    '改为 101,102,104，确认报告标记从 102 到 104 的跳号。',
    '补回 103 再执行。外部模式只按输入长度决定接收条数。',
  ],
  load: [
    '先选恒定负载、3 VU、15 秒，使用订单查询，保持节点池关闭。',
    '记录 RPS、失败率和 P95，再选阶梯模式、8 VU、30 秒。',
    '进入性能实验室选择对比基准。并行模式按节点均分峰值，每节点阶梯或突增至少 2 VU。',
  ],
}
const statuses = {
  passed: '通过',
  failed: '失败',
  running: '执行中',
  queued: '排队中',
  error: '中断',
}
const sources = { timer: '定时', demo: '演示', manual: '手动', retry: '重跑' }
const page = ref(0),
  query = ref(''),
  filter = ref(''),
  menu = ref(false),
  mini = ref(false)
const db = ref({ tasks: [], runs: [], templates: [], driver: '' }),
  fault = ref(''),
  notice = ref(''),
  loading = ref(false)
const editing = ref(null),
  code = ref(''),
  detail = ref(null),
  problem = ref(''),
  saving = ref(false),
  pick = ref(0)
let timer,
  hide,
  pending = false
const tasks = computed(() => db.value.tasks),
  runs = computed(() => db.value.runs)
const planned = computed(() => tasks.value.filter((t) => t.every))
const done = computed(() => runs.value.filter((r) => !['running', 'queued'].includes(r.status)))
const ok = computed(() => done.value.filter((r) => r.status === 'passed').length)
const rate = computed(() =>
  done.value.length ? +((100 * ok.value) / done.value.length).toFixed(1) : 0,
)
const recent = computed(() => done.value.slice(0, 12).reverse())
const maxCount = computed(() => Math.max(2, ...recent.value.map((r) => r.total)))
const metrics = computed(() => [
  ['测试任务', tasks.value.length, '项', Layers, 'purple', 1],
  ['定时计划', planned.value.length, '项', CalendarClock, 'sky', 2],
  ['已完成执行', done.value.length, '次', CheckCircle2, 'mint', 3],
  ['异常执行', done.value.length - ok.value, '次', AlertCircle, 'red', 3],
])
const isTask = computed(() => page.value === 1 || page.value === 2)
const list = computed(() => {
  let rows = page.value === 1 ? tasks.value : page.value === 2 ? planned.value : runs.value
  return rows
    .filter(
      (t) =>
        (t.name + ' ' + kinds[t.kind] + ' #' + t.id)
          .toLowerCase()
          .includes(query.value.trim().toLowerCase()) &&
        (!filter.value ||
          (isTask.value
            ? t.kind === filter.value
            : filter.value === 'bad'
              ? ['failed', 'error'].includes(t.status)
              : t.status === filter.value)),
    )
    .slice(0, page.value === 0 ? 6 : Infinity)
})
const fmt = (t) =>
  new Date(t * 1000).toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
const period = (t) =>
  t % 3600 === 0 ? t / 3600 + ' 小时' : t % 60 === 0 ? t / 60 + ' 分钟' : t + ' 秒'
const duration = (t) => (t >= 1000 ? (t / 1000).toFixed(2) + ' s' : t + ' ms')
const busy = (t) =>
  runs.value.some((r) => r.taskId === t.id && ['running', 'queued'].includes(r.status))
function go(i, bad = false) {
  page.value = i
  query.value = ''
  filter.value = bad ? 'bad' : ''
  menu.value = false
}
function toast(msg) {
  notice.value = msg
  clearTimeout(hide)
  hide = setTimeout(() => (notice.value = ''), 3500)
}
async function api(path, method = 'GET', data) {
  const res = await fetch('/api/' + path, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-TestForge': '1' },
    body: JSON.stringify(data),
  })
  if (res.status === 204) return
  const json = await res.json()
  if (!res.ok) throw Error(json.error || '请求失败')
  return json
}
async function refresh() {
  if (pending) return
  pending = true
  try {
    db.value = await api('overview')
    const selected = detail.value
    if (selected && !selected.result) {
      const next = await api('runs/' + selected.id)
      if (detail.value === selected) detail.value = next
    }
    fault.value = ''
  } catch (e) {
    fault.value = '无法连接服务，请检查后端进程'
  } finally {
    pending = false
  }
}
function createMonitor(kind) {
  const item = db.value.templates.find((t) => t.kind === kind)
  if (!item) return toast('请更新并重启服务')
  edit({ ...item, id: 0, every: 0 })
}
function newTask() {
  if (page.value !== 4) return edit()
  const item = db.value.templates.find((t) => t.kind === 'load')
  edit({ ...item, id: 0, every: 0 })
}
function edit(t) {
  const item = t || { ...db.value.templates[0], id: 0, every: 0 }
  if (!item.config) return
  editing.value = { ...item }
  code.value = JSON.stringify(item.config, null, 2)
  problem.value = ''
  pick.value = db.value.templates.findIndex((v) => v.name === item.name && v.kind === item.kind)
}
function template() {
  const t = db.value.templates[pick.value]
  Object.assign(editing.value, { kind: t.kind, name: t.name })
  code.value = JSON.stringify(t.config, null, 2)
}
async function save(start) {
  if (saving.value) return
  saving.value = true
  try {
    const t = editing.value
    const config = JSON.parse(code.value)
    if (
      !t.name.trim() ||
      !Number.isInteger(t.every) ||
      (t.every !== 0 && (t.every < 10 || t.every > 604800))
    )
      throw Error('请填写名称和有效调度周期')
    if (
      ['api', 'spot'].includes(t.kind) &&
      (!Array.isArray(config[t.kind]) || !config[t.kind].length)
    )
      throw Error('至少需要一条用例')
    if (Object.hasOwn(monitorTypes, t.kind)) {
      const { failures = 1, budget = 0 } = config
      if (
        !Number.isInteger(failures) ||
        failures < 1 ||
        failures > 20 ||
        !Number.isInteger(budget) ||
        budget < 0 ||
        budget > 60000
      )
        throw Error('告警门槛为 1–20 次，耗时上限为 0–60000 ms，均需整数')
      if (watches[t.kind]) {
        for (const [key, label, min, max] of watches[t.kind].fields) {
          if (!Number.isInteger(config[key]) || config[key] < min || config[key] > max)
            throw Error(label + ' 需为 ' + min + '–' + max + ' 的整数')
        }
      } else if (t.kind === 'inspect') {
        if (
          !Array.isArray(config.checkpoints ?? []) ||
          (config.checkpoints?.length ?? 0) > 4 ||
          [config, ...(config.checkpoints ?? [])].some(
            (p) => !p?.selector?.trim() || typeof p.expected !== 'string',
          )
        )
          throw Error('请填写检查点选择器，文案可留空')
      } else {
        if (!Number.isInteger(config.status) || config.status < 100 || config.status > 599)
          throw Error('HTTP 状态码应为 100–599')
        const rules = JSON.parse(config.rules)
        if (
          !rules ||
          typeof rules !== 'object' ||
          Array.isArray(rules) ||
          Object.keys(rules).length > 20 ||
          Object.entries(rules).some(
            ([k, v]) => !k || k.length > 80 || (v !== null && typeof v === 'object'),
          )
        )
          throw Error('断言需为 JSON 对象，最多 20 个字段，值为简单类型')
      }
    }
    if (t.kind === 'load') {
      if (
        !Number.isInteger(config.vus) ||
        config.vus < 1 ||
        config.vus > 20 ||
        !Number.isInteger(config.seconds) ||
        config.seconds < 1 ||
        config.seconds > 60
      )
        throw Error('并发 1–20 VU，持续 1–60 秒，均需整数')
      if (['step', 'spike'].includes(config.mode) && (config.seconds < 6 || config.vus < 2))
        throw Error('阶梯或突增至少 2 VU、6 秒')
    }
    const result = await api('tasks', 'POST', { ...t, config })
    editing.value = null
    if (page.value !== 6) go(1)
    if (start) await launch(result.id)
    else toast('任务已保存')
    await refresh()
  } catch (e) {
    problem.value = e.message
  } finally {
    saving.value = false
  }
}
async function openRun(id) {
  try {
    detail.value = await api('runs/' + id)
  } catch (e) {
    toast(e.message)
  }
}
async function launch(id, retry = false) {
  try {
    const res = await api(retry ? 'runs/' + id + '/retry' : 'tasks/' + id + '/run', 'POST')
    await openRun(res.id)
    await refresh()
  } catch (e) {
    toast(e.message)
  }
}
async function remove(t) {
  if (!confirm('删除任务「' + t.name + '」？历史执行记录将保留。')) return
  try {
    await api('tasks/' + t.id, 'DELETE')
    await refresh()
    toast('任务已删除')
  } catch (e) {
    toast(e.message)
  }
}
async function reload() {
  loading.value = true
  await refresh()
  setTimeout(() => (loading.value = false), 450)
}
function download() {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(detail.value, null, 2)], { type: 'application/json' }),
  )
  a.download = 'testforge-' + detail.value.id + '.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
function closeDrawer() {
  editing.value = null
  detail.value = null
}
function esc(e) {
  if (e.key === 'Escape') {
    menu.value = false
    editing.value = null
    detail.value = null
  }
}
onMounted(() => {
  refresh()
  timer = setInterval(refresh, 1800)
  window.addEventListener('keydown', esc)
})
onUnmounted(() => {
  clearInterval(timer)
  clearTimeout(hide)
  window.removeEventListener('keydown', esc)
})
</script>
<template>
  <div class="layout" :class="{ mini }">
    <div v-if="menu" class="overlay mobile" @click="menu = false"></div>
    <aside :class="{ show: menu }">
      <div class="brand">
        <svg viewBox="0 0 32 32" width="31" fill="currentColor">
          <path d="M2 3H31L26 10H2M2 14H23L18 21H2M2 25H15L10 31H2" /></svg
        ><span>TestForge</span>
      </div>
      <label>工作空间</label>
      <button
        v-for="([label, icon], i) in nav"
        :key="label"
        :title="label"
        :class="{ active: page === i }"
        @click="go(i)"
      >
        <component :is="icon" /><span>{{ label }}</span
        ><small v-if="i === 2 && planned.length">{{ planned.length }}</small>
      </button>
      <div class="asideEnd">
        <Database /><span
          >{{ db.driver === 'mysql' ? 'MySQL' : 'SQLite' }}<small>单机工作空间</small></span
        >
      </div>
    </aside>
    <div class="work">
      <header>
        <button class="mobile icon" aria-label="菜单" @click="menu = true"><Menu /></button
        ><button class="desktop icon" aria-label="收起导航" @click="mini = !mini">
          <PanelLeft />
        </button>
        <span>TestForge</span><ChevronRight /><b>{{ nav[page][0] }}</b
        ><i class="spacer"></i>
        <span class="online" :class="{ offline: fault }">{{ fault ? '离线' : '服务在线' }}</span
        ><button aria-label="刷新" class="icon" @click="reload">
          <RefreshCw :class="{ spin: loading }" />
        </button>
      </header>
      <main>
        <div v-if="fault" class="error">{{ fault }}</div>
        <div class="heading">
          <div>
            <h1>{{ nav[page][0] }}</h1>
            <p>
              {{
                [
                  '最近 100 条执行记录 · 每 2 秒自动更新',
                  '管理用例配置，按任务执行或创建定时计划',
                  '仅展示已启用周期的任务，周期设为 0 可关闭调度',
                  '最近 100 条 · 点击记录查看断言和执行快照',
                  '本地只读压测 · 执行机与 Mock 服务共享资源',
                  '12 个工具 · 输入不上传，支持导入及导出 JSON',
                  '页面、接口、链上、行情、账务与资源 · 定时执行和恢复通知',
                ][page]
              }}
            </p>
          </div>
          <button v-if="page < 5" class="primary" :disabled="!db.templates.length" @click="newTask">
            <Plus />{{ page === 4 ? '新建压测' : '新建任务' }}
          </button>
        </div>
        <template v-if="page === 0">
          <div class="metrics">
            <button
              v-for="[label, n, unit, icon, tone, to] in metrics"
              :key="label"
              class="card metric"
              @click="go(to, tone === 'red')"
            >
              <div>
                <span>{{ label }}</span
                ><strong
                  >{{ n }} <small>{{ unit }}</small></strong
                >
              </div>
              <div class="tile" :class="tone"><component :is="icon" /></div>
            </button>
          </div>
          <div class="charts">
            <section class="card">
              <div class="row">
                <h2>用例执行趋势</h2>
                <div class="legend"><em></em>通过<em class="bad"></em>失败</div>
              </div>
              <div v-if="recent.length" class="plot">
                <div class="gridlines">
                  <span v-for="v in [maxCount, maxCount / 2, 0]" :key="v">{{ v }}</span>
                </div>
                <button
                  v-for="r in recent"
                  :key="r.id"
                  :title="r.name + ' · ' + r.passed + '/' + r.total"
                  @click="openRun(r.id)"
                >
                  <i
                    class="bad"
                    :style="{ height: (100 * (r.total - r.passed)) / maxCount + '%' }"
                  ></i
                  ><i :style="{ height: (100 * r.passed) / maxCount + '%' }"></i
                  ><small>#{{ r.id }}</small>
                </button>
              </div>
              <p class="empty" v-else>跑一次任务后，这里会按执行编号展示通过与失败用例数。</p>
            </section>
            <section class="card">
              <h2>执行通过率</h2>
              <div class="ringBox">
                <div
                  class="ring"
                  :style="{ '--rate': rate + '%', '--rest': done.length ? '#fa856e' : '#e9edf2' }"
                >
                  <div>
                    <strong>{{ done.length ? rate + '%' : '—' }}</strong
                    ><small>按执行次数</small>
                  </div>
                </div>
                <div class="counts">
                  <div>
                    <em></em>通过 <b>{{ ok }}</b>
                  </div>
                  <div>
                    <em class="bad"></em>异常 <b>{{ done.length - ok }}</b>
                  </div>
                </div>
              </div>
            </section>
          </div>
        </template>
        <Bench
          v-if="page === 4"
          :runs="runs"
          :tasks="tasks"
          :api="api"
          @edit="edit"
          @open="openRun"
          @launch="launch"
        />
        <Monitor
          v-else-if="page === 6"
          :tasks="tasks"
          :runs="runs"
          @create="createMonitor"
          @open="openRun"
          @edit="edit"
          @launch="launch"
        />
        <Toolbox v-else-if="page === 5" :runs="runs" :api="api" />
        <section v-else class="card table">
          <div class="row">
            <h2>{{ page === 0 ? '最近执行' : nav[page][0] + ' · ' + list.length }}</h2>
            <button class="link" v-if="page === 0" @click="go(3)">全部记录 <ArrowRight /></button>
            <div v-else class="tools">
              <label class="input"
                ><Search /><input placeholder="搜索名称或编号" v-model="query"
              /></label>
              <select aria-label="筛选" v-model="filter">
                <option value="">全部{{ isTask ? '类型' : '状态' }}</option>
                <option v-if="!isTask" value="bad">所有异常</option>
                <option v-for="(text, key) in isTask ? kinds : statuses" :value="key" :key="key">
                  {{ text }}
                </option>
              </select>
            </div>
          </div>
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th>任务名称</th>
                  <th>类型</th>
                  <template v-if="isTask"
                    ><th>调度周期</th>
                    <th>下一次执行</th>
                    <th>操作</th></template
                  >
                  <template v-else
                    ><th>状态</th>
                    <th>通过 / 总数</th>
                    <th>耗时</th>
                    <th>触发时间</th>
                    <th>来源</th></template
                  >
                </tr>
              </thead>
              <tbody>
                <tr v-for="t in list" :key="t.id" @click="isTask ? edit(t) : openRun(t.id)">
                  <td>
                    <button class="name">
                      <code>#{{ t.id }}</code
                      >{{ t.name }}
                    </button>
                  </td>
                  <td>
                    <span class="tag">{{ kinds[t.kind] }}</span>
                  </td>
                  <template v-if="isTask"
                    ><td>{{ t.every ? period(t.every) : '手动' }}</td>
                    <td>{{ t.next ? fmt(t.next) : '—' }}</td>
                    <td @click.stop>
                      <div class="actions">
                        <button class="link" :disabled="busy(t)" @click="launch(t.id)">
                          <Play />{{ busy(t) ? '执行中' : '执行' }}
                        </button>
                        <button title="编辑任务" class="icon" @click="edit(t)"><Pencil /></button
                        ><button
                          class="icon"
                          title="复制任务"
                          @click="edit({ ...t, id: 0, name: t.name + ' 副本', every: 0 })"
                        >
                          <Copy />
                        </button>
                        <button
                          class="icon"
                          title="删除任务"
                          :disabled="busy(t)"
                          @click="remove(t)"
                        >
                          <Trash2 />
                        </button>
                      </div></td
                  ></template>
                  <template v-else
                    ><td>
                      <span class="badge" :class="t.status">{{ statuses[t.status] }}</span>
                    </td>
                    <td>{{ t.total ? t.passed + ' / ' + t.total : '—' }}</td>
                    <td>{{ t.total ? duration(t.duration) : '—' }}</td>
                    <td>{{ fmt(t.created) }}</td>
                    <td>{{ sources[t.source] }}</td></template
                  >
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="!list.length" class="empty">
            {{
              !page
                ? '暂无执行记录，创建任务后选择「保存并执行」。'
                : page === 2
                  ? '在任务编辑器中填写调度秒数即可启用。'
                  : '暂无匹配记录'
            }}
          </div>
        </section>
      </main>
    </div>
    <div class="overlay" v-if="editing || detail" @click.self="closeDrawer">
      <section class="drawer" role="dialog" aria-modal="true">
        <div class="row">
          <h2>{{ editing ? (editing.id ? '编辑任务' : '新建任务') : '执行详情 #' + detail.id }}</h2>
          <button class="icon" aria-label="关闭" @click="closeDrawer">
            <X />
          </button>
        </div>
        <form v-if="editing" @submit.prevent="save(false)">
          <label v-if="!editing.id"
            >选择模板<select v-model="pick" @change="template">
              <option v-if="pick === -1" disabled :value="-1">
                保留副本配置 · {{ kinds[editing.kind] || editing.kind }}
              </option>
              <option v-for="(t, i) in db.templates" :value="i" :key="i">{{ t.name }}</option>
            </select></label
          >
          <label>任务名称<input required maxlength="80" v-model="editing.name" /></label>
          <label
            >周期（秒） · 0 关闭，10 秒起<input
              type="number"
              required
              min="0"
              max="604800"
              v-model.number="editing.every"
          /></label>
          <p class="hint">{{ tips[editing.kind] }}</p>
          <details class="lesson">
            <summary>第一次使用？查看操作步骤与预期结果</summary>
            <ol>
              <li v-for="step in lessons[editing.kind]" :key="step">{{ step }}</li>
            </ol>
          </details>
          <ConfigFields :kind="editing.kind" v-model:code="code" />
          <details
            :open="
              editing.kind === 'spot' ||
              editing.kind === 'api' ||
              code.includes('&quot;manual&quot;')
            "
          >
            <summary>高级配置 · JSON</summary>
            <textarea spellcheck="false" required v-model="code"></textarea>
          </details>
          <p v-if="problem" class="error">{{ problem }}</p>
          <footer>
            <button class="secondary" :disabled="saving">保存</button
            ><button type="button" class="primary" :disabled="saving" @click="save(true)">
              <Play />保存并执行
            </button>
          </footer>
        </form>
        <article v-else>
          <h2>{{ detail.name }}</h2>
          <p>
            <span class="badge" :class="detail.status">{{ statuses[detail.status] }}</span>
            {{ fmt(detail.created) }} · {{ sources[detail.source] }} ·
            {{ duration(detail.duration) }}
          </p>
          <div v-if="!detail.result" class="empty">正在等待执行结果…</div>
          <div class="result" v-for="(r, i) in detail.result" :key="i">
            <b
              ><span :class="['badge', r.errors.length ? 'failed' : 'passed']">{{
                r.errors.length ? '失败' : '通过'
              }}</span>
              {{ r.name }}</b
            >
            <p class="error" v-for="e in r.errors" :key="e">{{ e }}</p>
            <template v-if="r.detail?.cases">
              <p v-for="(round, j) in r.detail.reviews" :key="j">
                第 {{ j + 1 }} 轮 · {{ round.score }} 分 ·
                {{ round.missing.length ? '待补充 ' + round.missing.join('、') : '规则项齐全' }}
              </p>
              <div v-for="(c, n) in r.detail.cases" :key="n" class="hint">
                <b>{{ c.tag }} · {{ c.title }}</b>
                <p>操作　{{ c.steps }}</p>
                <p>预期　{{ c.expected }}</p>
              </div>
            </template>
            <div v-else-if="r.detail?.notice" class="hint">
              <b>{{ r.detail.notice }}</b>
              <p v-if="r.monitor">
                连续失败 {{ r.monitor.streak }} 次 · 门槛 {{ r.detail.threshold ?? 1 }} 次 ·
                {{ r.monitor.opened ? '告警中' : '无活动告警' }}
              </p>
              <p>
                {{
                  r.detail.title || r.detail.viewport || 'HTTP ' + (r.detail.status ?? '无响应')
                }}
                · <span v-if="r.detail.checks != null">{{ r.detail.checks }} 项检查 ·</span>
                {{ r.detail.elapsed }} ms ·
                {{ r.detail.budget ? '耗时上限 ' + r.detail.budget + ' ms' : '无耗时门槛' }}
              </p>
              <div class="readouts" v-if="r.detail.metrics">
                <div v-for="(v, k) in r.detail.metrics" :key="k">
                  <small>{{ k }}</small
                  ><strong>{{ v }}</strong>
                </div>
              </div>
              <p v-if="r.detail.evidence">{{ r.detail.evidence }}</p>
            </div>
            <LoadResult v-else-if="r.detail?.machine || r.detail?.nodes" :stats="r.detail" />
            <div class="hint" v-else-if="r.detail?.requests">
              请求 {{ r.detail.requests }} 次　失败率 {{ (r.detail.failed * 100).toFixed(1) }}%　P95
              {{ r.detail.p95_ms.toFixed(2) }} ms
            </div>
            <pre v-else-if="r.detail">{{
              typeof r.detail === 'string' ? r.detail : JSON.stringify(r.detail, null, 2)
            }}</pre>
            <img
              v-if="r.image"
              :src="'data:image/jpeg;base64,' + r.image"
              :alt="r.detail?.notice ? '失败现场截图' : '视觉差异图'"
            />
          </div>
          <details>
            <summary>查看执行时的配置快照</summary>
            <pre>{{ JSON.stringify(detail.config, null, 2) }}</pre>
          </details>
          <footer>
            <button class="secondary" @click="download"><Download />导出 JSON</button
            ><button class="primary" :disabled="!detail.result" @click="launch(detail.id, true)">
              <RefreshCw />按快照重跑
            </button>
          </footer>
        </article>
      </section>
    </div>
    <div class="toast" v-if="notice">{{ notice }}</div>
  </div>
</template>
