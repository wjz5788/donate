#!/usr/bin/env python3
"""
Slice Guard API 完整测试脚本
"""

import requests
import json
import sys

BASE_URL = "http://localhost:8787"

# 测试数据
TEST_EMAIL = "testuser123@example.com"
TEST_PASSWORD = "testpass123"
TEST_HANDLE = "@testuser123"

class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'

def print_header(text):
    print(f"\n{Colors.BLUE}{'='*60}{Colors.END}")
    print(f"{Colors.BLUE}{text}{Colors.END}")
    print(f"{Colors.BLUE}{'='*60}{Colors.END}")

def print_success(text):
    print(f"{Colors.GREEN}✓ {text}{Colors.END}")

def print_error(text):
    print(f"{Colors.RED}✗ {text}{Colors.END}")

def print_info(text):
    print(f"{Colors.YELLOW}ℹ {text}{Colors.END}")

class APITester:
    def __init__(self):
        self.token = None
        self.tests_passed = 0
        self.tests_failed = 0

    def test_root(self):
        """测试根路径"""
        print_header("测试 1: API 根路径")
        try:
            resp = requests.get(f"{BASE_URL}/")
            if resp.status_code == 200:
                data = resp.json()
                print_success(f"API 名称: {data.get('name')}")
                print_success(f"描述: {data.get('description')}")
                self.tests_passed += 1
                return True
            else:
                print_error(f"状态码: {resp.status_code}")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_register(self):
        """测试注册"""
        print_header("测试 2: 用户注册")
        try:
            resp = requests.post(
                f"{BASE_URL}/auth/register",
                json={
                    "email": TEST_EMAIL,
                    "password": TEST_PASSWORD,
                    "handle": TEST_HANDLE
                }
            )
            data = resp.json()
            if resp.status_code == 200 and data.get("ok"):
                print_success("注册成功")
                print_info(f"邮箱: {TEST_EMAIL}")
                print_info(f"Handle: {TEST_HANDLE}")
                self.tests_passed += 1
                return True
            else:
                print_error(f"注册失败: {data}")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_login_without_verify(self):
        """测试未验证用户登录"""
        print_header("测试 3: 未验证用户登录 (应该失败)")
        try:
            resp = requests.post(
                f"{BASE_URL}/auth/login",
                json={
                    "email": TEST_EMAIL,
                    "password": TEST_PASSWORD
                }
            )
            if resp.status_code == 401:
                print_success("未验证用户无法登录 (符合预期)")
                self.tests_passed += 1
                return True
            else:
                print_error(f"状态码: {resp.status_code}, 应该返回 401")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_login_after_verify(self):
        """测试已验证用户登录"""
        print_header("测试 4: 已验证用户登录")
        try:
            resp = requests.post(
                f"{BASE_URL}/auth/login",
                json={
                    "email": TEST_EMAIL,
                    "password": TEST_PASSWORD
                }
            )
            data = resp.json()
            if resp.status_code == 200 and data.get("token"):
                self.token = data["token"]
                print_success("登录成功")
                print_info(f"Token: {self.token[:30]}...")
                print_info(f"Handle: {data.get('handle')}")
                self.tests_passed += 1
                return True
            else:
                print_error(f"登录失败: {data}")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_review_normal(self):
        """测试正常内容审核"""
        print_header("测试 5: 正常内容审核 (应该通过)")
        if not self.token:
            print_error("没有登录令牌，跳过测试")
            self.tests_failed += 1
            return False

        try:
            with open("data/test_blue_diagonal.png", "rb") as f:
                resp = requests.post(
                    f"{BASE_URL}/review",
                    headers={"Authorization": f"Bearer {self.token}"},
                    data={
                        "title": "我的精彩视频",
                        "description": "这是一个很有趣的视频",
                        "tags": "funny,cat,pet"
                    },
                    files={"thumbnail": ("test.png", f, "image/png")}
                )
            data = resp.json()
            if resp.status_code == 200 and data.get("result") == "OK":
                print_success("审核通过")
                print_info(f"授权码: {data.get('code')}")
                self.tests_passed += 1
                return True
            else:
                print_error(f"审核失败: {data}")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_review_banned_text(self):
        """测试敏感词审核"""
        print_header("测试 6: 敏感词审核 (应该拒绝)")
        if not self.token:
            print_error("没有登录令牌，跳过测试")
            self.tests_failed += 1
            return False

        try:
            with open("data/test_blue_diagonal.png", "rb") as f:
                resp = requests.post(
                    f"{BASE_URL}/review",
                    headers={"Authorization": f"Bearer {self.token}"},
                    data={
                        "title": "这是一个骗局视频",
                        "description": "正常描述",
                        "tags": "test"
                    },
                    files={"thumbnail": ("test.png", f, "image/png")}
                )
            data = resp.json()
            if resp.status_code == 200 and data.get("result") == "NO":
                print_success("敏感词检测成功 (内容被拒绝)")
                self.tests_passed += 1
                return True
            else:
                print_error(f"应该返回 NO: {data}")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_review_banned_image(self):
        """测试禁止图片审核"""
        print_header("测试 7: 禁止图片审核 (应该拒绝)")
        if not self.token:
            print_error("没有登录令牌，跳过测试")
            self.tests_failed += 1
            return False

        try:
            with open("app/banned_avatars/banned_pattern.png", "rb") as f:
                resp = requests.post(
                    f"{BASE_URL}/review",
                    headers={"Authorization": f"Bearer {self.token}"},
                    data={
                        "title": "正常标题",
                        "description": "正常描述",
                        "tags": "test"
                    },
                    files={"thumbnail": ("banned.png", f, "image/png")}
                )
            data = resp.json()
            if resp.status_code == 200 and data.get("result") == "NO":
                print_success("禁止图片检测成功 (内容被拒绝)")
                self.tests_passed += 1
                return True
            else:
                print_error(f"应该返回 NO: {data}")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_review_no_auth(self):
        """测试未授权访问"""
        print_header("测试 8: 未授权访问 (应该失败)")
        try:
            with open("data/test_blue_diagonal.png", "rb") as f:
                resp = requests.post(
                    f"{BASE_URL}/review",
                    data={"title": "Test", "description": "Test"},
                    files={"thumbnail": ("test.png", f, "image/png")}
                )
            if resp.status_code == 403 or resp.status_code == 401:
                print_success("未授权访问被拒绝 (符合预期)")
                self.tests_passed += 1
                return True
            else:
                print_error(f"状态码: {resp.status_code}, 应该返回 401/403")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_wrong_password(self):
        """测试错误密码"""
        print_header("测试 9: 错误密码登录 (应该失败)")
        try:
            resp = requests.post(
                f"{BASE_URL}/auth/login",
                json={
                    "email": TEST_EMAIL,
                    "password": "wrongpassword"
                }
            )
            if resp.status_code == 401:
                print_success("错误密码被拒绝 (符合预期)")
                self.tests_passed += 1
                return True
            else:
                print_error(f"状态码: {resp.status_code}, 应该返回 401")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def test_docs(self):
        """测试文档页面"""
        print_header("测试 10: API 文档页面")
        try:
            resp = requests.get(f"{BASE_URL}/docs")
            if resp.status_code == 200 and "swagger" in resp.text.lower():
                print_success("Swagger UI 文档可访问")
                self.tests_passed += 1
                return True
            else:
                print_error("文档页面无法访问")
                self.tests_failed += 1
                return False
        except Exception as e:
            print_error(f"请求失败: {e}")
            self.tests_failed += 1
            return False

    def print_summary(self):
        """打印测试总结"""
        print_header("测试总结")
        total = self.tests_passed + self.tests_failed
        print(f"总测试数: {total}")
        print_success(f"通过: {self.tests_passed}")
        print_error(f"失败: {self.tests_failed}")
        if self.tests_failed == 0:
            print_success("所有测试通过！")
        else:
            print_error(f"通过率: {self.tests_passed/total*100:.1f}%")


