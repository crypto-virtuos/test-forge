<script setup>
import { ref, computed } from 'vue'
import {
  Braces,
  Layers,
  Blocks,
  Copy,
  Download,
  RefreshCw,
  Play,
  FileUp,
  ShieldCheck,
} from 'lucide-vue-next'
import { apiTools } from './tools/api.js'
import { testingTools } from './tools/testing.js'
import { web3Tools } from './tools/web3.js'
import { limit } from './tools/core.js'

const props = defineProps({ runs: Array, api: Function })
const selected = ref(['', ''])
const history = computed(() => props.runs.filter((r) => ['passed', 'failed'].includes(r.status)))
const candidates = computed(() => {
  const base = history.value.find((r) => r.id === selected.value[0])
  return history.value.filter((r) => r.kind === base?.kind && r.id !== base.id)
})
function changeSelection(i) {
  if (i === 0) selected.value[1] = ''
  invalidate()
}
const fetching = ref(false)
async function loadPair() {
  invalidate()
  const mark = version
  fetching.value = true
  try {
    const records = await Promise.all(selected.value.map((id) => props.api('runs/' + id)))
    if (mark !== version) return
    if (records[0].kind !== records[1].kind) throw Error('请对比相同类型的任务')
    values.value = records.map((r) =>
      JSON.stringify(
        {
          id: r.id,
          status: r.status,
          result: r.result.map(({ name, errors }) => ({ name, errors })),
        },
        null,
        2,
      ),
    )
    run()
  } catch (e) {
    if (mark === version) error.value = e.message
  } finally {
    fetching.value = false
  }
}
const groups = [
  ['接口与数据', Braces, apiTools],
  ['测试分析', Layers, testingTools],
  ['Web3 校验', Blocks, web3Tools],
]
const tool = ref(apiTools[0]),
  values = ref([]),
  output = ref(),
  error = ref(''),
  message = ref('')
const drafts = new Map()
let version = 0
const serialized = computed(() => JSON.stringify(output.value?.data, null, 2))
function invalidate() {
  version++
  error.value = message.value = ''
  output.value = null
}
function run() {
  invalidate()
  try {
    if (values.value.some((v) => new Blob([v]).size > limit))
      throw Error('单个输入不能超过 256 KiB')
    output.value = tool.value.run(values.value)
  } catch (e) {
    error.value = e.message
  }
}
function choose(next, reset = false) {
  selected.value = ['', '']
  if (values.value.length) drafts.set(tool.value.id, values.value)
  tool.value = next
  values.value = (!reset && drafts.get(next.id)) || next.fields.map((f) => f.value)
  run()
}
choose(tool.value)
async function readFile(event, i) {
  const file = event.target.files[0]
  if (!file) return
  event.target.value = ''
  invalidate()
  const mark = version
  if (file.size > limit) {
    error.value = '文件超过 256 KiB'
    return
  }
  try {
    const text = await file.text()
    if (mark === version) values.value[i] = text
  } catch {
    if (mark === version) error.value = '文件读取失败'
  }
}
async function copy() {
  try {
    await navigator.clipboard.writeText(serialized.value)
    message.value = '已复制'
  } catch {
    message.value = '剪贴板不可用，请下载 JSON'
  }
}
function download() {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([serialized.value], { type: 'application/json' }))
  a.download = 'testforge-' + tool.value.id + '.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
