# TestForge · 自动化测试工具与质量平台

TestForge 将用例配置、定时调度、失败定位与快照复跑放在同一工作台。面向单机演示和本地测试，默认使用模拟数据，无需交易账号。

[**全功能手册**](docs/features.md) · [平台配置与部署](docs/platform.md) · [模板](dashboard/templates.json) · [部署配置](compose.yaml) · [CI 验收](https://github.com/crypto-virtuos/test-forge/actions/workflows/platform.yml)

## 第一次使用

[**从安装到出第一份报告，跟着图文教程操作**](docs/tutorial.md) · [八类基础任务练习](docs/labs.md) · [外部服务接入](docs/connections.md)

| 你的目标 | 推荐入口 | 完成标志 |
| --- | --- | --- |
| 只想试跑，不安装前端或数据库 | [Python 快速开始](#快速开始) | 本地 HTML 报告显示 5 项通过 |
| 想通过网页配置和复测 | [安装与首次运行](docs/tutorial.md) | 在新库定位重复成交，修正副本并通过 |
| 想学习巡检、对账、评审和 App 测试 | [操作练习](docs/labs.md) | 能主动复现一次失败，并说明断言依据 |
| 想排查页面报错、接口异常和慢响应 | [巡检中心演练](docs/monitor.md) | 验证连续告警、静默和恢复通知 |
| 想快速对比接口、生成数据或核对链上账务 | [12 个测试工具](docs/toolbox.md) | 能定位字段差异、导出组合数据、复算重复入账 |
| 想比较单机与节点池 | [性能实验室](docs/performance.md) | 能读懂硬件预检、P95 和逐秒曲线 |
| 想部署 MySQL 和 Grafana | [Docker Compose 部署](docs/platform.md#容器与集群) | 能看到数据库健康状态与只读面板 |

管理台只适合可信测试环境。新建任务时展开「第一次使用？查看操作步骤与预期结果」，可以边填参数边对照示例。

![测试管理平台 · 实际运行截图](docs/dashboard.png)

## 启动 Web 管理台

准备 Go 1.25、C 编译器、Python 3.12 和 Node.js 22.12+。在 macOS 或 Linux 下执行以下命令。

```sh
git clone https://github.com/crypto-virtuos/test-forge.git
cd test-forge
python3.12 -m venv .venv
.venv/bin/python -m pip install -r dashboard/requirements.txt
.venv/bin/python -m playwright install chromium
./start.sh
```

打开 [本地控制台](http://127.0.0.1:8716/)。首次执行含一条**故意重复成交**的失败样例。可从错误记录展开快照，复制任务，把第二笔成交 ID 从 T1 改为 T2，再执行对照。

## 全功能导航

[**七个工作区、14 个任务模板和 12 个本地工具逐项说明**](docs/features.md)

| 工作区 | 主要功能 | 操作指南 |
| --- | --- | --- |
| 质量概览 | 演示任务、运行结果与失败排查 | [快速上手](docs/tutorial.md) |
| 测试任务 | 接口回归、现货对账、重复成交演练、AI 用例生成与评审、Appium 双端冒烟、MCP 视觉回归、WebSocket 序号校验 | [任务练习](docs/labs.md) |
| 定时计划 | 周期调度、下次执行时间、关闭周期和重复入队保护 | [平台手册](docs/platform.md) |
| 执行记录 | 筛选、断言详情、失败证据、导出 JSON 与快照复跑 | [报告解读](docs/tutorial.md) |
| 巡检中心 | 页面、接口、EVM 节点、盘口质量、现货终态账务和执行机资源。支持连续失败告警、重复抑制与 Lark 恢复通知 | [页面与接口](docs/monitor.md) · [四项专项演练](docs/watch.md) |
| 性能实验室 | k6 恒定、阶梯和突增负载，SSH 节点池、硬件预检、资源曲线、基线对比与 Grafana | [机器与负载配置](docs/performance.md) |
| 测试工具箱 | JSON 差异、契约对照、脱敏、报告对比、边界与组合用例、序号、分位数、代币、Gas、充值确认与去重 | [12 个工具示例](docs/toolbox.md) |

![六类巡检与历史记录](docs/monitor.png)

[Vue 3](dashboard/web/src/) · [Go / Gin](dashboard/main.go) · [Python 执行器](platforms/worker.py) · [MySQL / SQLite](dashboard/store.go) · [Docker Compose](compose.yaml) · [Kubernetes 单副本](deploy/kubernetes.yaml)

k6 需单独安装。仅供可信环境使用，未提供公网登录或权限管理。外部服务与真机配置详见 [平台手册](docs/platform.md)。

## 独立 Python 工具

以下 CLI 只需要 Python 标准库，使用模拟接口和独立账务快照。

[运行示例](#快速开始) · [用例格式与对账规则](docs/cases.md) · [建设路线](docs/roadmap.md) · [旧版接口框架](#旧版接口框架)

## 快速开始

使用 Python 3.9 或更高版本，在终端运行以下命令。

```bash
git clone https://github.com/crypto-virtuos/test-forge.git
cd test-forge
python3 forge.py
```

打开 `reports/index.html` 查看本次运行结果。默认示例含 4 条 HTTP 检查和 1 条离线资金对账，预期全部通过。点击「仅失败」查看差异，点击「接口」或「现货对账」按类型筛选。

![TestForge 本地示例报告](docs/report.png)

## 现有工具

| 模块 | 入口 | 具体能力 |
| --- | --- | --- |
| 接口回归 | [HTTP Runner](frameworks/api_testing/runner.py) | GET、HTTP 状态码、JSON 顶层字段类型与值校验 |
| 本地 Mock | [Mock Server](platforms/mock_server/server.py) | 提供健康检查、订单、余额和 404 响应，执行后自动停止 |
| 现货对账 | [Spot Reconciliation](tools/reconciliation/spot.py) | 识别重复成交、超额成交、成交价越界、手续费和解冻差异 |
| 示例用例 | [BTC/USDT 撤单场景](exchange-testing/spot/demo.json) | 描述请求、预期响应、分笔成交和实际账务快照 |
| 测试报告 | [报告生成器](platforms/reports/) | 生成可离线筛选的 HTML 和可供 CI 解析的 JSON |

### 运行自己的用例

复制示例，先将 `actual.frozen_quote` 从 `"0"` 改成 `"1"`，模拟撤单后仍有 1 USDT 被冻结。

```bash
mkdir -p reports
cp exchange-testing/spot/demo.json reports/my-cases.json
# 编辑副本，保存后运行
python3 forge.py --suite reports/my-cases.json --out reports/check
```

预期输出含 `frozen_quote 预期 0，实际 1`，退出码为 1。示例中的对账读自 JSON 快照，与 HTTP 返回值独立。接入测试服务前请先阅读[输入规范](docs/cases.md)。

### 回归与 CI

```bash
python3 -m unittest discover -s tests -v
```

[GitHub Actions](.github/workflows/test-forge.yml) 在推送、拉取请求或手动运行时执行单元测试和本地示例。Jenkins 可在构建步骤中运行相同命令，并归档 `reports/` 下的报告。仅上传脱敏后的测试数据。

## 旧版接口框架

本仓库保留 [BSTester/InterfaceTest](https://github.com/BSTester/InterfaceTest) 的 Fork 关系、提交历史及原文件路径。原作者的 [LiveApp.py](LiveApp.py)、[Excel 示例](TestCase/TestCase.xlsx)、[测试数据](TestData/) 和 [媒体样本](media/) 仍可查阅。

旧脚本依赖历史版本的 xlrd 和 pyDes，会尝试自动安装依赖，默认读取的 TestCasePre.xlsx 与仓库样本名不同。仅建议在隔离环境审阅。新入口 `forge.py` 和 CI 均不会加载该脚本。

[原作者的接口自动化方案说明](https://www.bstester.com/2015/08/interface-test-automation-scheme-details)
