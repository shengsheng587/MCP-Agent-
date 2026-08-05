"""
MCP Agent API 服务器
- 提供 REST API 和 SSE 流式聊天接口
- 托管前端静态页面
"""
import os
import json
import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import (
    HTMLResponse, FileResponse, StreamingResponse, JSONResponse
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent
from langchain_community.chat_models.tongyi import ChatTongyi
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage

load_dotenv()

# ==================== 配置 ====================
MODEL = os.getenv("MODEL", "qwen-turbo")
SERVERS_CONFIG_PATH = "servers_config.json"
HOST = os.getenv("API_HOST", "0.0.0.0")
PORT = int(os.getenv("API_PORT", "8000"))

# 全局变量
agent = None
tools_list = []
tools_meta = []


# ==================== 数据模型 ====================

class ChatRequest(BaseModel):
    """聊天请求"""
    message: str = Field(..., min_length=1, max_length=2000, description="用户消息")
    thread_id: str = Field("default", description="对话会话ID")


class ChatResponse(BaseModel):
    """聊天响应"""
    content: str = Field(..., description="AI 响应内容")
    thread_id: str = Field(..., description="当前会话ID")


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = "healthy"
    model: str = ""
    tools_count: int = 0


class ToolInfo(BaseModel):
    """工具信息"""
    name: str
    description: str
    server: str = ""


class ToolsResponse(BaseModel):
    """工具列表响应"""
    tools: list[ToolInfo]
    total: int


# ==================== 工具函数 ====================

def load_servers_config() -> dict:
    """加载 MCP 服务器配置"""
    with open(SERVERS_CONFIG_PATH, 'r', encoding='utf-8') as f:
        config = json.load(f)
    return config.get("mcpServers", config)


def load_prompt() -> str:
    """加载 Agent 提示词"""
    try:
        with open("agent_prompts.txt", 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return "你是一个有用的AI助手，可以使用各种工具来帮助用户。"


# ==================== 应用生命周期 ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI 生命周期"""
    global agent, tools_list, tools_meta

    print("=" * 50)
    print("  MCP Agent API 服务启动中...")
    print("=" * 50)

    # 1. 读取配置
    servers_cfg = load_servers_config()
    prompt = load_prompt()
    print(f"  模型: {MODEL}")
    print(f"  服务器: {', '.join(servers_cfg.keys())}")

    # 2. 连接 MCP 服务器
    print("  正在连接 MCP 服务器...")
    try:
        mcp_client = MultiServerMCPClient(servers_cfg)
        tools = await mcp_client.get_tools()
        tools_list = tools
        tools_meta = [
            ToolInfo(
                name=t.name,
                description=t.description.split('\n')[0] if t.description else '',
                server=getattr(t, 'server_name', 'unknown')
            )
            for t in tools
        ]
        print(f"  -> 成功加载 {len(tools)} 个工具")
    except Exception as e:
        print(f"  -> 工具加载失败: {e}")
        tools = []
        tools_list = []
        tools_meta = []

    # 3. 初始化 Agent
    model = ChatTongyi(model=MODEL)
    # 使用内存记忆（重启后对话丢失）
    # 如需持久化，可改用 SqliteSaver: pip install langgraph-checkpoint-sqlite
    # from langgraph.checkpoint.sqlite import SqliteSaver
    # checkpointer = SqliteSaver.from_conn_string("mcp_agent.db")
    checkpointer = MemorySaver()
    agent = create_react_agent(
        model=model,
        tools=tools,
        prompt=prompt,
        checkpointer=checkpointer,
        name="mcp_agent"
    )

    print("\n  [OK] MCP Agent 服务启动完成！")
    print(f"  [WEB] http://{HOST}:{PORT}")
    print(f"  [API] http://{HOST}:{PORT}/docs")
    print("=" * 50)

    yield

    print("  服务已关闭。")


# ==================== FastAPI 应用 ====================

app = FastAPI(
    title="MCP Agent API",
    description="基于 MCP 和 LangGraph 的智能助手",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件（本地化的前端资源：tailwind / font-awesome / marked）
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ==================== API 路由 ====================

@app.get("/api/health", response_model=HealthResponse, tags=["基础"])
async def health_check():
    """健康检查"""
    return HealthResponse(
        status="healthy",
        model=MODEL,
        tools_count=len(tools_list)
    )


@app.get("/api/tools", response_model=ToolsResponse, tags=["基础"])
async def list_tools():
    """列出所有可用的 MCP 工具"""
    return ToolsResponse(tools=tools_meta, total=len(tools_meta))


@app.post("/api/chat", response_model=ChatResponse, tags=["对话"])
async def chat_endpoint(request: ChatRequest):
    """非流式聊天接口"""
    global agent
    if agent is None:
        raise HTTPException(status_code=503, detail="Agent 未初始化")

    try:
        result = await agent.ainvoke(
            {"messages": [HumanMessage(content=request.message)]},
            {"configurable": {"thread_id": request.thread_id}}
        )
        return ChatResponse(
            content=result["messages"][-1].content,
            thread_id=request.thread_id
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/chat/stream", tags=["对话"])
async def chat_stream_endpoint(request: ChatRequest):
    """
    流式聊天接口 (SSE)
    发送事件: token | tool_start | tool_end | done | error
    """
    global agent
    if agent is None:
        return JSONResponse(
            status_code=503,
            content={"detail": "Agent 未初始化"}
        )

    async def event_generator():
        """SSE 流式响应：从 ainvoke 结果中提取工具调用信息"""
        try:
            result = await agent.ainvoke(
                {"messages": [HumanMessage(content=request.message)]},
                {"configurable": {"thread_id": request.thread_id}}
            )

            msgs = result.get("messages", [])
            full_content = ""
            tool_seq = 0

            for m in msgs:
                try:
                    mtype = type(m).__name__

                    # AIMessage 包含工具调用指令
                    if mtype == "AIMessage":
                        tc_attr = getattr(m, "tool_calls", None)
                        if tc_attr:
                            for tc in tc_attr:
                                tool_seq += 1
                                tool_name = "tool"
                                tool_args = {}
                                if isinstance(tc, dict):
                                    tool_name = tc.get("name", "tool")
                                    tool_args = tc.get("args", {})
                                else:
                                    tool_name = getattr(tc, "name", "tool")
                                    tool_args = getattr(tc, "args", {})
                                yield f"event: message\ndata: {json.dumps({'type': 'tool_start', 'id': f'tool-{tool_seq}', 'tool': tool_name, 'args': tool_args})}\n\n"
                        elif m.content:
                            full_content = m.content or ""

                    # ToolMessage 包含工具返回结果
                    elif mtype == "ToolMessage":
                        content = m.content
                        txt = ""
                        if isinstance(content, list):
                            for item in content:
                                if isinstance(item, dict):
                                    txt = item.get("text", item.get("data", str(item)))
                                    if txt:
                                        break
                                elif hasattr(item, "text"):
                                    txt = item.text
                                    if txt:
                                        break
                        else:
                            txt = str(content)
                        tool_name = getattr(m, "name", "tool")
                        yield f"event: message\ndata: {json.dumps({'type': 'tool_end', 'id': f'tool-{tool_seq}', 'tool': tool_name, 'result': txt[:500]})}\n\n"
                except Exception:
                    pass  # 跳过单个消息处理错误

            # 模拟 token 流式效果
            if full_content:
                for i in range(0, len(full_content), 3):
                    yield f"event: message\ndata: {json.dumps({'type': 'token', 'content': full_content[i:i+3]})}\n\n"
                    await asyncio.sleep(0.01)

            yield f"event: message\ndata: {json.dumps({'type': 'done', 'content': full_content})}\n\n"

        except Exception as e:
            yield f"event: message\ndata: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


# ==================== 前端页面托管 ====================

# 优先寻找 index.html 的路径
HERE = os.path.dirname(os.path.abspath(__file__))
INDEX_PATH = os.path.join(HERE, "index.html")


@app.get("/", tags=["前端"])
async def serve_index():
    """提供前端页面"""
    if os.path.exists(INDEX_PATH):
        return HTMLResponse(content=open(INDEX_PATH, 'r', encoding='utf-8').read())
    return {"message": "MCP Agent API 运行中", "docs": "/docs"}


@app.get("/api/config", tags=["基础"])
async def get_config():
    """获取前端配置"""
    return {
        "model": MODEL,
        "tools_count": len(tools_list),
        "tools": [{"name": t.name, "description": t.description.split(chr(10))[0] if t.description else ""} for t in tools_list]
    }


# ==================== 文件管理 API ====================

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


class FileItem(BaseModel):
    name: str
    path: str
    size: int
    modified: str
    is_dir: bool = False


class FileListResponse(BaseModel):
    files: list[FileItem]
    total: int


@app.get("/api/files", response_model=FileListResponse, tags=["文件"])
async def list_files(path: str = ""):
    """列出 output 目录下的文件"""
    target = os.path.join(OUTPUT_DIR, path) if path else OUTPUT_DIR
    target = os.path.abspath(target)

    if not target.startswith(os.path.abspath(OUTPUT_DIR)):
        raise HTTPException(status_code=403, detail="Access denied")

    if not os.path.exists(target):
        os.makedirs(target, exist_ok=True)

    items = []
    try:
        for name in sorted(os.listdir(target)):
            full = os.path.join(target, name)
            is_dir = os.path.isdir(full)
            stat = os.stat(full)
            from datetime import datetime
            items.append(FileItem(
                name=name + "/" if is_dir else name,
                path=os.path.relpath(full, OUTPUT_DIR).replace("\\", "/"),
                size=stat.st_size if not is_dir else 0,
                modified=datetime.fromtimestamp(stat.st_mtime).strftime("%m-%d %H:%M"),
                is_dir=is_dir
            ))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return FileListResponse(files=items, total=len(items))


@app.get("/api/files/{filepath:path}", tags=["文件"])
async def read_file(filepath: str):
    """读取指定文件内容"""
    full = os.path.join(OUTPUT_DIR, filepath)
    full = os.path.abspath(full)

    if not full.startswith(os.path.abspath(OUTPUT_DIR)):
        raise HTTPException(status_code=403, detail="Access denied")
    if not os.path.exists(full) or not os.path.isfile(full):
        raise HTTPException(status_code=404, detail="File not found")

    try:
        with open(full, 'r', encoding='utf-8') as f:
            content = f.read()
        return {"name": os.path.basename(full), "path": filepath, "content": content, "size": len(content)}
    except UnicodeDecodeError:
        return {"name": os.path.basename(full), "path": filepath, "content": "[Binary file]", "size": os.path.getsize(full)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 启动入口 ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api_server:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_level="info"
    )
