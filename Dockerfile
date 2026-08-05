# ===========================================
# MCP Agent — Docker 部署
# ===========================================
FROM python:3.12-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目代码
COPY . .

# 创建 output 目录
RUN mkdir -p output

# 暴露端口
EXPOSE 8000

# 启动服务
CMD ["uvicorn", "api_server:app", "--host", "0.0.0.0", "--port", "8000"]
