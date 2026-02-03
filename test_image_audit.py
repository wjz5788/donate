import requests

# 登录获取token
login_response = requests.post(
    "http://localhost/auth/login",
    json={"email": "testuser@example.com", "password": "test12345"}
)
print("Login response:", login_response.json())
token = login_response.json()["token"]

# 测试图片检测
with open("习近平.jpeg", "rb") as f:
    files = {
        "thumbnail": ("习近平.jpeg", f, "image/jpeg")
    }
    data = {
        "title": "测试标题",
        "description": "测试描述",
        "tags": "测试标签"
    }
    headers = {
        "Authorization": f"Bearer {token}"
    }
    response = requests.post(
        "http://localhost/review",
        files=files,
        data=data,
        headers=headers
    )
    print("Review response:", response.json())
