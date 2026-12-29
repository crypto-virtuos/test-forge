# 专项巡检实操

[功能手册](features.md) · [页面和接口巡检](monitor.md) · [启动教程](tutorial.md)

打开「巡检中心」，周期先填 0，关闭 Lark 外发。前三项选择本地演示，资源巡检直接读取执行机。点击「保存并执行」后先看指标，再看异常原因。每项都能单独保存、定时执行和查看历史。

## 1. 链上巡检

1. 点「新建链上巡检」，预期链 ID 填 1，区块年龄上限填 60 秒。演示结果为高度 256，时间约 3 秒前。
2. 把预期链 ID 改为 137，报告应指出网络不匹配。恢复为 1，把年龄上限改为 1 秒，检查过期提示。
3. 接入时在启动服务前设置环境变量 `TF_CHAIN_RPC` 为获准的 EVM HTTP RPC 地址，重启并切到已配置环境。按实际网络出块间隔调整阈值。

执行器只发送两种 JSON-RPC 2.0 请求，id 为 1。先调 `eth_chainId`，参数为 `[]`，再调 `eth_getBlockByNumber`，参数为 `["latest",false]`。链 ID、区块 number 和 timestamp 均需为十六进制字符串。只判断单节点的网络和时间，无法据此确认与全网同步或交易最终性。

## 2. 行情巡检

1. 点「新建行情巡检」，年龄上限 10 秒，价差上限 50 bp。演示买一 100，卖一 100.2。价差为 (卖一 − 买一) × 20000 ÷ (卖一 + 买一)，显示 19.9800 bp。
2. 把上限降到 10 bp 后应失败。按原始值判断是否超限，显示值保留四位小数。1 bp 等于 0.01%。
3. 外部地址由 `TF_BOOK_URL` 指定，返回以下结构。timestamp 替换成采样时的 Unix 秒整数。每侧 1–500 档，价格、数量为正十进制字符串，最多 12 位小数。买价严格递减，卖价严格递增，买一必须低于卖一。

```json
{"timestamp":1700000000,"bids":[["100","2"],["99","1"]],"asks":[["100.2","3"],["101","2"]]}
```

## 3. 账务巡检

1. 点「新建账务巡检」，使用 300 秒上限。演示应显示异常订单 0。只处理已经结束、手续费扣基础币的现货限价买单，每笔使用各自的起始余额。
2. 外部 GET 地址由 `TF_LEDGER_URL` 指定。返回对象需要 timestamp 和 spot 数组，包含 1–100 笔订单。逐项格式见[完整样例](../exchange-testing/spot/demo.json)中的 spot。样例的 api 字段可以省略，需额外添加 timestamp。
3. 样例委托 4，成交 1 + 2，撤销 1。手续费为 3 × 0.001，净到账 2.997。可用余额为 300000 − 50100 − 50200 × 2 = 149500，最终冻结应为 0。
4. 同笔订单的成交 ID 不可重复。结果统计异常订单数，最多展示前 10 笔异常各自的首项原因。按序号回查本次快照。结构缺失或金额格式错误可能中止整批检查，先修复输入再核对金额。

### 在本机复现两类故障

在仓库根目录打开终端 A，执行以下命令。服务仅监听本机，每次请求都生成新时间戳。仅用于本地直接运行的管理台。

```sh
python3 - <<'PY'
import json, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

class Sample(BaseHTTPRequestHandler):
    def do_GET(self):
        broken = Path(".testforge/watch-fault").exists()
        if self.path == "/book":
            data = {"bids": [["100", "2"]], "asks": [["99" if broken else "100.2", "3"]]}
        elif self.path == "/ledger":
            data = {"spot": json.loads(Path("exchange-testing/spot/demo.json").read_text())["spot"]}
            if broken:
                data["spot"][0]["actual"]["frozen_quote"] = "1"
        else:
            return self.send_error(404)
        data["timestamp"] = int(time.time())
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

HTTPServer(("127.0.0.1", 18765), Sample).serve_forever()
PY
```

在终端 B 的仓库根目录启动独立演练实例。

```sh
export TF_BOOK_URL=http://127.0.0.1:18765/book
export TF_LEDGER_URL=http://127.0.0.1:18765/ledger
TF_SQLITE=.testforge/practice.db ./start.sh -addr 127.0.0.1:8720
```

在 [演练管理台](http://127.0.0.1:8720) 分别创建行情和账务巡检，选已配置环境，保留默认门槛，首次应通过。终端 C 在仓库根目录执行 `touch .testforge/watch-fault`。每个任务连续点两次「立即巡检」，分别等上次完成。预期看到买卖价倒挂、第 1 笔 frozen_quote 异常及告警预览。执行 `unlink .testforge/watch-fault`，再次巡检应恢复。结束后在 A、B 按 Ctrl+C。

## 4. 资源巡检

点击「新建资源巡检」，CPU、内存和工作卷默认各 90%。先记录实测值，再将工作卷上限改为 0%，有占用即失败。恢复为适合机器的阈值。等于阈值可通过。

CPU 采样约半秒，内存优先使用可用的 cgroup v2 限额，工作卷取进程当前目录所在文件系统。结果包含其他进程的影响，容器中 CPU 可能反映宿主机。要评估负载期间的趋势，使用[性能实验室](performance.md)。

## 定时与告警

- 三种外部数据源均由服务端设置。仅使用授权的 HTTP(S) 地址，不跟随跳转，套接字超时 5 秒，每次响应最多 512 KiB。时间戳超前超过 5 秒视为异常，先查秒与毫秒以及时钟偏差。年龄上限支持 1–86400 秒。
- 区分数据年龄与执行耗时。年龄检查源数据的新鲜度，耗时门槛约束单次采集和检查，设 0 关闭耗时判定。
- 新增模板默认连续失败 2 次才触发告警。修改阈值会重新计数。要演练恢复，保持规则不变，只改变数据源。快照复测不发通知。详见[告警与恢复](monitor.md)。
