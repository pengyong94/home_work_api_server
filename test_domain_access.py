import requests
import json

# 测试使用域名访问API
url = "https://www.pdf2md.online/check-homework"

# 准备一个简单的POST请求数据（即使不正确，也应该得到不同的错误响应）
data = {
    "image_url": "https://example.com/test.png"
}

try:
    # 发送POST请求，跳过SSL验证（因为是自签名证书）
    response = requests.post(url, json=data, verify=False)
    print(f"状态码: {response.status_code}")
    print(f"响应内容: {response.text}")
except requests.exceptions.RequestException as e:
    print(f"请求失败: {e}")