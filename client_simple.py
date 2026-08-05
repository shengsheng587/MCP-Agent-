"""
单次调用示例 - 快速测试 MCP Agent
"""
import os
import json
import asyncio
from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent
from langchain_community.chat_models.tongyi import ChatTongyi
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage

load_dotenv()

# 配置
MODEL = os.getenv("MODEL", "qwen-plus")
SERVERS_CONFIG_PATH = "servers_config.json"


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


async def main():
    """单次查询示例"""
    servers_cfg = load_servers_config()
    prompt = load_prompt()

    print("=" * 60)
    print("🚀 MCP Agent 单次调用示例")
    print("=" * 60)
    print(f"📋 模型: {MODEL}")
    print(f"🔧 工具服务器: {', '.join(servers_cfg.keys())}")
    print("=" * 60)

    print("\n⏳ 正在连接 MCP 服务器...")

    try:
        mcp_client = MultiServerMCPClient(servers_cfg)
        tools = await mcp_client.get_tools()
        print(f"✅ 已加载 {len(tools)} 个工具:\n")
        for t in tools:
            print(f"   🔹 {t.name}: {t.description[:80]}...")
    except Exception as e:
        print(f"⚠️  工具加载部分失败: {e}")
        tools = []

    # 初始化模型和 Agent
    model = ChatTongyi(model=MODEL)
    checkpointer = MemorySaver()

    agent = create_react_agent(
        model=model,
        tools=tools,
        prompt=prompt,
        checkpointer=checkpointer
    )

    # 示例查询
    test_queries = [
        "北京今天天气怎么样？",
    ]

    for query in test_queries:
        print(f"\n{'=' * 60}")
        print(f"👤 用户: {query}")
        print(f"{'=' * 60}\n")

        result = await agent.ainvoke(
            {"messages": [HumanMessage(content=query)]},
            config={"configurable": {"thread_id": "test-session"}}
        )

        print(f"🤖 AI: {result['messages'][-1].content}")

    print(f"\n{'=' * 60}")
    print("✅ 测试完成！")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    asyncio.run(main())
