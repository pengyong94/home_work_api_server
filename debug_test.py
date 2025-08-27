import os
import json
import requests
import httpx
from openai import AsyncOpenAI
from dotenv import load_dotenv
import logging
import asyncio
from qcloud_cos import CosConfig
from qcloud_cos import CosS3Client

# --- 配置 ---
logging.basicConfig(level=logging.INFO)
load_dotenv()

# --- API 密钥和应用ID ---
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY")
TEXTIN_APP_ID = os.getenv("TEXTIN_APP_ID")
TEXTIN_SECRET_CODE = os.getenv("TEXTIN_SECRET_CODE")

# --- 腾讯云COS配置 ---
TENCENT_COS_SECRET_ID = os.getenv("TENCENT_COS_SECRET_ID")
TENCENT_COS_SECRET_KEY = os.getenv("TENCENT_COS_SECRET_KEY")
TENCENT_COS_REGION = os.getenv("TENCENT_COS_REGION")
TENCENT_COS_BUCKET = os.getenv("TENCENT_COS_BUCKET")

def get_cos_client():
    if not all([TENCENT_COS_SECRET_ID, TENCENT_COS_SECRET_KEY, TENCENT_COS_REGION, TENCENT_COS_BUCKET]):
        logging.warning("腾讯云COS配置不完整，将无法上传文件。")
        return None
    config = CosConfig(Region=TENCENT_COS_REGION, SecretId=TENCENT_COS_SECRET_ID, SecretKey=TENCENT_COS_SECRET_KEY)
    return CosS3Client(config)

async def test_cos_upload():
    """测试COS上传功能"""
    print("测试COS上传功能...")
    
    # 创建一个简单的测试文件
    test_content = b"This is a test file for COS upload."
    file_name = "test/test_file.txt"
    
    client = get_cos_client()
    if not client:
        print("COS客户端未正确配置")
        return False
        
    try:
        # 上传文件
        response = client.put_object(
            Bucket=TENCENT_COS_BUCKET,
            Body=test_content,
            Key=file_name,
            StorageClass='MAZ_STANDARD',  # 使用多可用区存储类型
            ContentType='text/plain'
        )
        print(f"文件上传成功: {response}")
        
        # 获取文件URL
        url = client.get_object_url(Bucket=TENCENT_COS_BUCKET, Key=file_name)
        print(f"文件URL: {url}")
        
        # 验证文件是否可以访问
        response = requests.get(url)
        if response.status_code == 200:
            print("文件可访问")
            return True
        else:
            print(f"文件无法访问，状态码: {response.status_code}")
            return False
    except Exception as e:
        print(f"上传文件时出错: {e}")
        return False

async def test_vision_api():
    """测试视觉理解API"""
    print("测试视觉理解API...")
    
    # 测试图片URL
    image_url = "https://pingtou-1315462893.cos.ap-guangzhou.myqcloud.com/cb8a2a62a81bcae6969e581eaee1a9fe.jpg?q-sign-algorithm=sha1&q-ak=AKIDvRomMYmFYbbin3mK35lr_pbcK_k7BmZYHN_MZvWhes9RWSuziF-kG_1Abc7HKw8x&q-sign-time=1754896292;1754899892&q-key-time=1754896292;1754899892&q-header-list=host&q-url-param-list=&q-signature=624fe3f35d618d2aaf86bd9321cf7852d512beb1&x-cos-security-token=l06vXjntomUroZu67WmA6hroNz7Q335a604505eb2c8710f5a1909d1e1e515507PITOaS_uB65HSgrUcbmzfX3BJF2gIVajWElLQtyO5T5zjLmoezEC4jggX_q4rIoPhQ4gSMkOI3CrOJkAYbhZP60vFuOlHuqIzrVKrZDWbEeyV3QmFcXQwB_5rPry8P6UzDPt8X0vRWJvbknQb3IWF9ZNObdpYzK9GgSM0YjUL9AGZpOfp77HaElyNQhAHSVReA3DjJODYnXsY9G9Fx0PEJbq5YGk7C3zraVUIUCHeBjXBbz9TCM0tMGHxujl9kN2tSMRouI2I0m2x2ZjmTOieQ"
    
    try:
        vision_client = AsyncOpenAI(api_key=DASHSCOPE_API_KEY, base_url="https://dashscope.aliyuncs.com/compatible-mode/v1")
        prompt = """
        图片中是一个学生的算式作业，请你检查图中算式计算错误的内容。
        请严格以JSON格式返回，包含两个键：'errors' 和 'summary'。
        - 'errors' 的值是一个数组，每个元素是代表错误算式的字符串(例如 "5+5=11")。
        - 'summary' 的值是针对所有错误的分析总结字符串，语气要亲切，适合对小朋友说。
        如果没有任何错误，请让 'errors' 数组为空，并给出鼓励性的 'summary'。
        """
        response = await vision_client.chat.completions.create(
            model="qwen-vl-plus",
            messages=[{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": image_url}},
                {"type": "text", "text": prompt},
            ]}]
        )
        print(f"视觉API响应: {response}")
        result_text = response.choices[0].message.content
        print(f"结果文本: {result_text}")
        return True
    except Exception as e:
        print(f"视觉API调用失败: {e}")
        return False

async def main():
    print("开始测试...")
    
    # 测试COS上传
    cos_result = await test_cos_upload()
    print(f"COS上传测试结果: {'通过' if cos_result else '失败'}")
    
    # 测试视觉API
    vision_result = await test_vision_api()
    print(f"视觉API测试结果: {'通过' if vision_result else '失败'}")

if __name__ == "__main__":
    asyncio.run(main())