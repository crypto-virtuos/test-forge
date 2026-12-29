# TestForge · 自动化测试工具与质量平台

用一笔「跨两档成交后撤单」的现货订单，演示如何校验 HTTP 接口、独立复算成交与资金、定位失败字段。默认只访问本机临时 Mock，不需要交易所账号、API Key 或第三方 Python 包。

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
