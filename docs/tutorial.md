# 第一次使用 TestForge

[全功能手册](features.md) · [四项专项巡检](watch.md)

[项目首页](../README.md) · [八类基础任务](labs.md) · [外部接入](connections.md) · [部署手册](platform.md)

这一课要解决一个问题。订单明明只成交了两笔，为什么对账程序拒绝计算？你会先看到失败报告，再修正一份副本，最后验证原始记录能否重现。练习使用本地模拟数据，不会下单或扣款。

## 1. 下载项目

打开 macOS 终端或 Linux 终端。先确认安装了 Git，再运行下方命令。已有项目时直接进入仓库根目录，跳过克隆。

```sh
git --version
git clone https://github.com/crypto-virtuos/test-forge.git
cd test-forge
ls README.md forge.py start.sh
```

最后一条应列出三个文件。后续命令都在这个目录运行。打开新终端时，先用 cd 回到相同位置。

## 2. 选择一条启动路线

### 路线 A · 只用 Python 看报告

有 Python 3.9 或更高版本即可。适合先熟悉断言和报告，**这条命令不会启动网站**。

```sh
python3 --version
python3 forge.py
```

终端应打印五行 PASS。用浏览器打开项目中的 `reports/index.html`。macOS 可执行 `open reports/index.html`，Linux 桌面可执行 `xdg-open reports/index.html`。自动化程序可读取同目录的 results.json。

想试一次失败？以下命令生成单独的副本，保留原始样例和第一次报告。

```sh
python3 - <<'PY'
import json
from pathlib import Path
suite = json.loads(Path("exchange-testing/spot/demo.json").read_text())
suite["spot"][0]["actual"]["frozen_quote"] = "1"
Path("reports/practice.json").write_text(json.dumps(suite))
PY
python3 forge.py --suite reports/practice.json --out reports/practice
```

现在预期 4 项通过、1 项失败，退出码为 1。打开 reports/practice/index.html，点「仅失败」。撤单后剩余冻结应为 0，副本里却还有 1。把副本的 frozen_quote 改回字符串 "0"，重新执行最后一条命令即可复测。想学习网页操作，请继续路线 B 或 C。

### 路线 B · Docker 启动网页

已安装 Docker、Compose 和 OpenSSL 时，执行 [容器与集群](platform.md#容器与集群) 的首个命令块，生成一次本地口令并启动服务。首次构建需下载镜像。等数据库健康且控制台运行后跳到第 3 步。与路线 C 共用端口，两者选一。

### 路线 C · 在本机运行网页

先逐条确认工具可用。推荐 Python 3.12、Go 1.25、Node.js 22.12 以上和 C 编译器。编译器用于 SQLite 驱动。

```sh
python3.12 --version
go version
node --version
npm --version
cc --version
```

若终端报告 command not found，先安装对应工具。macOS 可用 `xcode-select --install` 准备编译器。再按顺序创建隔离环境、安装测试依赖和浏览器、启动平台。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r dashboard/requirements.txt
.venv/bin/python -m playwright install chromium
./start.sh
```

首次运行会下载前端依赖、构建网页并编译 Go 服务。看到 TestForge 的本地地址后保留这个终端。若只是做第一课，不必安装 k6 或 Appium。

## 3. 认识控制台

访问 [本地管理台](http://127.0.0.1:8716/)。若页面打不开，在另一终端运行 `curl -fsS http://127.0.0.1:8716/health`，应看到 ok 为 true。

![空库启动后，概览中有七项任务、五次执行和一次预期失败](dashboard.png)

首次用空库启动，等队列清空后应有 7 个任务、5 次执行、4 次通过、1 次失败。**80% 是执行通过率**。一轮接口回归包含四条检查，在概览里算一次执行。Python 路线使用另一套样例，所以可以同时出现网页 80% 和离线报告 100%。

| 想做什么 | 点击哪里 |
| --- | --- |
| 查看最近通过率、失败数 | 质量概览 |
| 编辑、复制或手动执行 | 测试任务 |
| 确认周期及下一次执行时间 | 定时计划 |
| 查历史输入、失败原因和执行结果 | 执行记录 |
| 检查机器配置、对比压测报告 | 性能实验室 |
| 定时检查页面、接口、链上、盘口、账务和资源 | [巡检中心](monitor.md) |
| 对照响应、生成组合数据、检查充值日志 | [测试工具箱](toolbox.md) |

## 4. 找到失败证据

1. 进入「执行记录」，点「故障演示 · 重复成交」。如果已有很多历史记录，先按失败状态筛选。
2. 找到「成交 ID 为空或重复」，展开底部的配置快照，查看 spot 数组中第一项的 fills 列表。
3. 两笔成交价格和数量不同，id 却都为 T1。重复编号可能导致同一笔成交被重复入账，因此程序先报错。点击右上角关闭。

<img src="failed-run.png" width="380" alt="失败报告中的重复成交提示">

## 5. 复制任务，只改一个字段

1. 进入「测试任务」，找到同名行。将鼠标放在操作图标上，点击「复制任务」。确认顶部显示「保留副本配置 · 资金对账」。
2. 名称改成「练习 · 修正成交编号」，周期保持 0。不要再切换模板，否则会载入该模板的初始参数。
3. 在「高级配置 · JSON」中寻找第二笔成交。只改第二个 id，把 T1 改成 T2。保留双引号、逗号和方括号。修改后的 fills 数组如下。

```json
[
  {"id":"T1","price":"50100","qty":"1"},
  {"id":"T2","price":"50200","qty":"2"}
]
```

上面仅展示数组内容，请保留外层 spot 和 actual 等字段。点「保存并执行」。只点「保存」会创建任务，周期为 0 时不会自动执行。

<img src="edit-case.png" width="420" alt="复制后的表单和第二笔成交编号">

## 6. 判断是否修好

看到绿色「通过」后，确认成交数量为 3、撤销量为 1、可用余额为 149500。计算过程见[资金对账练习](labs.md#2-资金对账)。点击「导出 JSON」保存结果。

<img src="passed-run.png" width="380" alt="修改后的副本通过并可导出报告">

回到最初失败的记录，点「按快照重跑」。应产生一个新编号，仍报重复成交。快照保留当时输入，修改后的副本独立存在。若你想跑最新配置，请从「测试任务」执行副本。

## 7. 停止服务与排错

本机启动按 Ctrl+C，之后在项目根目录再次执行 ./start.sh。Compose 使用 `docker compose down`，保留数据库卷。不要为了重做教程删除旧库。

| 现象 | 按顺序处理 |
| --- | --- |
| 端口被占用 | 用 `./start.sh -addr 127.0.0.1:8720` 更换端口，再访问对应地址。别让两个服务共用同一个数据库 |
| 希望获得一套空库 | 确认没有设置 TF_MYSQL_DSN，再用 `TF_SQLITE=.testforge/lesson-01.db ./start.sh -addr 127.0.0.1:8720`。文件已存在时换新文件名 |
| 页面还是旧版本 | 停止本机服务，执行 `TF_BUILD=1 ./start.sh`，再刷新页面 |
| 提示缺少浏览器 | 使用同一虚拟环境重新执行浏览器安装命令。Linux 缺系统库时在有权限的环境安装 Playwright 所需依赖 |
| 任务重复提交返回 409 | 等上一次排队或运行结束，再点一次执行 |
| 复制后依然失败 | 核对执行编号、任务名及第二个 id，确认打开的是新副本，别重跑了旧快照 |

下一课从[接口回归](labs.md)开始。每次练习只改变一个条件，这样可以把报告里的差异和输入对应起来。
