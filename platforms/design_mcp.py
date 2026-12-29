"""本地只读设计稿 MCP 服务，仅提供由平台管理员指定的 PNG。"""
import os
from pathlib import Path
from mcp.server.fastmcp import FastMCP, Image

server = FastMCP("TestForge Design")


@server.tool()
def design_reference() -> Image:
    """读取已经导出的基准设计稿。"""
    path = Path(os.environ["TF_DESIGN_PNG"])
    if path.suffix.lower() != ".png" or path.stat().st_size > 4000000:
        raise ValueError("需要小于 4 MB 的 PNG")
    return Image(data=path.read_bytes(), format="png")


if __name__ == "__main__":
    server.run()
