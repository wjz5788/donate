#!/bin/bash

# 在服务器上执行的部署脚本

set -e

PROJECT_NAME="text-audit"
APP_DIR="/opt/$PROJECT_NAME"

echo "=== 在服务器上部署 ==="

# 创建目录
mkdir -p $APP_DIR
cd $APP_DIR

# 检查 Docker 是否安装
if ! command -v docker &> /dev/null; then
    echo ">>> 安装 Docker..."
    apt-get update
    apt-get install -y docker.io docker-compose
    systemctl enable docker
    systemctl start docker
fi

# 写入 Dockerfile
cat > Dockerfile << 'DOCKERFILE_EOF'
# 构建前端
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# Python 后端
FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制后端代码
COPY app/ ./app/

# 复制前端构建产物到静态文件目录
COPY --from=frontend-builder /app/frontend/dist ./app/static

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
DOCKERFILE_EOF

# 写入 docker-compose.yml
cat > docker-compose.yml << 'COMPOSE_EOF'
version: '3.8'

services:
  app:
    build: .
    container_name: text-audit-app
    ports:
      - "8000:8000"
    environment:
      - GOOGLE_CLIENT_ID=${GOOGLE_CLIENT_ID}
      - GOOGLE_CLIENT_SECRET=${GOOGLE_CLIENT_SECRET}
      - GOOGLE_REDIRECT_URI=${GOOGLE_REDIRECT_URI}
      - JWT_SECRET=${JWT_SECRET}
      - JWT_EXPIRE_SECONDS=${JWT_EXPIRE_SECONDS:-604800}
      - ENV=${ENV:-prod}
      - FRONTEND_AFTER_LOGIN=${FRONTEND_AFTER_LOGIN:-/}
    volumes:
      - ./data:/app/data
    restart: unless-stopped
COMPOSE_EOF

echo ">>> 停止旧容器..."
docker-compose down 2>/dev/null || true

echo ">>> 构建新镜像..."
docker-compose build --no-cache

echo ">>> 启动服务..."
docker-compose up -d

echo ">>> 清理旧镜像..."
docker image prune -f

echo "=== 部署完成 ==="
echo ""
docker ps | grep $PROJECT_NAME
echo ""
echo "访问: http://$(curl -s ifconfig.me):8000"
