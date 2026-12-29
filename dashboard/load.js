import http from 'k6/http'
import { sleep } from 'k6'
export const options = { vus: Number(__ENV.VUS), duration: __ENV.SECONDS_TF + 's' }
export default function () {
  http.get(__ENV.URL + '/orders/O-101')
  sleep(0.2)
}
export function handleSummary({ metrics }) {
  const stats = {
    requests: metrics.http_reqs.values.count,
    failed: metrics.http_req_failed.values.rate,
    p95_ms: metrics.http_req_duration.values['p(95)'],
  }
  return { [__ENV.REPORT]: JSON.stringify(stats) }
}
