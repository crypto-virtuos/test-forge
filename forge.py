"""TestForge 本地测试入口。"""
import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys
from time import perf_counter

from frameworks.api_testing.runner import check_api
from platforms.mock_server.server import mock_server
from platforms.reports.render import render
from tools.reconciliation.spot import reconcile

DEMO = Path(__file__).parent / "exchange-testing/spot/demo.json"


def run(suite, base=None):
    if not isinstance(suite, dict) or set(suite) - {"api", "spot"}:
        raise ValueError("仅支持 api 和 spot 分组")
    rows = []
    server = mock_server() if suite.get("api") and not base else nullcontext(base)
    with server as url:
        for group, cases in suite.items():
            if not isinstance(cases, list):
                raise ValueError("分组必须是数组")
            for case in cases:
                start = perf_counter()
                if not isinstance(case["name"], str) or not case["name"].strip():
                    raise ValueError("用例名称不能为空")
                if group == "api" and not isinstance(case["expect"], dict):
                    raise ValueError("expect 必须是对象")
                errors = check_api(url, case) if group == "api" else reconcile(case)
                rows.append(dict(group=group, name=case["name"], errors=errors,
                                 ms=round((perf_counter() - start) * 1000, 2)))
    if not rows:
        raise ValueError("没有可执行的用例")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, default=DEMO)
    parser.add_argument("--base-url", help="指定经授权的测试服务，默认使用本地 Mock")
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()
    try:
        suite = json.loads(args.suite.read_text(encoding="utf8"))
        rows = run(suite, args.base_url)
        args.out.mkdir(parents=True, exist_ok=True)
        mode = "HTTP" if args.base_url else "LOCAL MOCK"
        if not suite.get("api"):
            mode = "OFFLINE"
        (args.out / "index.html").write_text(render(rows, mode), encoding="utf8")
        (args.out / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    except (KeyError, TypeError, ValueError, OSError, AttributeError) as exc:
        print(f"配置或文件错误：{exc}", file=sys.stderr)
        return 2
    for row in rows:
        print("FAIL" if row["errors"] else "PASS", row["name"], " / ".join(row["errors"]))
    print(args.out / "index.html")
    return int(any(row["errors"] for row in rows))


if __name__ == "__main__":
    sys.exit(main())
