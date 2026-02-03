# Slice Guard 生产环境部署指南

## 系统要求

- Linux 服务器 (Ubuntu 20.04+ / CentOS 8+ / Debian 11+)
- Docker 20.10+
- Docker Compose 2.0+
- 域名 (可选但推荐)

## 快速部署

### 1. 服务器准备

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装 Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# 安装 Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

### 2. 上传项目

```bash
# 在本地打包项目
cd /Users/zhaomosheng/Desktop/up_txt
tar czf sliceguard.tar.gz app/ data/ docker-compose.prod.yml nginx/ .env.example

# 上传到服务器 (使用 scp 或 rsync)
scp sliceguard.tar.gz user@your-server:/opt/

# 在服务器上解压
ssh user@your-server
cd /opt
sudo mkdir -p sliceguard
cd sliceguard
sudo tar xzf ../sliceguard.tar.gz
```

### 3. 配置环境变量

```bash
# 复制示例配置
cp .env.example .env

# 编辑配置 (使用 nano 或 vim)
nano .env
```

必须修改的配置项：
- `APP_SECRET`: 随机字符串，用于签名
- `JWT_SECRET`: 随机字符串，用于 JWT
- `BASE_URL`: 你的域名
- `SMTP_*`: 邮件服务器配置

生成随机密钥：
```bash
openssl rand -hex 32
```

### 4. 配置 SSL 证书

#### 选项 A: 使用 Let's Encrypt (推荐)

```bash
# 安装 certbot
sudo apt install certbot

# 生成证书
sudo certbot certonly --standalone -d your-domain.com

# 复制证书
sudo mkdir -p /opt/sliceguard/nginx/ssl
sudo cp /etc/letsencrypt/live/your-domain.com/fullchain.pem /opt/sliceguard/nginx/ssl/cert.pem
sudo cp /etc/letsencrypt/live/your-domain.com/privkey.pem /opt/sliceguard/nginx/ssl/key.pem
```

#### 选项 B: 使用自签名证书 (测试用)

```bash
sudo mkdir -p /opt/sliceguard/nginx/ssl
sudo openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout /opt/sliceguard/nginx/ssl/key.pem \
  -out /opt/sliceguard/nginx/ssl/cert.pem \
  -subj "/C=US/ST=State/L=City/O=Organization/CN=your-domain.com"
```

### 5. 启动服务

```bash
cd /opt/sliceguard
sudo docker-compose -f docker-compose.prod.yml up -d
```

### 6. 验证部署

```bash
# 查看容器状态
sudo docker-compose -f docker-compose.prod.yml ps

# 查看日志
sudo docker-compose -f docker-compose.prod.yml logs -f app

# 测试 API
curl https://your-domain.com/
```

## 管理命令

```bash
# 查看日志
sudo docker-compose -f docker-compose.prod.yml logs -f

# 重启服务
sudo docker-compose -f docker-compose.prod.yml restart

# 更新代码后重建
sudo docker-compose -f docker-compose.prod.yml up -d --build

# 停止服务
sudo docker-compose -f docker-compose.prod.yml down

# 备份数据库
sudo cp /opt/sliceguard/data/data.db /opt/sliceguard/data/data.db.backup.$(date +%Y%m%d)

# 进入容器
sudo docker-compose -f docker-compose.prod.yml exec app sh
```

## 安全配置

### 防火墙设置

```bash
# 允许 HTTP/HTTPS
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# 允许 SSH (如果还没允许)
sudo ufw allow 22/tcp

# 启用防火墙
sudo ufw enable
```

### 自动更新 SSL 证书

创建定时任务：
```bash
sudo crontab -e
```

添加：
```
0 3 * * * certbot renew --quiet && cp /etc/letsencrypt/live/your-domain.com/*.pem /opt/sliceguard/nginx/ssl/ && docker-compose -f /opt/sliceguard/docker-compose.prod.yml restart nginx
```

## 故障排除

### 容器无法启动

```bash
# 查看详细日志
sudo docker-compose -f docker-compose.prod.yml logs app

# 检查端口占用
sudo netstat -tlnp | grep 80
```

### 数据库权限问题

```bash
# 修复权限
sudo chown -R 1000:1000 /opt/sliceguard/data
sudo chmod 755 /opt/sliceguard/data
```

### 邮件发送失败

检查 SMTP 配置：
```bash
# 测试 SMTP 连接
telnet smtp.gmail.com 587
```

## 性能优化

### 增加工作进程

编辑 `app/main.py`，在启动命令中添加 workers：

```dockerfile
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8787", "--workers", "4"]
```

### 使用 Redis 缓存 (可选)

对于高并发场景，可以添加 Redis 缓存会话和结果。

## 监控

### 使用 Docker Stats

```bash
sudo docker stats
```

### 使用 cAdvisor (可选)

```yaml
# 添加到 docker-compose.prod.yml
cadvisor:
  image: gcr.io/cadvisor/cadvisor:latest
  ports:
    - "8080:8080"
  volumes:
    - /:/rootfs:ro
    - /var/run:/var/run:ro
    - /sys:/sys:ro
    - /var/lib/docker/:/var/lib/docker:ro
```

## 更新部署

```bash
cd /opt/sliceguard

# 1. 拉取最新代码 (如果使用 git)
git pull

# 2. 备份数据
sudo cp data/data.db data/data.db.backup.$(date +%Y%m%d)

# 3. 重建并重启
sudo docker-compose -f docker-compose.prod.yml up -d --build

# 4. 验证
sudo docker-compose -f docker-compose.prod.yml ps
```

## 联系方式

遇到问题？请检查：
1. 日志文件
2. Docker 容器状态
3. 防火墙设置
4. SSL 证书有效期
