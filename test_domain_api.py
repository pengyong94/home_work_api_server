import requests
import json

def test_api_via_domain():
    """
    测试通过域名访问API
    """
    # API 的 HTTPS URL 地址 (使用配置的域名)
    api_url = "https://www.pdf2md.online/check-homework"
    
    # 构建一个简单的测试请求体
    payload = {
        "image_url": "https://pingtou-1315462893.cos.ap-guangzhou.myqcloud.com/cb8a2a62a81bcae6969e581eaee1a9fe.jpg?q-sign-algorithm=sha1&q-ak=AKIDJ7OWCMmnqJnD_ga07Xu0nMIVtuGPi1g75XvOL12cWPLKHxzydZDx01DDM1MWzIGV&q-sign-time=1755740770;1755744370&q-key-time=1755740770;1755744370&q-header-list=host&q-url-param-list=&q-signature=58d5ff873c770c3f1c66e3b72848ef7c2045bc72&x-cos-security-token=CpRuYb0sgFYMAkYN2tUiU5NjcNxLFDua8f7ee380cf4851cc18575275536c8342w7d7vkHfdxumIkqUW7sc3GmYh5-eSuPv2jN1orUM-QBh0IxrHgi-4t6TKFRzOnJhj8MbnXOYJzxuILi92rhSAXjvD98DR-_1mg8LYVoLwKxInF7HBlUKrCaqSAuNi5TwmIRjjlhGhTjPw5Ka1w6CslUQaBH_Trz9jJpBCenU-JX2EzZJVtfKlRec6Z9W4ub0RnDSzE_ufo1OblzSiWgbBVS62PTfrw7Zc3W1T3NZOPNQ-6fQ-yZGjeA0y8vNu3Jqoaj9Q5nxl0fw3gZmI74dPA"
    }
    
    print(f"正在向 {api_url} 发送HTTPS请求...")
    print(f"请求体: {json.dumps(payload, indent=2)}")
    
    try:
        # 发送 POST 请求，禁用SSL验证（仅用于测试自签名证书）
        response = requests.post(api_url, json=payload, timeout=60, verify=False)
        
        # 检查响应状态码
        response.raise_for_status()
        
        # 解析并打印 JSON 响应
        result = response.json()
        
        print("\n--- API 响应成功 ---")
        print(json.dumps(result, indent=4, ensure_ascii=False))
        
    except requests.exceptions.RequestException as e:
        print(f"\n--- 请求失败 ---")
        print(f"错误: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"响应状态码: {e.response.status_code}")
            print(f"响应内容: {e.response.text}")
    except json.JSONDecodeError:
        print("\n--- 响应解析失败 ---")
        print("无法将响应内容解析为JSON。")
        print(f"响应文本: {response.text}")

if __name__ == "__main__":
    test_api_via_domain()