def verify_user_in_db():
    """在数据库中直接验证用户 (模拟邮箱验证)"""
    import sqlite3
    import os

    db_path = "/Users/zhaomosheng/Desktop/up_txt/data/data.db"
    if not os.path.exists(db_path):
        print_error(f"数据库不存在: {db_path}")
        return False

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # 查找用户
        cursor.execute("SELECT id, email, verified FROM users WHERE email = ?", (TEST_EMAIL,))
        user = cursor.fetchone()

        if user:
            user_id, email, verified = user
            if verified == 0:
                # 验证用户
                cursor.execute("UPDATE users SET verified = 1 WHERE id = ?", (user_id,))
                conn.commit()
                print_success(f"用户 {email} 已验证")
            else:
                print_info(f"用户 {email} 已经是验证状态")
            conn.close()
            return True
        else:
            print_error(f"用户 {TEST_EMAIL} 不存在")
            conn.close()
            return False
    except Exception as e:
        print_error(f"数据库操作失败: {e}")
        return False


def main():
    print_header("Slice Guard API 测试开始")
    print_info(f"API 地址: {BASE_URL}")
    print_info(f"测试邮箱: {TEST_EMAIL}")

    tester = APITester()

    # 运行测试
    tester.test_root()
    tester.test_register()
    tester.test_login_without_verify()

    # 在数据库中验证用户 (模拟点击验证链接)
    print_header("模拟邮箱验证")
    if verify_user_in_db():
        print_success("邮箱验证完成")
    else:
        print_error("邮箱验证失败")

    tester.test_login_after_verify()
    tester.test_review_normal()
    tester.test_review_banned_text()
    tester.test_review_banned_image()
    tester.test_review_no_auth()
    tester.test_wrong_password()
    tester.test_docs()

    # 打印总结
    tester.print_summary()

    return tester.tests_failed == 0


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n测试被中断")
        sys.exit(1)
