#!/bin/bash
# 快速部署脚本 - 直接在服务器上构建

SERVER="root@107.173.223.175"
APP_DIR="/opt/text-audit"

echo "=== 快速部署到服务器 ==="

# 在服务器上执行部署
ssh $SERVER << 'REMOTE_SCRIPT'
set -e

APP_DIR="/opt/text-audit"
mkdir -p $APP_DIR
cd $APP_DIR

# 安装 Docker（如果未安装）
if ! command -v docker &> /dev/null; then
    echo ">>> 安装 Docker..."
    apt-get update > /dev/null 2>&1
    apt-get install -y docker.io docker-compose > /dev/null 2>&1
    systemctl enable docker > /dev/null 2>&1
    systemctl start docker > /dev/null 2>&1
    echo "Docker 安装完成"
fi

# 创建必要的文件
echo ">>> 创建项目文件..."

# requirements.txt
cat > requirements.txt << 'EOF'
fastapi==0.110.0
uvicorn[standard]==0.27.1
httpx==0.27.0
python-jose[cryptography]==3.3.0
python-multipart==0.0.9
pydantic==2.6.4
pydantic[email]==2.6.4
passlib[bcrypt]==1.7.4
PyYAML==6.0.1
Pillow==10.2.0
ImageHash==4.3.1
python-dotenv==1.0.1
EOF

# Dockerfile
cat > Dockerfile << 'EOF'
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./app/
COPY --from=frontend-builder /app/frontend/dist ./app/static
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
EOF

# docker-compose.yml  
cat > docker-compose.yml << 'EOF'
version: '3.8'
services:
  app:
    build: .
    container_name: text-audit-app
    ports:
      - "8000:8000"
    env_file:
      - .env
    volumes:
      - ./data:/app/data
    restart: unless-stopped
EOF

echo ">>> 准备完成，等待代码上传..."
echo "请手动上传代码到 $APP_DIR，然后运行:"
echo "  cd $APP_DIR && docker-compose up -d --build"

REMOTE_SCRIPT

echo ""
echo "=== 服务器准备完成 ==="
echo "现在上传代码文件..."
