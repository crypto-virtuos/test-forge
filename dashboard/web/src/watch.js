export const watches = {
  chain: {
    name: '链上巡检',
    desc: 'EVM 链 ID、区块高度、数据年龄',
    tip: '外部使用 TF_CHAIN_RPC。仅查询 eth_chainId 和最新区块。',
    steps: [
      '使用本地演示，预期链 ID 填 1。',
      '改为 137 后应提示链 ID 与预期不符。',
      '恢复为 1，检查高度和区块时间。',
    ],
    fields: [
      ['chain_id', '预期链 ID', 1, Number.MAX_SAFE_INTEGER],
      ['age', '区块年龄上限（秒）', 1, 86400],
    ],
  },
  book: {
    name: '行情巡检',
    desc: '盘口顺序、倒挂、价差与时效',
    tip: '外部使用 TF_BOOK_URL。按中间价计算价差，1 bp 等于 0.01%。',
    steps: [
      '用演示盘口和 50 bp 上限执行。',
      '把价差上限改为 10 bp，应出现价差超限。',
      '恢复为 50，查看买一、卖一与数据年龄。',
    ],
    fields: [
      ['spread', '价差上限（bp）', 0, 10000],
      ['age', '盘口年龄上限（秒）', 1, 86400],
    ],
  },
  ledger: {
    name: '账务巡检',
    desc: '已结束买单、手续费与冻结余额',
    tip: '外部使用 TF_LEDGER_URL。按基础币扣手续费的限价买单快照核对，不提交交易。',
    steps: [
      '执行内置样例，检查订单总数。',
      '外部快照需带 Unix 秒时间戳和 spot 数组。',
      '根据异常序号定位原始订单，核对成交和余额。',
    ],
    fields: [['age', '快照年龄上限（秒）', 1, 86400]],
  },
  host: {
    name: '资源巡检',
    desc: 'CPU、内存与工作卷占用',
    tip: '直接采集执行机可见资源，包含其他进程，容器可能看到宿主机 CPU。',
    steps: [
      '关闭外发后执行，查看三个使用率。',
      '把工作卷占用上限设为 0，验证超限提醒。',
      '将阈值恢复到适合当前机器的值。',
    ],
    fields: [
      ['cpu', 'CPU 上限（%）', 0, 100],
      ['ram', '内存上限（%）', 0, 100],
      ['disk', '工作卷上限（%）', 0, 100],
    ],
  },
}
export const monitorTypes = {
  inspect: '页面巡检',
  httpcheck: '接口巡检',
  ...Object.fromEntries(Object.entries(watches).map(([k, v]) => [k, v.name])),
}
