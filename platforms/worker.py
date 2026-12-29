"""从 stdin 读取任务快照，stdout 只输出结构化结果。"""
import json
import sys
from time import perf_counter

from forge import run
from platforms import review, probes, special, monitor, watch


def dispatch(kind, cfg):
    if kind in ("api", "spot"):
        if set(cfg) != {kind}:
            raise ValueError("用例分组与任务类型不符")
        return run(cfg)
    handlers = {"review": review.assess, "visual": probes.visual,
                "app": special.app, "ws": special.sequence, "load": special.load}
    started = perf_counter()
    rows = monitor.monitor(kind, cfg) if kind in watch.PROBES or kind in ("inspect", "httpcheck") else handlers[kind](cfg)
    for row in rows:
        row.setdefault("ms", round((perf_counter() - started) * 1000, 2))
        row["group"] = kind
    return rows


if __name__ == "__main__":
    try:
        rows = dispatch(sys.argv[1], json.load(sys.stdin))
    except ModuleNotFoundError as exc:
        rows = [{"name": "执行环境", "errors": [f"缺少 {exc.name}，请安装 dashboard/requirements.txt"]}]
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        rows = [{"name": "输入校验", "errors": [str(exc)[:220]]}]
    except Exception as exc:
        rows = [{"name": "执行异常", "errors": [f"{type(exc).__name__}，请检查运行环境、目标服务及超时设置"]}]
    print(json.dumps(rows, ensure_ascii=False))
