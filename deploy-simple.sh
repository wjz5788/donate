#!/bin/bash
# 简单部署 - 打包上传后服务器构建

SERVER="root@107.173.223.175"
APP_DIR="/opt/text-audit"

echo "=== 简单部署方案 ==="
echo ""
echo "步骤1: 打包代码（排除node_modules）..."

# 创建临时目录
TMP_DIR=$(mktemp -d)
mkdir -p $TMP_DIR/text-audit

# 复制必要文件
cp -r app requirements.txt Dockerfile docker-compose.yml .env $TMP_DIR/text-audit/ 2>/dev/null || true
cp -r frontend $TMP_DIR/text-audit/ 2>/dev/null || true

# 清理 frontend 中的 node_modules
rm -rf $TMP_DIR/text-audit/frontend/node_modules
rm -rf $TMP_DIR/text-audit/frontend/dist
rm -rf $TMP_DIR/text-audit/app/__pycache__

# 打包
cd $TMP_DIR
tar czf text-audit.tar.gz text-audit
cd -

echo "步骤2: 上传到服务器..."
scp $TMP_DIR/text-audit.tar.gz $SERVER:$APP_DIR/

# 清理临时目录
rm -rf $TMP_DIR

echo "步骤3: 在服务器上解压并部署..."
ssh $SERVER << EOF
  set -e
  mkdir -p $APP_DIR
  cd $APP_DIR
  
  # 解压
  tar xzf text-audit.tar.gz
  mv text-audit/* .
  rm -rf text-audit text-audit.tar.gz
  
  # 检查 Docker
  if ! command -v docker &> /dev/null; then
    echo "安装 Docker..."
    apt-get update > /dev/null 2>&1
    apt-get install -y docker.io docker-compose > /dev/null 2>&1
    systemctl enable docker > /dev/null 2>&1
    systemctl start docker > /dev/null 2>&1
  fi
  
  echo "构建并启动..."
  docker-compose down 2>/dev/null || true
  docker-compose up -d --build
  
  echo "清理..."
  docker image prune -f 2>/dev/null || true
  
  echo ""
  echo "=== 部署完成 ==="
  docker ps | grep text-audit
EOF

echo ""
echo "访问: http://107.173.223.175:8000"
