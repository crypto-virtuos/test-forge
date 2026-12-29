"""采集执行节点的可见资源，不采集主机名、地址或序列号。"""
import json
import os
from pathlib import Path
import platform
import subprocess
import time

import psutil as ps

GIB = 1024 ** 3


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def cpu_model():
    if platform.system() == "Darwin":
        try:
            return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"],
                                           timeout=2, text=True).strip()
        except (OSError, subprocess.SubprocessError):
            pass
    for line in read("/proc/cpuinfo").splitlines():
        if line.startswith(("model name", "Hardware")) and ":" in line:
            return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine()


def limits(root="/sys/fs/cgroup"):
    cpu = read(Path(root) / "cpu.max").split()
    mem = read(Path(root) / "memory.max")
    quota = int(cpu[0]) / int(cpu[1]) if len(cpu) == 2 and cpu[0].isdigit() and int(cpu[1]) else None
    return quota, int(mem) if mem.isdigit() else None


def current_memory():
    memory = ps.virtual_memory()
    _, cap = limits()
    used = read("/sys/fs/cgroup/memory.current")
    if cap and cap <= memory.total and used.isdigit():
        return round(100 * int(used) / cap, 2), max(cap - int(used), 0)
    return memory.percent, memory.available


def machine():
    mem, disk = ps.virtual_memory(), ps.disk_usage(".")
    quota, cap = limits()
    logical = ps.cpu_count() or 1
    affinity = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else logical
    container = (Path("/.dockerenv").exists() or Path("/run/.containerenv").exists()
                 or bool(os.getenv("KUBERNETES_SERVICE_HOST")))
    try:
        links = [i.speed for i in ps.net_if_stats().values() if i.isup and i.speed > 0]
    except (OSError, ps.Error):
        links = []
    mem_percent, available = current_memory()
    return dict(scope="容器" if container else "本机", os=platform.platform(aliased=True, terse=True)
                if platform.system() == "Darwin" else platform.system() + " " + platform.release(),
                arch=platform.machine(), cpu=cpu_model(), physical=ps.cpu_count(logical=False),
                logical=logical, cores=min(affinity, quota or logical), cpu_quota=quota,
                ram=round(mem.total / GIB, 2), memory_limit=round(cap / GIB, 2) if cap else None,
                available=round(available / GIB, 2), memory_percent=mem_percent,
                disk=round(disk.total / GIB, 2), free=round(disk.free / GIB, 2),
                link_mbps=max(links, default=None), captured=int(time.time()))


def counters():
    values = {}
    for name, fn, fields in [("net", ps.net_io_counters, ("bytes_recv", "bytes_sent")),
                             ("disk", ps.disk_io_counters, ("read_bytes", "write_bytes"))]:
        try:
            data = fn()
            values[name] = sum(getattr(data, field) for field in fields) if data else None
        except (OSError, ps.Error):
            values[name] = None
    return values


class Sampler:
    def __init__(self):
        self.last, self.prev = time.monotonic(), counters()
        ps.cpu_percent()

    def sample(self):
        now, values = time.monotonic(), counters()
        rates = {}
        for k, v in values.items():
            old = self.prev[k]
            rates[k] = (round((v - old) / (now - self.last) / 1048576, 3)
                        if v is not None and old is not None and v >= old and now > self.last else None)
        self.last, self.prev = now, values
        return dict(cpu=ps.cpu_percent(), memory=current_memory()[0], **rates)


if __name__ == "__main__":
    import sys
    if "--fleet" in sys.argv:
        from platforms.fleet import heartbeat, registry
        try:
            print(json.dumps(heartbeat(registry())))
        except ValueError:
            print(json.dumps([]))
    else:
        print(json.dumps(machine()))
