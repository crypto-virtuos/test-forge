# TestForge · 平台配置与部署手册

[全功能手册](features.md) · [四项专项巡检](watch.md)

[从零开始](tutorial.md) · [首页](../README.md) · [接口用例规范](cases.md) · [模板](../dashboard/templates.json) · [实际集成验收](../dashboard/integrations.py)

## 五分钟演示

1. 打开「质量概览」。空库以 `-demo` 启动时创建 7 个任务，自动执行其中 5 个。4 项正常，故障样例应报「成交 ID 为空或重复」。这些结果来自本地执行。未连接生产交易服务。
2. 打开「执行记录」，筛选失败，查看重复成交样例的配置快照。两笔成交都使用 T1。进入「测试任务」复制此任务，展开 JSON 将第二笔的 id 改成 T2，保存并执行。金额、冻结与手续费断言应全部通过。回到原记录按快照重跑，旧输入仍然失败。
3. 新建「交易页 · 可用性巡检」，周期填 30 秒，保留本地演示。打开「定时计划」，观察下一次时间。把预期改为 ETH/USDT 复现文案异常，打开执行详情看告警预览。演示后把周期设回 0。
4. 新建「交易需求 · 用例生成与评审」，选择手工模式，填写一条只有标题的用例。报告列出缺少的断言及场景。切换离线规则生成候选，或连接已授权的模型做一次复审。
5. 新建「交易面板 · 视觉回归」，填入 40 px 偏移，阈值 0.005。执行后查看红色像素差异，再设回 0 做对照。最后运行 k6，检查请求数、失败率、P95 和门槛。

## 本地启动

适用 macOS / Linux。准备 Go 1.25、C 编译器、Node.js 22.12+、Python 3.12 和 npm。先在仓库根目录安装扩展依赖。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r dashboard/requirements.txt
.venv/bin/python -m playwright install chromium
# k6 命令需单独安装并加入 PATH，也可通过 TF_K6 指定绝对路径
./start.sh
```

[打开本地管理台](http://127.0.0.1:8716/)。脚本首次构建前后端，代码变更后用 `TF_BUILD=1 ./start.sh` 重建。Ctrl+C 停止。默认数据库位于 `.testforge/forge.db`。若只需现货、接口和规则评审，可跳过扩展安装，WebSocket 等任务将报告缺少依赖。

仅在服务端设置环境变量。脚本不主动加载 .env。数据库使用专用空库，并配置 utf8mb4。不要把口令、生产交易数据或个人资料放在配置 JSON 中，任务和报告会留存快照。

| 变量 | 含义 |
| --- | --- |
| TF_LOAD_HOSTS | 可选，空格分隔的 2–4 个 SSH 别名。未设置时节点池按本机双进程演示，见[节点配置](performance.md#并行节点池) |
| TF_MYSQL_DSN | MySQL 数据源，格式为 user:password@tcp(host:3306)/testforge?charset=utf8mb4，提供后优先使用 MySQL |
| TF_SQLITE | SQLite 文件路径，独立演示可使用不同文件 |
| TF_PYTHON / TF_K6 / TF_CHROME | 可执行文件路径，默认查找本地环境 |
| TF_PAGE_URL / TF_LARK_WEBHOOK | 授权页面与 Lark 自定义机器人 Webhook。启用 notify 后发送异常与恢复通知。当前支持无需额外签名的机器人 |
| TF_CHAIN_RPC | EVM 节点地址，读取链 ID 与最新区块 |
| TF_BOOK_URL / TF_LEDGER_URL | 盘口和现货账务快照 GET 地址，见[协议和本地练习](watch.md) |
| TF_INSPECT_URL | 授权的只读 GET 接口完整地址，见[巡检中心](monitor.md) |
| TF_LLM_URL / TF_LLM_MODEL / TF_LLM_KEY | 兼容 Chat Completions 的完整接口、模型名和可选密钥。模型须支持 JSON 对象输出 |
| TF_DESIGN_PNG | 960 × 540、4 MB 以内的已导出设计稿 PNG 的绝对路径 |
| TF_APPIUM / TF_ANDROID_CAPS / TF_IOS_CAPS | Appium 服务地址及每个平台的 capabilities JSON。默认连接 http://127.0.0.1:4723 |
| TF_WS_URL | 授权行情 WebSocket，需要直接推送含整数 seq 的 JSON 对象 |

## 已实现范围

- 接口与对账沿用 [Python 执行器](../forge.py)。管理台的 API 任务只访问本地 Mock。真实测试环境 GET 通过 CLI 的 --base-url 运行。现货对账只读独立快照。
- 页面巡检使用新的 Chromium 上下文访问目标，检查加载期 HTTP 错误、失败请求、脚本异常、关键元素文案和水平溢出。默认只显示预览。可配置连续失败门槛、重复抑制和恢复通知。只对授权页面启用。
- AI 评审有 rules、manual、llm 三种模式。离线规则仅生成检查清单。模型模式发送需求、验收断言与上轮反馈，第一轮未达标时最多重试一次。模型返回 cases 数组，每项包含 title、tag、steps、expected。正常、异常、权限、步骤预期完整、标题唯一各 10 分，另 50 分按断言在预期结果中的逐字覆盖比例向下取整。阈值可调，评分不证明业务正确性。人工验收后再编写执行脚本。
- Appium 创建 UiAutomator2 或 XCUITest 会话，按 accessibility id 检查可见性和文本，最后退出会话。准备 Android SDK 或 macOS 上的 Xcode、对应驱动和已授权测试设备。用实际设备的 appium:udid 及 appium:appPackage、appium:appActivity 或 appium:bundleId 填充能力。未包含设备农场或任意步骤录制。
- 视觉回归通过本地 stdio MCP 的 design_reference 工具读已导出的 PNG，将页面固定为同尺寸，用 OpenCV 标记任一颜色通道变化超过 24 的像素并计算占比。未直连 Figma 云服务，动态区域需自行准备稳定数据。截图包含页面内容，请使用脱敏页面。
- WebSocket 验证递增序号。演示模式启动真实本地 WebSocket 服务，configured 模式按 sequence 数组长度接收指定条数，仅支持无需订阅的推送。实际交易所增量盘口需按其协议另写适配器。
- [性能实验室](performance.md) 支持本地 Mock 订单、余额和健康检查，1–20 VU、1–60 秒。机器预检通过后执行 k6，按 P95、失败率与吞吐量验收。Grafana 从 MySQL 读取已完成结果。

## 数据链路

```mermaid
flowchart LR
  V[Vue 管理台] --> G[Gin API]
  G --> T[(tasks 任务定义)]
  T --> S[每秒检查到期时间]
  S --> Q[(runs 快照与队列)]
  G --> Q
  Q --> W[Go 单执行器]
  W --> P[Python 模块]
  P --> R[断言与报告]
  R --> Q
  Q --> G
  Q --> F[Grafana 只读查询]
