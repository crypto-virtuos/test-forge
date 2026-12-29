import { field, json, uint, decimal, result } from './core.js'
const pair = (summary, rows) => result(summary, ['检查项', '结果'], rows, Object.fromEntries(rows))
export const web3Tools = [
  {
    id: 'token',
    name: '代币精度',
    note: '输入人类可读数量，转换为链上最小单位。超过精度时拒绝截断。',
    fields: [field('数量', '1.000000000000000001'), field('Decimals', '18')],
    run([amount, digits]) {
      const d = Number(uint(digits))
      if (d > 36 || !/^\d{1,100}(\.\d{1,36})?$/.test(amount))
        throw Error('请输入普通十进制数量，精度范围 0–36')
      const [whole, fraction = ''] = amount.split('.')
      if (fraction.length > d) throw Error('小数位超过代币精度')
      const raw = BigInt(whole + fraction.padEnd(d, '0'))
      return pair('最小单位换算', [
        ['原子数量', String(raw)],
        ['还原数量', decimal(raw, d)],
      ])
    },
  },
  {
    id: 'gas',
    name: 'Gas 费用',
    note: '使用回执的实际消耗和有效单价。只计算执行 Gas，不含额外数据费等费用。',
    fields: [
      field('gasUsed', '45000'),
      field('effectiveGasPrice · wei', '2000000000'),
      field('账本手续费 · wei', '90000000000000'),
    ],
    run([used, price, actual]) {
      const fee = uint(used) * uint(price),
        diff = uint(actual) - fee
      return pair(diff ? '手续费有差异' : '手续费一致', [
        ['应扣 wei', String(fee)],
        ['应扣 ETH', decimal(fee, 18)],
        ['实扣 − 应扣 · wei', String(diff)],
      ])
    },
  },
  {
    id: 'blocks',
    name: '充值确认',
    note: '仅用于成功且仍在规范链的交易。包含交易所在块，门槛按业务配置。',
    fields: [field('交易区块', '100'), field('当前链头', '104'), field('确认门槛', '6')],
    run(values) {
      const [block, head, min] = values.map(uint)
      if (head < block || !min) throw Error('链头不能低于交易区块，门槛必须大于 0')
      const n = head - block + 1n
      return pair(n >= min ? '达到确认门槛' : '等待更多确认', [
        ['当前确认数', String(n)],
        ['还需区块', String(n >= min ? 0n : min - n)],
        ['达标高度', String(block + min - 1n)],
      ])
    },
  },
  {
    id: 'events',
    name: '充值去重',
    note: '每批仅限同链、同资产和同一收款方的有效事件。按交易标识和日志序号去重，金额为原子单位。',
    fields: [
      field('事件列表', [
        { tx: 'T1', index: 0, amount: '90' },
        { tx: 'T1', index: 0, amount: '90' },
        { tx: 'T1', index: 1, amount: '10' },
      ]),
      field('账本实际入账总量', '190'),
    ],
    run([text, actual]) {
      const list = json(text),
        seen = new Map(),
        rows = []
      if (!Array.isArray(list) || !list.length || list.length > 1000)
        throw Error('请提供 1–1000 条事件')
      let sum = 0n
      for (const e of list) {
        if (typeof e?.tx !== 'string' || !e.tx.trim())
          throw Error('每条事件都需要 tx、index 和 amount')
        const id = e.tx.trim().toLowerCase() + ':' + uint(e.index),
          amount = uint(e.amount)
        if (seen.has(id) && seen.get(id) !== amount) throw Error('同一事件金额冲突，请检查 ' + id)
        rows.push([id, String(amount), seen.has(id) ? '重复投递' : '计入'])
        if (!seen.has(id)) sum += amount
        seen.set(id, amount)
      }
      const delta = String(uint(actual) - sum)
      return result(
        '重复 ' + (list.length - seen.size) + ' 条 · 应入 ' + sum + ' · 实入差额 ' + delta,
        ['交易 : 序号', '金额', '处理'],
        rows,
        { expected: String(sum), delta, rows },
      )
    },
  },
]