</script>
<template>
  <div class="toolbox">
    <nav class="card" aria-label="选择工具">
      <section v-for="[name, icon, tools] in groups" :key="name">
        <h3><component :is="icon" />{{ name }}</h3>
        <button v-for="t in tools" :key="t.id" :aria-pressed="tool.id === t.id" @click="choose(t)">
          {{ t.name }}
        </button>
      </section>
    </nav>
    <div class="workspace">
      <form class="card" @submit.prevent="run">
        <div class="row">
          <h2>{{ tool.name }}</h2>
          <button type="button" class="link" @click="choose(tool, true)">
            <RefreshCw />恢复示例
          </button>
        </div>
        <p>{{ tool.note }}</p>
        <div v-if="tool.id === 'reports'" class="picker">
          <select
            v-for="(label, i) in ['历史基准', '历史当前']"
            :key="label"
            v-model="selected[i]"
            :aria-label="label"
            :disabled="i === 1 && !selected[0]"
            @change="changeSelection(i)"
          >
            <option disabled value="">{{ label }}</option>
            <option v-for="r in i === 0 ? history : candidates" :key="r.id" :value="r.id">
              #{{ r.id }} · {{ r.name }} · {{ r.status === 'passed' ? '通过' : '失败' }}
            </option>
          </select>
          <button
            type="button"
            class="secondary"
            :disabled="fetching || !selected.every(Boolean)"
            @click="loadPair"
          >
            载入并对比
          </button>
        </div>
        <div class="inputs">
          <div
            v-for="(f, i) in tool.fields"
            :key="tool.id + i"
            :class="{
              wide:
                (tool.fields.filter((a) => a.multiline).length === 1 && f.multiline) ||
                (tool.fields.length === 3 && i === 2),
            }"
          >
            <div class="row">
              <label :for="'arg-' + i">{{ f.label }}</label>
              <button
                v-if="f.multiline"
                type="button"
                class="link"
                @click="$event.currentTarget.nextElementSibling.click()"
              >
                <FileUp />导入
              </button>
              <input
                v-if="f.multiline"
                type="file"
                hidden
                accept=".json,application/json"
                @change="readFile($event, i)"
              />
            </div>
            <textarea
              v-if="f.multiline"
              :id="'arg-' + i"
              spellcheck="false"
              v-model="values[i]"
              @input="invalidate"
            />
            <input
              v-else
              :id="'arg-' + i"
              v-model="values[i]"
              autocomplete="off"
              @input="invalidate"
            />
          </div>
        </div>
        <div class="row actions">
          <span><ShieldCheck />仅本页处理 · 离开清空</span
          ><button class="primary"><Play />运行工具</button>
        </div>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
      </form>
      <section v-if="output" class="card answer" aria-live="polite">
        <div class="row actions">
          <h2>{{ output.summary }}</h2>
          <div class="buttons">
            <button class="link" @click="copy"><Copy />复制</button
            ><button class="link" @click="download"><Download />下载 JSON</button>
          </div>
        </div>
        <p v-if="message">{{ message }}</p>
        <div v-if="output.columns.length && output.rows.length" class="grid">
          <table>
            <thead>
              <tr>
                <th v-for="(key, i) in output.columns" :key="i">{{ key }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, i) in output.rows.slice(0, 100)" :key="i">
                <td v-for="(v, j) in row" :key="j">
                  {{ String(v).slice(0, 500) }}{{ String(v).length > 500 ? '…' : '' }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <pre v-else-if="!output.columns.length">{{ serialized }}</pre>
        <p v-if="output.rows.length">预览最多 100 行，每格 500 字符。下载包含完整结果。</p>
      </section>
    </div>
  </div>
</template>
<style scoped>
.picker {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 14px;
}
.picker select {
  flex: 1 1 160px;
  max-width: 100%;
}
.toolbox {
  display: grid;
  grid-template-columns: 192px minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}
nav.card {
  padding: 16px 12px;
}
nav section + section {
  border-top: 1px solid var(--line);
  padding-top: 15px;
  margin-top: 12px;
}
h3,
.actions span,
.buttons {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--muted);
}
h3 {
  margin: 0 10px 7px;
}
nav button {
  width: 100%;
  padding: 9px 12px;
  justify-content: flex-start;
  border-radius: 7px;
}
nav button:hover {
  background: #f3f7fa;
}
nav button[aria-pressed='true'] {
  background: #def6ef;
  color: #006856;
  font-weight: 650;
}
.workspace {
  display: grid;
  gap: 16px;
  grid-template-columns: minmax(0, 1fr);
}
.inputs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin: 18px 0;
}
.wide {
  grid-column: 1/-1;
}
.inputs label {
  margin: 0;
}
input[hidden] {
  display: none;
}
textarea {
  height: 210px;
  background: #f7f9fc;
}
.actions {
  flex-wrap: wrap;
  gap: 10px;
}
.buttons {
  gap: 16px;
}
.answer h2 {
  color: var(--brand);
}
.grid,
pre {
  overflow: auto;
  max-height: 400px;
  margin-top: 16px;
}
.grid table {
  width: 100%;
  min-width: 0;
}
.grid td,
.grid th {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  min-width: 85px;
  padding: 10px;
  font-size: 13px;
}
@media (max-width: 960px) {
  .toolbox {
    grid-template-columns: minmax(0, 1fr);
  }
  nav.card {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  nav section {
    display: contents;
  }
  nav section + section {
    margin: 0;
    padding: 0;
  }
  nav button {
    width: auto;
    padding: 6px 9px;
    background: #f5f7fb;
    font-size: 13px;
  }
  h3 {
    display: none;
  }
}
@media (max-width: 620px) {
  .inputs {
    grid-template-columns: minmax(0, 1fr);
  }
  textarea {
    height: 138px;
  }
  .actions span {
    font-size: 12px;
  }
}
</style>
