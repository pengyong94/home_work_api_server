import requests
import json

def test_homework_checker_api_https():
    """
    一个用于测试通过HTTPS对外提供的算术作业检查API的脚本。
    """
    # API 的 HTTPS URL 地址 (使用配置的域名)
    api_url = "https://www.pdf2md.online/check-homework"
    
    # 需要检查的图片的 URL
    test_image_url = "https://pingtou-1315462893.cos.ap-guangzhou.myqcloud.com/cb8a2a62a81bcae6969e581eaee1a9fe.jpg?q-sign-algorithm=sha1&q-ak=AKIDvRomMYmFYbbin3mK35lr_pbcK_k7BmZYHN_MZvWhes9RWSuziF-kG_1Abc7HKw8x&q-sign-time=1754896292;1754899892&q-key-time=1754896292;1754899892&q-header-list=host&q-url-param-list=&q-signature=624fe3f35d618d2aaf86bd9321cf7852d512beb1&x-cos-security-token=l06vXjntomUroZu67WmA6hroNz7Q335a604505eb2c8710f5a1909d1e1e515507PITOaS_uB65HSgrUcbmzfX3BJF2gIVajWElLQtyO5T5zjLmoezEC4jggX_q4rIoPhQ4gSMkOI3CrOJkAYbhZP60vFuOlHuqIzrVKrZDWbEeyV3QmFcXQwB_5rPry8P6UzDPt8X0vRWJvbknQb3IWF9ZNObdpYzK9GgSM0YjUL9AGZpOfp77HaElyNQhAHSVReA3DjJODYnXsY9G9Fx0PEJbq5YGk7C3zraVUIUCHeBjXBbz9TCM0tMGHxujl9kN2tSMRouI2I0m2x2ZjmTOieQ"
    
    # 构建请求体
    payload = {
        "image_url": test_image_url
    }
    
    print(f"正在向 {api_url} 发送HTTPS请求...")
    print(f"请求体: {json.dumps(payload, indent=2)}")
    
    try:
        # 发送 POST 请求，禁用SSL验证（仅用于测试自签名证书）
        # 在生产环境中应使用有效的SSL证书并启用验证
        response = requests.post(api_url, json=payload, timeout=60, verify=False)
        
        # 检查响应状态码
        response.raise_for_status()  # 如果状态码不是 2xx，将会抛出异常
        
        # 解析并打印 JSON 响应
        result = response.json()
        
        print("\n--- API 响应成功 ---")
        print(json.dumps(result, indent=4, ensure_ascii=False))
        
        print("\n--- 结果分析 ---")
        print(f"错误总结: {result.get('error_summary')}")
        print(f"高亮图片URL: {result.get('highlighted_image_url')}")
        print(f"错误语音URL: {result.get('error_audio_url')}")
        print(f"找到的错误详情 ({len(result.get('errors_found', []))}):")
        for error in result.get('errors_found', []):
            print(f"  - 文本: {error.get('text')}")
            
        # 验证返回的URL是否可访问
        print("\n--- 验证返回的URL ---")
        highlighted_image_url = result.get('highlighted_image_url')
        error_audio_url = result.get('error_audio_url')
        
        if highlighted_image_url:
            try:
                img_response = requests.get(highlighted_image_url, timeout=30, verify=False)
                img_response.raise_for_status()
                print(f"✓ 高亮图片URL可访问 (状态码: {img_response.status_code})")
            except requests.exceptions.RequestException as e:
                print(f"✗ 高亮图片URL无法访问: {e}")
                
        if error_audio_url:
            try:
                audio_response = requests.get(error_audio_url, timeout=30, verify=False)
                audio_response.raise_for_status()
                print(f"✓ 错误语音URL可访问 (状态码: {audio_response.status_code})")
            except requests.exceptions.RequestException as e:
                print(f"✗ 错误语音URL无法访问: {e}")

    except requests.exceptions.RequestException as e:
        print(f"\n--- 请求失败 ---")
        print(f"错误: {e}")
    except json.JSONDecodeError:
        print("\n--- 响应解析失败 ---")
        print("无法将响应内容解析为JSON。")
        print(f"响应文本: {response.text}")

if __name__ == "__main__":
    test_homework_checker_api_https()
