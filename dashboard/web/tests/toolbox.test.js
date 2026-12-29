import test from 'node:test'
import assert from 'node:assert/strict'
import { apiTools } from '../src/tools/api.js'
import { testingTools } from '../src/tools/testing.js'
import { web3Tools } from '../src/tools/web3.js'
const all = [...apiTools, ...testingTools, ...web3Tools]
const run = (id, ...args) => all.find((t) => t.id === id).run(args)
for (const t of all)
  test(t.id + ' sample', () => assert.ok(JSON.stringify(t.run(t.fields.map((f) => f.value)).data)))
test('JSON pointers, null, ignored paths, and inherited names', () => {
  const a = '{"a/b":null,"k":1,"toString":"v"}',
    b = '{"k":2}'
  assert.deepEqual(
    run('diff', a, b, '/k').rows.map((r) => r[0]),
    ['/a~1b', '/toString'],
  )
  assert.equal(run('shape', '[1]', '[2]', '').rows.length, 0)
  assert.equal(run('shape', '[1]', '["1"]', '').rows.length, 1)
  assert.throws(() => run('diff', '{}', '[9007199254740993]', ''))
})
test('redacts nested keys only', () =>
  assert.deepEqual(run('mask', '[{"TOKEN":"x","text":1}]', 'token').data, [
    { TOKEN: '***', text: 1 },
  ]))
test('reports distinguish missing and fixed', () => {
  const a = JSON.stringify({
    status: 'failed',
    result: [
      { name: 'a', errors: ['x'] },
      { name: 'b', errors: [] },
    ],
  })
  const b = JSON.stringify({ status: 'passed', result: [{ name: 'a', errors: [] }] })
  assert.deepEqual(
    run('reports', a, b).rows.map((r) => r[3]),
    ['已修复', '缺失'],
  )
  assert.throws(() => run('reports', a, a.replace('"b"', '"a"')))
})
test('decimal boundaries and product limits', () => {
  assert.deepEqual(run('boundary', '0', '0', '2').rows, [
    ['-0.01', '拒绝'],
    ['0.00', '接受'],
    ['0.01', '拒绝'],
  ])
  assert.throws(() => run('matrix', JSON.stringify({ x: Array(501).fill(0) })))
  assert.equal(run('matrix', '{"a":[1,2],"b":[false,true]}').rows.length, 4)
})
test('sequence and nearest rank', () => {
  assert.equal(run('sequence', '[1,3,3,2]').rows.length, 3)
  assert.equal(run('latency', JSON.stringify([...Array(19).fill(10), 900]), '10').rows[2][1], 10)
  assert.throws(() => run('latency', '[]', '10'))
})
test('exact token and gas math', () => {
  assert.equal(run('token', '1.000000000000000001', '18').rows[0][1], '1000000000000000001')
  assert.throws(() => run('token', '0.001', '2'))
  assert.equal(run('gas', '21000', '1000000000000', '21000000000000001').rows[2][1], '1')
})
test('block threshold and event conflicts', () => {
  assert.equal(run('blocks', '100', '105', '6').rows[1][1], '0')
  assert.throws(() => run('blocks', '100', '99', '1'))
  const events = [
    { tx: 't', index: 1, amount: '8' },
    { tx: 't', index: 2, amount: '10' },
  ]
  assert.equal(run('events', JSON.stringify([...events, events[0]]), '18').data.delta, '0')
  events[1].index = 1
  assert.throws(() => run('events', JSON.stringify(events), '18'))
})
