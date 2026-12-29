import http from 'k6/http'
import { sleep } from 'k6'

const plan = JSON.parse(__ENV.PLAN)
export const options = {
  summaryTrendStats: ['avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
  scenarios: {
    local: {
      executor: 'ramping-vus',
      startVUs: plan[0].vus,
      stages: plan.map(({ seconds, vus }) => ({ target: vus, duration: seconds + 's' })),
      gracefulRampDown: '1s',
      gracefulStop: '2s',
    },
  },
}
export default function () {
  http.get(__ENV.URL + __ENV.ROUTE, { timeout: '2s', redirects: 0 })
  sleep(0.2)
}
export function handleSummary({ metrics }) {
  const d = metrics.http_req_duration.values
  const stats = {
    requests: metrics.http_reqs.values.count,
    rps: metrics.http_reqs.values.rate,
    failed: metrics.http_req_failed.values.rate,
    avg_ms: d.avg,
    p50_ms: d.med,
    p90_ms: d['p(90)'],
    p95_ms: d['p(95)'],
    p99_ms: d['p(99)'],
    max_ms: d.max,
  }
  return { [__ENV.REPORT]: JSON.stringify(stats) }
}