```

任务调度使用秒级固定间隔，0 为停用，允许 10 秒到 7 天。编辑后从保存时重新计时。入队和更新下次时间在同一事务中完成。单实例、单数据库连接、单执行器，同一任务排队或执行时跳过重复周期，手动重复入队返回 409。重启恢复排队中任务，标记未完成的运行中任务为中断。停机期间错过多个周期只补一次。单次执行上限 90 秒，结果上限 2 MiB。

历史按最近 100 条加载，趋势图显示其中最近 12 条已结束执行的用例数，通过率为已通过执行数除以已结束执行数，异常包含失败和中断。删除任务保留历史。快照包含用例配置，不冻结服务端环境、依赖版本和外部接口状态。未配置数据自动清理，长期开启视觉巡检需管理存储容量。

| 接口 | 用途 |
| --- | --- |
| GET /api/machine、GET /api/machine?fleet=1 | 获取本机配置或主动探测节点池 |
| GET /health、GET /api/overview | 数据库可用性、任务和历史摘要 |
| POST /api/tasks | 新建或按 id 更新任务，字段见模板，every 为秒 |
| POST /api/tasks/:id/run | 执行当前任务，返回 202 和执行编号 |
| GET /api/runs/:id | 拉取报告及当时的配置快照 |
| POST /api/runs/:id/retry | 使用历史快照创建一次新执行 |
| DELETE /api/tasks/:id | 删除空闲任务 |

写请求需要 X-TestForge 请求头为 1。所有接口仅面向可信单用户环境，不能用 Host / Origin 校验替代身份验证。避免公网暴露，尚无多租户隔离、权限管理和密钥托管。

## 容器与集群

用 Docker Compose 创建独立的演示库。首次运行时生成三组 16–64 位字母数字密码并妥善保留。以下命令仅在不存在 .env 时创建文件。

```sh
(umask 077; set -C; for name in TF_DB_PASSWORD TF_READER_PASSWORD TF_GRAFANA_PASSWORD; do
  echo "$name=$(openssl rand -hex 16)"
done > .env)
docker compose up -d --build
docker compose ps
```

如本地 8716 已占用先停止本地进程。Grafana 地址为 [localhost:3000](http://localhost:3000/d/testforge)，用户 admin，密码为 TF_GRAFANA_PASSWORD。数据库和只读账号只在数据卷首次初始化时创建，重建容器不要重新生成口令。`docker compose down` 保留数据库卷。

[Kubernetes 清单](../deploy/kubernetes.yaml) 适合已有 MySQL 的隔离演示环境。准备名为 testforge-db、包含 dsn 字段的 Secret，将本地镜像导入节点或替换镜像引用后执行以下命令。仅使用单副本，通过端口转发访问，未配置公网入口。

```sh
kubectl apply -f deploy/kubernetes.yaml
kubectl port-forward svc/testforge 8716:8716
```

## 验收

```sh
python3 -m unittest discover -s tests -v
(cd dashboard && go test -race ./...)
.venv/bin/python -m dashboard.integrations -v
```

集成验收依赖 k6 和 Chromium，Appium、Lark 和模型采用本地 HTTP 协议替身，不会向外部账号发送消息。UI 验收会创建、执行和删除一个任务，必须使用独立测试库。先在一个终端执行 `TF_SQLITE=.testforge/ui-test.db ./start.sh -addr 127.0.0.1:8717`，等待首次示例任务完成，另开终端执行 `.venv/bin/python dashboard/smoke.py`。若使用系统 Chrome，请通过 TF_CHROME 指定路径。
