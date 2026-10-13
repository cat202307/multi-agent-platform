"""远程 MCP 服务器（streamable-http）：把 utility 工具通过 HTTP 暴露给多个客户端。

与 stdio 版的区别：
- stdio：客户端各起一个本地子进程，走标准输入输出；
- streamable-http：本服务常驻运行，多个客户端经网络连接到 /mcp，可部署、可共享、可鉴权。

运行：
    python -m app.mcp.remote_mcp_server
    # 默认监听 0.0.0.0:9000，端点路径 /mcp
"""

from mcp.server.mcpserver import MCPServer

# 复用 utility 服务器里的工具函数（原始函数可直接导入调用）
from app.mcp.utility_mcp_server import (
    date_calc,
    gen_uuid,
    http_fetch,
    random_number,
    text_stats,
    unit_convert,
)

mcp = MCPServer("remote-utility")

for fn in (http_fetch, date_calc, unit_convert, text_stats, gen_uuid, random_number):
    mcp.add_tool(fn)


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=9000,
        streamable_http_path="/mcp",
    )
