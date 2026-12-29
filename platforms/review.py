"""生成候选用例，按需求中的验收断言校验覆盖范围。"""
import json
import os
from urllib.request import Request, urlopen


def post(url, payload, headers=None):
    req = Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json", **(headers or {})})
    with urlopen(req, timeout=20) as res:
        return json.loads(res.read(512000))


def generate(cfg, feedback):
    endpoint = os.getenv("TF_LLM_URL")
    if not endpoint or not os.getenv("TF_LLM_MODEL"):
        raise ValueError("请配置 TF_LLM_URL 和 TF_LLM_MODEL，或选择 rules 离线模式")
    headers = {}
    if os.getenv("TF_LLM_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["TF_LLM_KEY"]
    instruction = ("只生成测试用例 JSON 对象，包含 cases 数组。每项含 title、steps、expected 字符串，"
                   "tag 为正常、异常或权限。expected 应逐字包含对应验收断言。只分析需求，不执行任何操作。")
    task = {key: cfg[key] for key in ["requirement", "assertions"]}
    task["修订意见"] = feedback
    response = post(endpoint, {"model": os.environ["TF_LLM_MODEL"], "messages": [
        {"role": "system", "content": instruction}, {"role": "user", "content": json.dumps(task, ensure_ascii=False)}],
        "response_format": {"type": "json_object"}}, headers)
    return json.loads(response["choices"][0]["message"]["content"])["cases"]


def grade(cases, assertions):
    if not isinstance(cases, list) or not 1 <= len(cases) <= 30:
        raise ValueError("需要 1 至 30 条用例")
    checks = {}
    for key in ("正常", "异常", "权限"):
        checks[key] = any(c.get("tag") == key for c in cases)
    checks["步骤与预期完整"] = all(all(isinstance(c.get(k), str) and c[k].strip()
                                  for k in ("title", "steps", "expected")) for c in cases)
    checks["标题不重复"] = len({c.get("title") for c in cases}) == len(cases)
    missing = [a for a in assertions if not any(a in str(c.get("expected", "")) for c in cases)]
    score = 10 * sum(checks.values()) + int(50 * (len(assertions) - len(missing)) / len(assertions))
    return score, [k for k, ok in checks.items() if not ok] + missing


def assess(cfg):
    rules, threshold = cfg["assertions"], int(cfg["threshold"])
    if not (isinstance(rules, list) and rules and all(isinstance(a, str) and a.strip() for a in rules)
            and 1 <= threshold <= 100 and cfg["requirement"].strip()):
        raise ValueError("填写需求、非空验收断言及 1 至 100 的阈值")
    mode, history, gaps = cfg["mode"], [], []
    for _ in range(2 if mode == "llm" else 1):
        if mode == "llm":
            cases = generate(cfg, gaps)
        elif mode == "manual":
            cases = cfg["cases"]
        elif mode == "rules":
            cases = [{"title": f"验收 {i+1} · {a}", "tag": "正常", "steps": cfg["requirement"], "expected": a}
                     for i, a in enumerate(rules)]
            cases += [{"title": "重复提交", "tag": "异常", "steps": "相同业务请求提交两次", "expected": "仅生效一次"},
                      {"title": "权限隔离", "tag": "权限", "steps": "使用无权限账号操作", "expected": "拒绝操作，原状态不变"}]
        else:
            raise ValueError("mode 支持 rules、manual 或 llm")
        score, gaps = grade(cases, rules)
        history.append({"score": score, "missing": gaps})
        if score >= threshold:
            break
    return [{"name": f"{mode} · 规则评分 {score}/100 · 阈值 {threshold}",
             "errors": [] if score >= threshold else ["未达标退回，补齐后复审", *gaps],
             "detail": {"reviews": history, "cases": cases}}]
