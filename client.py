"""
CLI 交互式客户端 - MCP Agent 智能助手
支持多轮对话和多种工具调用
"""
import os
import sys
import json
import asyncio
from datetime import datetime
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent
from langchain_community.chat_models.tongyi import ChatTongyi
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage

load_dotenv()

# ==================== 配置 ====================
MODEL = os.getenv("MODEL", "qwen-plus")
SERVERS_CONFIG_PATH = "servers_config.json"


# ==================== 工具函数 ====================

def load_servers_config() -> dict:
    """加载 MCP 服务器配置"""
    try:
        with open(SERVERS_CONFIG_PATH, 'r', encoding='utf-8') as f:
            config = json.load(f)
        return config.get("mcpServers", config)
    except FileNotFoundError:
        print(f"❌ 配置文件 {SERVERS_CONFIG_PATH} 未找到")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"❌ 配置文件 {SERVERS_CONFIG_PATH} 格式错误")
        sys.exit(1)


def load_prompt() -> str:
    """加载 Agent 提示词"""
    try:
        with open("agent_prompts.txt", 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print("⚠️  agent_prompts.txt 未找到，使用默认提示词")
        return "你是一个有用的AI助手，可以使用各种工具来帮助用户。"


def clear_screen():
    """清屏"""
    os.system('cls' if os.name == 'nt' else 'clear')


def print_banner():
    """打印启动横幅"""
    print()
    print("╔══════════════════════════════════════════════════╗")
    print("║        🚀  MCP Agent 智能出行助手               ║")
    print("╠══════════════════════════════════════════════════╣")
    print(f"║  模型: {MODEL:<37}║")
    print(f"║  时间: {datetime.now().strftime('%Y-%m-%d %H:%M'):<37}║")
    print("╚══════════════════════════════════════════════════╝")
    print()


def print_help():
    """打印帮助信息"""
    print()
    print("📖 可用命令:")
    print("  ┌─────────────┬──────────────────────────────────┐")
    print("  │ quit/exit   │  退出对话                        │")
    print("  │ help        │  显示此帮助                      │")
    print("  │ clear       │  清屏                            │")
    print("  │ tools       │  显示已加载的工具                │")
    print("  │ new         │  开始新对话（重置记忆）          │")
    print("  └─────────────┴──────────────────────────────────┘")
    print()


# ==================== 主程序 ====================

async def run_chat_loop() -> None:
    """启动 MCP-Agent 聊天循环"""

    # 1. 加载配置
    servers_cfg = load_servers_config()
    prompt = load_prompt()

    clear_screen()
    print_banner()

    # 2. 连接 MCP 服务器并获取工具
    print("⏳ 正在连接 MCP 服务器...", flush=True)
    try:
        mcp_client = MultiServerMCPClient(servers_cfg)
        tools = await mcp_client.get_tools()
        print(f"✅ 已加载 {len(tools)} 个工具:")
        for t in tools:
            print(f"   🔹 {t.name}")
    except Exception as e:
        print(f"⚠️  工具加载部分失败: {e}")
        print("   Agent 仍可运行，但部分工具可能不可用")
        tools = []

    # 3. 初始化大模型
    model = ChatTongyi(model=MODEL)

    # 4. 构造 Agent（带记忆）
    checkpointer = MemorySaver()
    agent = create_react_agent(
        model=model,
        tools=tools,
        prompt=prompt,
        checkpointer=checkpointer
    )

    print("\n💬 对话已开始！输入 help 查看命令，quit 退出")
    print("─" * 50)

    thread_id = "1"

    # 5. CLI 聊天循环
    while True:
        try:
            user_input = input("\n👤 你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\n👋 再见！")
            return

        if not user_input:
            continue

        # 处理命令
        if user_input.lower() in ("quit", "exit"):
            print("\n👋 再见！")
            break
        elif user_input.lower() == "help":
            print_help()
            continue
        elif user_input.lower() == "clear":
            clear_screen()
            print_banner()
            continue
        elif user_input.lower() == "tools":
            print(f"\n🔧 已加载 {len(tools)} 个工具:")
            for i, t in enumerate(tools, 1):
                print(f"  {i}. {t.name}: {t.description}")
            continue
        elif user_input.lower() == "new":
            thread_id = str(int(thread_id) + 1) if thread_id.isdigit() else str(int(datetime.now().timestamp()))
            print(f"\n🔄 已开始新对话 (会话ID: {thread_id})")
            continue

        # 调用 Agent
        print("\n🤖 AI: ", end="", flush=True)

        try:
            result = await agent.ainvoke(
                {"messages": [HumanMessage(content=user_input)]},
                config={"configurable": {"thread_id": thread_id}}
            )

            response = result["messages"][-1].content
            print(response)

        except Exception as e:
            print(f"\n❌ 抱歉，处理您的请求时出错: {str(e)}")
            print("  请检查网络连接和 API Key 配置后重试")


def main():
    """入口函数"""
    try:
        asyncio.run(run_chat_loop())
    except KeyboardInterrupt:
        print("\n\n👋 再见！")
    except Exception as e:
        print(f"\n❌ 程序异常: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
