"""
文件读写 MCP 服务器
提供文件写入和读取功能
"""
import os
from mcp.server.fastmcp import FastMCP

# 初始化 MCP 服务器
mcp = FastMCP("WriteServer")

# 默认工作目录
WORK_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


@mcp.tool()
async def write_file(file_path: str, content: str) -> str:
    """
    将内容写入到指定文件中。如果文件已存在则覆盖。

    Args:
        file_path: 文件路径（相对路径或绝对路径）
        content: 要写入的文件内容

    Returns:
        操作结果信息
    """
    try:
        # 如果是相对路径，则基于工作目录
        if not os.path.isabs(file_path):
            # 确保 output 目录存在
            os.makedirs(WORK_DIR, exist_ok=True)
            full_path = os.path.join(WORK_DIR, file_path)
        else:
            full_path = file_path

        # 确保目标目录存在
        os.makedirs(os.path.dirname(os.path.abspath(full_path)), exist_ok=True)

        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)

        abs_path = os.path.abspath(full_path)
        return f"✅ 文件已成功写入!\n📁 路径: {abs_path}\n📏 大小: {len(content)} 字符"

    except PermissionError:
        return f"❌ 权限不足，无法写入文件: {file_path}"
    except Exception as e:
        return f"❌ 文件写入失败: {str(e)}"


@mcp.tool()
async def read_file(file_path: str) -> str:
    """
    读取指定文件的内容。

    Args:
        file_path: 文件路径（相对路径或绝对路径）

    Returns:
        文件内容
    """
    try:
        # 如果是相对路径，则基于工作目录
        if not os.path.isabs(file_path):
            full_path = os.path.join(WORK_DIR, file_path)
        else:
            full_path = file_path

        if not os.path.exists(full_path):
            return f"❌ 文件不存在: {full_path}"

        with open(full_path, 'r', encoding='utf-8') as f:
            content = f.read()

        return f"📄 文件内容 ({os.path.abspath(full_path)}):\n{'-' * 40}\n{content}\n{'-' * 40}"

    except PermissionError:
        return f"❌ 权限不足，无法读取文件: {file_path}"
    except Exception as e:
        return f"❌ 文件读取失败: {str(e)}"


@mcp.tool()
async def list_files(directory: str = "") -> str:
    """
    列出指定目录下的所有文件。

    Args:
        directory: 目录路径（为空时列出工作目录）

    Returns:
        文件列表
    """
    try:
        if not directory:
            target_dir = WORK_DIR
        elif not os.path.isabs(directory):
            target_dir = os.path.join(WORK_DIR, directory)
        else:
            target_dir = directory

        if not os.path.exists(target_dir):
            return f"❌ 目录不存在: {target_dir}"

        if not os.path.isdir(target_dir):
            return f"❌ 路径不是目录: {target_dir}"

        files = os.listdir(target_dir)
        if not files:
            return f"📁 目录为空: {target_dir}"

        result = [f"📁 目录内容 ({os.path.abspath(target_dir)}):"]
        for f in files:
            fpath = os.path.join(target_dir, f)
            ftype = "📄" if os.path.isfile(fpath) else "📂"
            size = os.path.getsize(fpath) if os.path.isfile(fpath) else 0
            result.append(f"  {ftype} {f} ({size} 字节)" if size else f"  {ftype} {f}")

        return "\n".join(result)

    except PermissionError:
        return f"❌ 权限不足，无法读取目录: {directory}"
    except Exception as e:
        return f"❌ 列出文件失败: {str(e)}"


if __name__ == "__main__":
    # 确保 output 目录存在
    os.makedirs(WORK_DIR, exist_ok=True)
    mcp.run(transport='stdio')
