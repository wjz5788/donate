#!/bin/bash

# 部署脚本 - 构建并部署到服务器

set -e

SERVER_IP="107.173.223.175"
SERVER_USER="root"
PROJECT_NAME="text-audit"
REMOTE_DIR="/opt/$PROJECT_NAME"

echo "=== 开始部署 ==="

# 1. 构建 Docker 镜像
echo ">>> 构建 Docker 镜像..."
docker build -t $PROJECT_NAME:latest .

# 2. 保存镜像
echo ">>> 保存镜像..."
docker save $PROJECT_NAME:latest | gzip > ${PROJECT_NAME}.tar.gz

# 3. 复制文件到服务器
echo ">>> 复制文件到服务器..."
scp ${PROJECT_NAME}.tar.gz docker-compose.yml .env $SERVER_USER@$SERVER_IP:$REMOTE_DIR/

# 4. 在服务器上加载并运行
echo ">>> 在服务器上部署..."
ssh $SERVER_USER@$SERVER_IP << EOF
  cd $REMOTE_DIR
  
  # 加载镜像
  docker load < ${PROJECT_NAME}.tar.gz
  
  # 停止旧容器
  docker-compose down || true
  
  # 启动新容器
  docker-compose up -d
  
  # 清理
  rm ${PROJECT_NAME}.tar.gz
  
  echo "部署完成！"
  docker ps | grep $PROJECT_NAME
EOF

# 5. 清理本地文件
rm ${PROJECT_NAME}.tar.gz

echo "=== 部署成功 ==="
echo "访问: http://$SERVER_IP:8000"
