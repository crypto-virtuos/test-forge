# 将 TestForge 接到自己的测试环境

[全功能手册](features.md) · [四项专项巡检](watch.md)

[返回首页](../README.md) · [先做离线练习](labs.md) · [配置项速查](platform.md) · [执行节点](performance.md#并行节点池)

以下示例用于 macOS 或 Linux 本机启动。只使用有权限的测试环境和脱敏数据。示例中的 example.invalid、应用标识和设备号都是占位值，替换后再执行。无需一次配置所有服务。

## 配置如何生效

1. 在启动管理台的终端按 Ctrl+C 停止服务。先等运行中任务完成。
2. 在同一个终端进入项目根目录，按本页相应小节设置变量，再执行 ./start.sh。脚本不会自动读取 .env。修改后需要重新启动。
3. 新建对应任务，周期先设 0，手工跑一轮，确认正常后再决定是否定时。
4. 密钥通过本机安全配置注入进程，不能放在任务 JSON、截图、Git 或聊天记录里。用完后停止服务并关闭该终端。Docker 用户需把所需变量显式传入 console 容器，容器里的 127.0.0.1 指向容器自身。

## 页面巡检与通知

先在浏览器打开测试页面，检查页面无需个人登录即可加载。选一个稳定的元素，例如应用提供的 data-testid 属性。检查其可见文本，不要选择实时价格或倒计时。

```sh
export TF_PAGE_URL='https://example.invalid/qa/market'
./start.sh
```

选「交易页 · 可用性巡检」，目标选「已配置的环境」。示例选择器为 `[data-testid="symbol"]`，预期文案为 BTC/USDT。程序使用新浏览器上下文，不会继承你已登录的浏览器。若出现多个匹配项，只检查第一个。

**先验证预览**　保持外发关闭，将预期改为不存在的文字，确认报告出现告警预览。再恢复原文案。若提示关键元素不可见，先确认是否被重定向到登录页、选择器是否唯一、元素是否实际显示。

**需要真实通知时**　使用获准的测试群机器人，把无需额外签名的 Webhook 通过 TF_LARK_WEBHOOK 注入服务端。重启后仅在目标任务勾选外发。达到连续失败门槛后向该群发送一次通知，故障持续时静默，恢复后再发一次。见[巡检演练与接口接入](monitor.md)。

## 模型生成用例

先确认离线模式正常。模型端需要兼容 Chat Completions 并支持 JSON 对象输出。外部服务将收到需求、验收断言和修订意见，可能产生费用。仅使用已授权的模型和可对外发送的内容。

```sh
export TF_LLM_URL='https://example.invalid/v1/chat/completions'
export TF_LLM_MODEL='replace-with-model-id'
# 若需认证，通过安全配置向服务进程注入 TF_LLM_KEY
./start.sh
```

选择「交易需求 · 用例生成与评审」，生成模式选「大模型生成与复审」。填一条需求及两条可独立判定的断言，每行一条，阈值 80。报告应展示得分、缺失项和候选用例。首轮未达标时平台最多自动修订一次。

解析失败时检查完整接口路径、模型名称和 JSON 输出能力。平台读取 choices[0].message.content，该字段内应为可解析的 JSON 对象，顶层含 cases 数组。每项含 title、tag、steps、expected，tag 取正常、异常或权限。先用[手工评分示例](labs.md#4-生成用例与退回复审)排除评分输入问题。

## 设计基准与视觉回归

1. 以 960 × 540 像素导出测试页面对应的 PNG，控制在 4 MB 内。准备同样布局、语言和数据状态的页面。
2. 设定以下变量。路径含空格时保留引号。test -r 失败说明服务无法读取该文件，先修正路径或权限。
3. 在「交易面板 · 视觉回归」中选择「MCP 设计稿」，阈值设为 0.005。外部模式不使用演示偏移量。

```sh
export TF_DESIGN_PNG="$HOME/qa/market.png"
export TF_PAGE_URL='https://example.invalid/qa/market'
test -r "$TF_DESIGN_PNG" && ./start.sh
```

本地 MCP 进程读取 PNG，浏览器截取目标页面，再逐像素比较。红色区域显示变化。大面积偏差先核对分辨率、字体与加载状态。此流程不需要设计平台账号，无法直接读取在线设计文件链接。

## Android 和 iOS

先安装 Appium 服务和对应驱动，准备已授权测试设备并安装测试应用。Android 可运行 adb devices 查看设备，iOS 模拟器可在 macOS 上运行 xcrun simctl list devices booted。确认设备在线且只选定一个目标。

在终端 A 启动已安装的 Appium，保持进程运行。

```sh
appium driver list --installed
appium --address 127.0.0.1 --port 4723
```

在终端 B 执行 `curl -fsS http://127.0.0.1:4723/status`。收到服务状态后，按实际系统选一组参数。设备号、包名、入口 Activity 或 Bundle ID 必须来自测试应用。

**Android 示例**

```sh
export TF_ANDROID_CAPS='{"platformName":"Android","appium:automationName":"UiAutomator2","appium:udid":"DEVICE_ID","appium:appPackage":"org.example.qa","appium:appActivity":".MainActivity"}'
./start.sh
```

**iOS 示例**

```sh
export TF_IOS_CAPS='{"platformName":"iOS","appium:automationName":"XCUITest","appium:udid":"DEVICE_ID","appium:bundleId":"org.example.qa"}'
./start.sh
```

在 Appium Inspector 查看首屏控件的 accessibility id 和可见文本。在平台选「双端 App · 首页冒烟」，选择相同系统，填写这两个值。平台创建会话，最多隐式等待 8 秒查找控件，检查可见性及文本，最后结束会话。若创建失败先查看驱动和设备日志。若元素找不到，核对启动页、权限弹窗和标识。当前只执行单元素检查。

## WebSocket 与只读 HTTP

设置 TF_WS_URL 为授权的 ws 或 wss 地址，重启后在「行情推送 · 序列完整性」选「已配置的环境」。输入 1,2,3,4 表示接收四条消息。服务需在连接后直接发送带整数 seq 的 JSON 对象，例如依次发送 {"seq":71}、{"seq":72}、{"seq":73}、{"seq":74}。单条等待超时为 3 秒。需要主动订阅、鉴权或区间序号的数据源需另做适配。

管理台 HTTP 回归和 k6 使用内置 Mock。验证自己的只读 HTTP 服务应使用 CLI。先按[用例格式](cases.md)准备只含 api 数组的文件，确保路径和返回字段与测试环境一致。

```sh
python3 forge.py --suite reports/my-api.json --base-url https://example.invalid --out reports/qa
```

若只是验证集成代码，可用下面的命令跑本地替身。运行前安装扩展依赖、Chromium，确保 k6 在 PATH 中或已设置 TF_K6。测试不会调用真实机器人、模型或真机。

```sh
.venv/bin/python -m dashboard.integrations -v
```
