import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { apiTools } from '../src/tools/api.js'
import { testingTools } from '../src/tools/testing.js'
import { web3Tools } from '../src/tools/web3.js'

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8')
const guide = read('../../../docs/features.md')
const templates = JSON.parse(read('../../templates.json'))
const tools = [...apiTools, ...testingTools, ...web3Tools]

for (const [name, items] of [['任务模板', templates], ['本地工具', tools]]) {
  test('功能手册覆盖全部' + name, () => {
    assert.ok(guide.includes('## ' + items.length + ' 个' + name))
    for (const item of items) assert.ok(guide.includes('| ' + item.name + ' |'), item.name)
  })
}
