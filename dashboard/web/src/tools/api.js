import { json, field, result } from './core.js'

function kind(v) {
  return v === null ? 'null' : Array.isArray(v) ? 'array' : typeof v
}
function pointer(key) {
  return key.replaceAll('~', '~0').replaceAll('/', '~1')
}
function compare([before, after, ignored], schema) {
  const skip = new Set(
    ignored
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  )
  const rows = []
  function visit(a, b, path) {
    if (path.length > 1024) throw Error('字段路径过长，请拆分样本')
    if (skip.has(path)) return
    const issue = (type, x = a, y = b) => {
      if (rows.length >= 1500) throw Error('差异超过 1500 处，请拆分样本')
      rows.push([path || '(根)', type, JSON.stringify(x) ?? '—', JSON.stringify(y) ?? '—'])
    }
    if (a === undefined) return issue('新增')
    if (b === undefined) return issue('缺失')
    if (kind(a) !== kind(b)) return issue('类型变化', kind(a), kind(b))
    if (a !== null && typeof a === 'object') {
      const keys = new Set([...Object.keys(a), ...Object.keys(b)])
      for (const key of keys)
        visit(
          Object.hasOwn(a, key) ? a[key] : undefined,
          Object.hasOwn(b, key) ? b[key] : undefined,
          path + '/' + pointer(key),
        )
    } else if (!schema && a !== b) issue('值变化')
  }
  visit(json(before), json(after), '')
  const changes = rows.map(([path, type, expected, actual]) => ({ path, type, expected, actual }))
  return result(
    rows.length ? '发现 ' + rows.length + ' 处差异' : '未发现差异',
    ['路径', '变化', '基准', '当前'],
    rows,
    changes,
  )
}
const fields = () => [
  field('基准 JSON', { id: 'A1', orders: [{ qty: '3', status: 'open' }], time: 1 }),
  field('当前 JSON', { id: 'A1', orders: [{ qty: 3, status: 'closed' }], time: 2 }),
  field('忽略路径 · 逗号分隔', '/time'),
]
export const apiTools = [
  {
    id: 'diff',
    name: 'JSON 差异',
    note: '按字段和数组下标对比。忽略路径用 JSON Pointer，例如 /orders/0/status。',
    fields: fields(),
    run: (args) => compare(args, false),
  },
  {
    id: 'shape',
    name: '契约对照',
    note: '以样例为基准，检查新增、缺失和类型变化。数组逐下标检查，忽略同类型值变化。',
    fields: fields(),
    run: (args) => compare(args, true),
  },
  {
    id: 'mask',
    name: '字段脱敏',
    note: '递归替换匹配的键，忽略大小写。不检查自由文本和未列出的字段，分享前请复核。',
    fields: [
      field('待处理 JSON', {
        users: [{ id: 1, email: 'demo@example.invalid', phone: 'demo' }],
        token: 'sample',
      }),
      field(
        '遮盖字段 · 逗号分隔',
        'email,phone,mobile,password,token,authorization,access_token,refresh_token,cookie,secret,api_key,privateKey,seed,mnemonic',
      ),
    ],
    run([text, keys]) {
      const names = new Set(
        keys
          .toLowerCase()
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
      )
      if (!names.size) throw Error('至少填写一个字段')
      let count = 0
      const data = JSON.parse(
        JSON.stringify(json(text), (k, v) => {
          if (names.has(k.toLowerCase())) {
            count++
            return '***'
          }
          return v
        }),
      )
      return result('已遮盖 ' + count + ' 个字段', [], [], data)
    },
  },
]
