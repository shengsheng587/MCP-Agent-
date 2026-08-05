# 🚀 MCP Agent 智能出行助手

基于 **MCP (Model Context Protocol)** 和 **LangChain/LangGraph** 的智能助手系统。让大语言模型通过标准化协议连接多种外部工具，实现天气查询、文件管理、地图导航等功能。

## 📋 项目结构

```
project/
├── api_server.py        # FastAPI 服务器（提供 HTTP API）
├── client.py            # CLI 交互式客户端
├── client_simple.py     # 单次调用示例
├── weather_server.py    # 天气查询 MCP 服务器
├── write_server.py      # 文件读写 MCP 服务器
├── servers_config.json  # MCP 服务器配置
├── agent_prompts.txt    # Agent 提示词
├── requirements.txt     # Python 依赖
├── .env                 # 环境变量配置
└── README.md            # 项目说明文档
```

## 🛠️ 技术栈

| 组件 | 技术 |
|------|------|
| AI 模型 | 阿里通义千问 (qwen-plus) |
| Agent 框架 | LangGraph (ReAct Agent) |
| MCP 协议 | Python MCP SDK |
| MCP 适配器 | langchain-mcp-adapters |
| API 服务 | FastAPI + Uvicorn |
| 天气数据 | OpenWeatherMap API |
| 地图服务 | 高德地图 (MCP SSE) |
| 通信方式 | STDIO (本地) / SSE (远程) |

## 🚀 快速开始

### 1. 环境准备

```bash
# 方式一（推荐）：使用独立虚拟环境
# 可避免 anaconda 环境导入 torch 导致的 1 分钟慢启动
python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
pip install -r requirements.txt

# 方式二：直接安装到当前 Python 环境
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，然后填入你自己的 Key：

```bash
# Windows (PowerShell)
Copy-Item .env.example .env
# macOS / Linux
cp .env.example .env
```

`.env` 配置项（完整模板见 `.env.example`）：

```env
# 阿里通义千问 API Key（必填）
# 获取地址：https://bailian.console.aliyun.com/ → API-KEY 管理
DASHSCOPE_API_KEY=your_dashscope_key_here

# 模型名称（可选，默认 qwen-turbo）
MODEL=qwen-turbo

# 高德地图 API Key（天气服务需要，国内可用，免费）
# 获取地址：https://lbs.amap.com/ → 注册 → 应用管理 → 创建应用 → 获取 Key
AMAP_API_KEY=your_amap_key_here
```

> ⚠️ **安全提示**：`.env` 已通过 `.gitignore` 排除，不会上传到 GitHub。
> 请勿将真实 API Key 硬编码到任何代码文件中。

### 3. 运行方式

**方式一：CLI 交互模式**

```bash
python client.py
```

支持多轮对话，内置命令：
- `quit` - 退出对话
- `help` - 显示帮助
- `clear` - 清屏
- `tools` - 显示已加载工具
- `new` - 开启新对话

**方式二：API 服务模式**

```bash
# 启动服务
python api_server.py

# 调用 API
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "北京今天天气怎么样？"}'

# 查看 API 文档
# http://localhost:8000/docs
```

> 前端页面已内置（Tailwind / Font Awesome / Markdown 均本地化，无需外网 CDN）。
> 启动后浏览器访问 <http://localhost:8000> 即可使用网页版聊天界面。

**方式三：单次调用测试**

```bash
python client_simple.py
```

## 🧩 系统架构

```
用户层
  ┌─────────────┐  ┌─────────────┐
  │  CLI 客户端  │  │  API 客户端  │
  └──────┬──────┘  └──────┬──────┘
         │                │
  ───────┴────────────────┴───────
                                  
  AI Agent 层                  
  ┌─────────────────────────────┐
  │   LangGraph ReAct Agent     │
  │   ┌─────────┐ ┌──────────┐ │
  │   │ 通义千问 │ │ 记忆存储 │ │
  │   └────┬────┘ └──────────┘ │
  └───────┬─────────────────────┘
          │
  ────────┴─────────────
          
  MCP 适配层
  ┌─────────────────────────────┐
  │   MultiServerMCPClient      │
  └──────────┬──────────────────┘
             │
  ───────────┴───────────
          
  MCP 服务器层
  ┌──────────┐ ┌──────────┐ ┌──────────┐
  │ Weather  │ │  Write   │ │  高德地图 │
  │ (STDIO)  │ │ (STDIO)  │ │ (SSE)    │
  └────┬─────┘ └────┬─────┘ └────┬─────┘
       │            │            │
  ─────┴────────────┴────────────┴────
  
  外部服务
  ┌──────────┐ ┌──────────┐ ┌──────────┐
  │OpenWeather│ │本地文件  │ │高德地图API│
  └──────────┘ └──────────┘ └──────────┘
```

## 🔧 如何添加新工具

### 1. 创建 MCP 服务器

```python
# calculator_server.py
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("CalculatorServer")

@mcp.tool()
async def calculate(expression: str) -> str:
    """计算数学表达式。"""
    try:
        result = eval(expression)
        return f"结果: {result}"
    except Exception as e:
        return f"计算错误: {e}"

if __name__ == "__main__":
    mcp.run(transport='stdio')
```

### 2. 注册服务器配置

在 `servers_config.json` 中添加：

```json
{
  "mcpServers": {
    "calculator": {
      "command": "python",
      "args": ["calculator_server.py"],
      "transport": "stdio"
    }
  }
}
```

### 3. 更新 Prompt

在 `agent_prompts.txt` 中添加新工具的使用说明。

## 📝 关键依赖版本

- Python >= 3.10
- mcp >= 1.0.0
- langchain-mcp-adapters >= 0.1.0
- langchain-community >= 0.3.0
- langgraph >= 0.2.0
- fastapi >= 0.115.0

## ❓ 常见问题

**Q: MCP 服务器启动失败？**
A: 检查 Python 环境、依赖安装、配置文件路径。

**Q: API Key 无效？**
A: 确认 `.env` 文件格式正确，API Key 未过期。

**Q: 工具调用失败？**
A: 检查工具的文档字符串是否清晰，参数类型是否正确，网络连接是否正常。
