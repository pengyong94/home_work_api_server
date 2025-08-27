import requests
import json

def test_homework_checker_api():
    """
    一个用于测试算术作业检查API的简单脚本。
    """
    # API 的 URL 地址
    api_url = "http://localhost:8009/check-homework"
    
    # 需要检查的图片的 URL
    # 您可以替换成任何有效的图片链接
    test_image_url = "https://img.alicdn.com/imgextra/i4/O1CN01tO6j2v1sdo6eW9s5d_!!6000000005788-0-tps-2160-2880.jpg"
    
    # 构建请求体
    payload = {
        "image_url": test_image_url
    }
    
    print(f"正在向 {api_url} 发送请求...")
    print(f"请求体: {json.dumps(payload, indent=2)}")
    
    try:
        # 发送 POST 请求
        response = requests.post(api_url, json=payload, timeout=60) # 设置一个较长的超时时间
        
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

    except requests.exceptions.RequestException as e:
        print(f"\n--- 请求失败 ---")
        print(f"错误: {e}")
    except json.JSONDecodeError:
        print("\n--- 响应解析失败 ---")
        print("无法将响应内容解析为JSON。")
        print(f"响应文本: {response.text}")

if __name__ == "__main__":
    test_homework_checker_api()

