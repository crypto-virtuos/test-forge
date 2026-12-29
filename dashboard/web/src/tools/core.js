export const limit = 256 * 1024
export function json(text) {
  if (text.length > limit) throw Error('请使用 256 KiB 以内的样本')
  let data
  try {
    data = JSON.parse(text)
  } catch {
    throw Error('JSON 格式错误，请检查双引号、逗号和括号')
  }
  function inspect(v, depth) {
    if (depth > 40) throw Error('最多支持 40 层嵌套')
    if (typeof v === 'number' && (!Number.isFinite(v) || Math.abs(v) > Number.MAX_SAFE_INTEGER))
      throw Error('大数请使用带双引号的十进制字符串')
    if (v && typeof v === 'object') Object.values(v).forEach((item) => inspect(item, depth + 1))
  }
  inspect(data, 0)
  return data
}

export function uint(raw) {
  if (!['string', 'number'].includes(typeof raw) || !/^\d{1,100}$/.test(String(raw)))
    throw Error('请输入非负整数，大数请用十进制字符串')
  return BigInt(raw)
}

export function decimal(n, precision) {
  const digits = n.toString().padStart(precision + 1, '0')
  if (!precision) return digits
  return (digits.slice(0, -precision) + '.' + digits.slice(-precision)).replace(/\.?0+$/, '')
}

export function field(label, value) {
  const multiline = typeof value !== 'string'
  return { label, multiline, value: multiline ? JSON.stringify(value, null, 2) : value }
}

export function result(summary, columns, rows, data = rows) {
  return { summary, columns, rows, data }
}
