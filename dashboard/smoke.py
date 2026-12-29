"""面向独立的 -demo 测试库，校验真实页面、任务和定时执行。"""
import os
from pathlib import Path
import time
import json
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

url = os.getenv("TF_TEST_URL", "http://127.0.0.1:8717")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("TF_CHROME"))
    page = browser.new_page(viewport={"width": 1430, "height": 975})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    expect(page.locator("tbody tr").first).to_be_visible()
    Path(".testforge").mkdir(exist_ok=True)
    page.screenshot(path=".testforge/home.png", full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.body.scrollWidth<=innerWidth")
    page.get_by_label("菜单").click()
    page.locator("aside button").nth(1).click()
    expect(page.locator("h1")).to_have_text("测试任务")
    page.set_viewport_size({"width": 1430, "height": 975})
    page.get_by_text("新建任务", exact=True).click()
    expect(page.locator(".lesson li")).to_have_count(3)
    page.get_by_role("button", name="关闭", exact=True).click()
    page.locator("tbody tr").filter(has_text="故障演示 · 重复成交").first.get_by_title("复制任务").click()
    expect(page.locator(".drawer option:checked")).to_contain_text("保留副本配置 · 资金对账")
    page.get_by_role("button", name="关闭", exact=True).click()
    page.get_by_text("新建任务", exact=True).click()
    name = "巡检验收" + str(time.time_ns())
    page.get_by_label("任务名称").fill(name)
    page.get_by_label("周期（秒）", exact=False).fill("10")
    page.get_by_role("button", name="保存并执行", exact=True).click()
    expect(page.locator(".result")).to_have_count(4, timeout=25000)
    page.get_by_role("button", name="关闭", exact=True).click()
    deadline = time.time() + 30
    while time.time() < deadline:
        runs = json.load(urlopen(url + "/api/overview"))["runs"]
        if any(r["name"] == name and r["source"] == "timer" and r["status"] == "passed" for r in runs):
            break
        time.sleep(1)
    else:
        raise AssertionError("定时任务没有完成")
    row = page.locator("tbody tr").filter(has_text=name)
    row.get_by_title("编辑任务").click()
    page.get_by_label("周期（秒）", exact=False).fill("0")
    page.get_by_text("保存", exact=True).click()
    expect(row).to_contain_text("手动")
    page.once("dialog", lambda d: d.accept())
    row.get_by_title("删除任务").click()
    expect(row).to_have_count(0)
    page.locator("aside button").nth(3).click()
    expect(page.locator("tbody")).to_contain_text(name)
    page.get_by_text("故障演示 · 重复成交", exact=False).first.click()
    expect(page.locator(".result")).to_contain_text("成交 ID 为空或重复")
    prior = page.locator(".drawer h2").first.inner_text()
    page.get_by_text("按快照重跑").click()
    expect(page.locator(".drawer h2").first).not_to_have_text(prior)
    current = page.locator(".drawer h2").first.inner_text()
    expect(page.locator(".result")).to_contain_text("成交 ID 为空或重复")
    page.get_by_role("button", name="关闭", exact=True).click()
    page.get_by_title("测试工具箱").click()
    expect(page.locator(".answer h2")).to_contain_text("2 处差异")
    page.get_by_role("button", name="回归报告对比").click()
    page.get_by_label("历史基准").select_option(value=prior.split("#")[-1])
    page.get_by_label("历史当前").select_option(value=current.split("#")[-1])
    page.get_by_role("button", name="载入并对比").click()
    expect(page.locator(".answer")).to_contain_text("重复成交 ID")
    page.get_by_role("button", name="充值去重").click()
    expect(page.locator(".answer")).to_contain_text("应入 100")
    page.get_by_title("巡检中心").click()
    page.get_by_role("button", name="新建接口巡检").click()
    name = "接口巡检验收" + str(time.time_ns())
    page.get_by_label("任务名称").fill(name)
    page.get_by_label("本地故障演练").check()
    page.get_by_role("button", name="保存并执行").click()
    card = page.locator(".monitoring article").filter(has_text=name)
    def verify_notice(message):
        expect(page.locator(".drawer .result")).to_contain_text(message, timeout=15000)
        page.get_by_role("button", name="关闭", exact=True).click()
    expect(page.locator(".drawer .result")).to_contain_text("告警观察中", timeout=15000)
    page.get_by_text("按快照重跑").click()
    verify_notice("快照复测")
    for notice in ["巡检异常 · 告警预览","已抑制重复通知"]:
        card.get_by_text("立即巡检").click()
        verify_notice(notice)
    card.get_by_text("编辑").click()
    page.get_by_label("本地故障演练").uncheck()
    page.get_by_role("button", name="保存并执行").click()
    verify_notice("巡检恢复 · 告警预览")
    card.get_by_text("立即巡检").click()
    verify_notice("无告警")
    page.get_by_title("性能实验室").click()
    expect(page.locator(".machine-grid").first).to_be_visible(timeout=10000)
    page.get_by_text("新建压测", exact=True).click()
    page.get_by_label("持续秒数").fill("2")
    page.get_by_role("button", name="保存并执行", exact=True).click()
    expect(page.locator(".drawer .readings")).to_be_visible(timeout=30000)
    assert not errors, errors
    browser.close()
    print("UI smoke passed")
