import { field, json, result } from './core.js'
function report(raw) {
  const data = json(raw)
  if (
    !Array.isArray(data?.result) ||
    !data.result.length ||
    !['passed', 'failed'].includes(data.status)
  )
    throw Error('请导入已完成的 TestForge 执行详情')
  const map = new Map()
  for (const item of data.result) {
    if (!item?.name || typeof item.name !== 'string' || !Array.isArray(item.errors))
      throw Error('用例必须包含 name 和 errors')
    if (map.has(item.name)) throw Error('无法匹配重复的用例名：' + item.name)
    map.set(item.name, item.errors.length ? '失败' : '通过')
  }
  return map
}
function matrix([input]) {
  const obj = json(input)
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) throw Error('请输入参数对象')
  const entries = Object.entries(obj)
  if (!entries.length || entries.length > 12) throw Error('需要 1–12 个参数')
  let rows = [[]]
  for (const [key, values] of entries) {
    if (
      !Array.isArray(values) ||
      !values.length ||
      values.some((v) => !['string', 'number', 'boolean'].includes(typeof v))
    )
      throw Error(key + ' 需要非空的简单值数组')
    if (key.length > 80 || values.some((v) => String(v).length > 256))
      throw Error('参数名最多 80 字符，参数值最多 256 字符')
    if (rows.length * values.length > 500) throw Error('超过 500 种组合，请缩小输入范围')
    rows = rows.flatMap((row) => values.map((v) => [...row, v]))
  }
  const keys = Object.keys(obj)
  return result(
    '共 ' + rows.length + ' 种组合',
    keys,
    rows,
    rows.map((row) => Object.fromEntries(keys.map((k, i) => [k, row[i]]))),
  )
}

export const testingTools = [
  {
    id: 'reports',
    name: '回归报告对比',
    note: '导入两份执行详情 JSON。按用例名精确匹配，改名视为移除和新增。',
    fields: [
      field('上次执行', { status: 'passed', result: [{ name: '余额释放', errors: [] }] }),
      field('本次执行', {
        status: 'failed',
        result: [
          { name: '余额释放', errors: ['仍有冻结'] },
          { name: '撤单', errors: [] },
        ],
      }),
    ],
    run(args) {
      const [a, b] = args.map(report)
      const rows = Array.from(new Set([...a.keys(), ...b.keys()]), (key) => {
        const x = a.get(key),
          y = b.get(key)
        return [
          key,
          x ?? '—',
          y ?? '—',
          !x ? '新增' : !y ? '缺失' : x === y ? '不变' : x === '通过' ? '新增失败' : '已修复',
        ]
      })
      const count = (type) => rows.filter((r) => r[3] === type).length
      return result(
        '新增失败 ' +
          count('新增失败') +
          ' · 已修复 ' +
          count('已修复') +
          ' · 缺失 ' +
          count('缺失') +
          ' · 新增 ' +
          count('新增'),
        ['用例', '上次', '本次', '变化'],
        rows,
      )
    },
  },
  {
    id: 'boundary',
    name: '边界值生成',
    note: '按闭区间生成上下界、相邻值和中间值。以十进制字符串输出，保留指定精度。',
    fields: [field('最小值', '0.01'), field('最大值', '100'), field('小数位', '2')],
    run([lo, hi, digits]) {
      if (!/^\d{1,2}$/.test(digits) || Number(digits) > 18) throw Error('精度支持 0–18')
      const d = Number(digits)
      const [a, b] = [lo, hi].map((s) => {
        if (!/^-?\d{1,50}(\.\d+)?$/.test(s)) throw Error('请输入十进制上下界')
        const [integer, f = ''] = s.split('.')
        if (f.length > d) throw Error('上下界超过指定精度')
        return BigInt(integer + f.padEnd(d, '0'))
      })
      if (a > b) throw Error('下界不能高于上界')
      const values = [...new Set([a - 1n, a, a + 1n, a + (b - a) / 2n, b - 1n, b, b + 1n])].sort(
        (x, y) => Number(x - y),
      )
      const rows = values.map((v) => {
        const s = (v < 0n ? -v : v).toString().padStart(d + 1, '0')
        return [
          (v < 0n ? '-' : '') + (d ? s.slice(0, -d) + '.' + s.slice(-d) : s),
          v >= a && v <= b ? '接受' : '拒绝',
        ]
      })
      return result(rows.length + ' 个边界样本', ['输入值', '预期'], rows)
    },
  },
  {
    id: 'matrix',
    name: '组合用例',
    note: '每个参数填写候选值数组，生成全组合 JSON。最多 12 个参数、500 条记录。',
    fields: [
      field('参数维度', {
        平台: ['Web', 'Android', 'iOS'],
        身份: ['游客', '会员'],
        网络: ['正常', '弱网'],
      }),
    ],
    run: matrix,
  },
  {
    id: 'sequence',
    name: '行情序号检查',
    note: '适用逐条加一的消息。按接收顺序列出跳号、重复和回退，序号支持十进制字符串。',
    fields: [field('消息序列', [10, 11, 13, 13, 12])],
    run([text]) {
      const list = json(text)
      if (!Array.isArray(list) || list.length < 2 || list.length > 5000)
        throw Error('请输入 2–5000 个序号')
      const ids = list.map((v) => {
        if (!['number', 'string'].includes(typeof v) || !/^\d{1,60}$/.test(String(v)))
          throw Error('需要非负整数序号')
        return BigInt(v)
      })
      const rows = []
      for (let i = 1; i < ids.length; i++) {
        const delta = ids[i] - ids[i - 1]
        if (delta !== 1n)
          rows.push([
            i + 1,
            String(ids[i - 1]),
            String(ids[i]),
            delta === 0n ? '重复' : delta < 0n ? '回退' : '跳过 ' + (delta - 1n) + ' 个序号',
          ])
      }
      return result(
        ids.length + ' 条消息 · ' + rows.length + ' 处异常',
        ['位置', '前一条', '当前', '原因'],
        rows,
      )
    },
  },
  {
    id: 'latency',
    name: '延迟分位数',
    note: '输入每次请求的耗时，单位 ms。百分位按最近秩计算，等于门槛时通过。',
    fields: [field('耗时数组', [12, 14, 12.5, 20, 41, 39, 80, 126]), field('P95 上限 ms', '100')],
    run([text, threshold]) {
      const arr = json(text)
      if (!Array.isArray(arr) || !arr.length || arr.some((n) => typeof n !== 'number' || n < 0))
        throw Error('请输入非负数字数组')
      if (!/^\d+(\.\d+)?$/.test(threshold) || !Number.isFinite(+threshold))
        throw Error('请设置有效的 P95 上限')
      arr.sort((a, b) => a - b)
      const pct = (p) => arr[Math.ceil((arr.length * p) / 100) - 1]
      return result(
        (pct(95) > +threshold ? 'P95 超限' : 'P95 达标') +
          ' · ' +
          arr.length +
          ' 个样本' +
          (arr.length < 100 ? ' · 样本较少，请谨慎解读 P99' : ''),
        ['指标', '耗时 ms'],
        [
          ...[50, 90, 95, 99].map((p) => ['P' + p, pct(p)]),
          ['平均', Number((arr.reduce((s, v) => s + v, 0) / arr.length).toFixed(3))],
          ['最大', arr.at(-1)],
        ],
      )
    },
  },
]
