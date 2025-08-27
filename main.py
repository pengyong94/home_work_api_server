import os
import json
import requests
import httpx
from openai import AsyncOpenAI
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, HttpUrl
from PIL import Image, ImageDraw
from io import BytesIO
from dotenv import load_dotenv
import logging
import uuid
import asyncio
from rapidfuzz import fuzz
from fastapi.staticfiles import StaticFiles # 导入 StaticFiles
import traceback
from logging.handlers import TimedRotatingFileHandler

# --- 腾讯云COS相关导入 ---
from qcloud_cos import CosConfig
from qcloud_cos import CosS3Client


# 日志目录和文件名
log_dir = "logs"
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, "app.log")

# 配置日志切片，按天分割，保留7天
handler = TimedRotatingFileHandler(log_file, when="D", interval=1, backupCount=7, encoding="utf-8")
formatter = logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s')
handler.setFormatter(formatter)

logging.basicConfig(
    level=logging.INFO,
    handlers=[handler],
)
logging.basicConfig(level=logging.INFO)

# --- 配置 ---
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

# 模拟开关
MOCK_API_CALLS = False 

# --- FastAPI 应用初始化 ---
app = FastAPI(
    title="智能算术作业检查 API (升级版)",
    description="一个API，用于接收图片URL，并行处理，使用模糊匹配检查算术错误，将结果上传至腾讯云COS。",
    version="2.0.0"
)

# --- Pydantic 模型定义 ---
class HomeworkCheckRequest(BaseModel):
    image_url: HttpUrl

class HomeworkCheckResponse(BaseModel):
    highlighted_image_url: str
    error_summary: str
    error_audio_url: str
    errors_found: list[dict]

# --- 服务客户端与辅助函数 ---

# 腾讯云COS客户端初始化
def get_cos_client():
    if not all([TENCENT_COS_SECRET_ID, TENCENT_COS_SECRET_KEY, TENCENT_COS_REGION, TENCENT_COS_BUCKET]):
        logging.warning("腾讯云COS配置不完整，将无法上传文件。")
        return None
    config = CosConfig(Region=TENCENT_COS_REGION, SecretId=TENCENT_COS_SECRET_ID, SecretKey=TENCENT_COS_SECRET_KEY)
    return CosS3Client(config)

async def upload_to_cos(file_bytes: bytes, file_name: str) -> str:
    """异步将文件字节上传到腾讯云COS并返回URL"""
    if MOCK_API_CALLS:
        # 在模拟模式下，我们将文件保存到本地并返回本地路径
        # 这需要你在本地运行一个静态文件服务器来访问它们
        os.makedirs("output_mock", exist_ok=True)
        # 确保文件名中的目录也存在
        local_path = os.path.join("output_mock", file_name)
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        with open(local_path, "wb") as f:
            f.write(file_bytes)
        logging.info(f"模拟上传: 文件已保存至 {local_path}")
        # 假设服务器运行在8009端口，并配置了静态目录
        return f"http://localhost:8009/output_mock/{file_name}"

    client = get_cos_client()
    if not client:
        raise HTTPException(status_code=500, detail="COS服务未正确配置")
    
    try:
        # 在事件循环中运行同步的SDK上传代码
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None, 
            lambda: client.put_object(
                Bucket=TENCENT_COS_BUCKET,
                Body=file_bytes,
                Key=file_name,
                StorageClass='MAZ_STANDARD',  # 使用多可用区存储类型
                ContentType='application/octet-stream'
            )
        )
        # 获取对象URL
        return client.get_object_url(Bucket=TENCENT_COS_BUCKET, Key=file_name)
    except Exception as e:
        logging.error(f"上传到COS时出错: {e}")
        raise HTTPException(status_code=500, detail="文件上传到COS失败")


async def analyze_image_for_errors(client: AsyncOpenAI, image_url: str) -> dict:
    """(异步) 使用通义千问VL模型分析图片中的算术错误。"""
    if MOCK_API_CALLS:
        await asyncio.sleep(0.5) # 模拟网络延迟
        return {
            "errors": ["23+15-12=26", "39-10+19=38"], # 视觉模型的结果
            "summary": "小朋友，你做错了两道题哦。第一道错题是23加15减12，正确答案应该是26。第二道错题是39减10加19，正确答案是48。请再仔细检查一下哦！"
        }
    try:
        prompt = """
        图片中是一个学生的算式作业，请你检查图中算式计算错误的内容。
        请严格以JSON格式返回，包含两个键：'errors' 和 'summary'。
        - 'errors' 的值是一个数组，每个元素是代表错误算式的字符串(例如 "5+5=11")。
        - 'summary' 的值是针对所有错误的分析总结字符串，语气要亲切，适合对小朋友说。
        如果没有任何错误，请让 'errors' 数组为空，并给出鼓励性的 'summary'。
        """
        logging.info(f"开始调用视觉理解API分析图片: {image_url}")
        response = await client.chat.completions.create(
            model="qwen-vl-plus",
            messages=[{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": str(image_url)}},
                {"type": "text", "text": prompt},
            ]}]
        )
        # 解析模型返回的JSON字符串
        result_text = response.choices[0].message.content
        logging.info(f"视觉理解API返回内容: {result_text}")
        
        # 添加健壮的JSON解析
        if not result_text:
            logging.error("视觉理解API返回空内容")
            raise ValueError("视觉理解API返回空内容")
            
        # 清理可能的Markdown包装
        result_text = result_text.strip()
        if result_text.startswith("```json"):
            result_text = result_text[7:]  # 移除 ```json
        if result_text.startswith("```"):
            result_text = result_text[3:]  # 移除 ```
        if result_text.endswith("```"):
            result_text = result_text[:-3]  # 移除 ```
            
        result_text = result_text.strip()
        logging.info(f"清理后的返回内容: {result_text}")
        
        # 尝试解析JSON
        try:
            result = json.loads(result_text)
            logging.info(f"成功解析视觉理解API返回结果: {result}")
            return result
        except json.JSONDecodeError as je:
            logging.error(f"JSON解析失败: {je}")
            logging.error(f"原始返回内容: {result_text}")
            raise ValueError(f"视觉理解API返回非JSON格式内容: {result_text}")
    except Exception as e:
        logging.error(f"调用视觉理解API时出错: {str(e)}")
        logging.error(f"错误详情: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"视觉理解服务调用失败: {str(e)}")

async def get_ocr_results(http_client: httpx.AsyncClient, image_url: str) -> list:
    """(异步) 使用TextIn OCR服务识别图片中的所有文字及其坐标。"""
    try:
        logging.info(f"开始下载图片进行OCR处理: {image_url}")
        response = await http_client.get(image_url)
        response.raise_for_status()
        image_bytes = response.content
        # logging.info(f"图片下载完成，大小: {len(image_bytes)} 字节")
        
        headers = {
            "x-ti-app-id": TEXTIN_APP_ID, 
            "x-ti-secret-code": TEXTIN_SECRET_CODE,
            "Content-Type": "application/octet-stream"
        }
        # 使用更通用的OCR接口
        ocr_api_url = "https://api.textin.com/ai/service/v1/pdf_to_markdown"
        logging.info("开始调用TextIn OCR服务...")
        # 发送POST请求，参数放在params中
        params = {
            "pdf_pwd": None,
            "dpi": 144,  # 设置dpi为144
            "page_start": 0,
            "page_count": 1000,  # 设置解析的页数为1000页
            "apply_document_tree": 0,
            "markdown_details": 1,
            "page_details": 0,  # 不包含页面细节信息
            "table_flavor": 'md',
            "get_image": 'none',
            "parse_mode": 'scan',  # 解析模式设为scan
        }
        response = await http_client.post(ocr_api_url, headers=headers, content=image_bytes, params=params, timeout=30)
        logging.info(f"OCR服务响应状态码: {response.status_code}")
        
        # 检查响应状态码
        if response.status_code != 200:
            error_text = response.text
            logging.error(f"OCR服务返回错误状态码: {response.status_code}, 错误内容: {error_text}")
            raise HTTPException(status_code=500, detail=f"OCR服务返回错误状态码: {response.status_code}, 错误内容: {error_text}")
        
        result = response.json()
        # logging.info(f"OCR服务返回结果: {result}")
        
        # 检查OCR服务是否返回错误
        if result.get('code') != 200:
            error_msg = result.get('message', '未知错误')
            logging.error(f"OCR服务返回错误: {error_msg}")
            raise HTTPException(status_code=500, detail=f"OCR服务返回错误: {error_msg}")
            
        # 提取OCR结果中的文字和位置信息
        ocr_results = []
        if result.get('code') == 200:
            details = result.get('result', {}).get('detail', [])
            for item in details:
                # 只处理包含数学公式的段落
                if (item.get('type') == 'paragraph' and 
                    'formula' in item.get('tags', []) and 
                    item.get('text') and 
                    item.get('position')):
                    
                    # 提取文本，移除多余的空格
                    text = item['text'].strip()
                    # 提取位置信息
                    position = item['position']
                    
                    # 处理包含多个公式的文本
                    # 使用 $ 分割文本，提取每个公式
                    formulas = text.split('$')
                    formulas = [f for f in formulas if f and not f.isspace()]
                    
                    for formula in formulas:
                        # 跳过不包含等号的文本
                        if '=' not in formula:
                            continue
                        
                        # 清理公式文本
                        formula = formula.strip()
                        if formula.endswith('⑳') or formula.endswith('⑲'):
                            formula = formula[:-1].strip()
                            
                        ocr_results.append({
                            "text": f"${formula}$",
                            "position": position
                        })
                        
        logging.info(f"提取的OCR结果数: {len(ocr_results)}")
        logging.info(f"OCR结果详情: {json.dumps(ocr_results, ensure_ascii=False, indent=2)}")
        return ocr_results
        
    except Exception as e:
        if isinstance(e, HTTPException):
            raise
        logging.error(f"OCR服务调用失败: {str(e)}")
        logging.error(f"错误详情: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"OCR服务调用失败: {str(e)}")

async def generate_tts_audio(http_client: httpx.AsyncClient, text: str) -> bytes:
    """(异步) 使用通义千问TTS服务将文本转换为语音文件字节。"""
    if MOCK_API_CALLS:
        await asyncio.sleep(0.5) # 模拟网络延迟
        return f"mock audio for: {text}".encode('utf-8')
    try:
        logging.info(f"开始生成TTS音频，文本内容: {text}")
        url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
        headers = {"Authorization": f"Bearer {DASHSCOPE_API_KEY}", "Content-Type": "application/json"}
        payload = {"model": "qwen-tts", "input": {"text": text}}
        response = await http_client.post(url, headers=headers, json=payload, timeout=30)
        logging.info(f"TTS服务响应状态码: {response.status_code}")
        response.raise_for_status()
        logging.info("TTS音频生成完成")
        return response.content
    except Exception as e:
        logging.error(f"TTS服务调用失败: {str(e)}")
        logging.error(f"错误详情: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"TTS服务调用失败: {str(e)}")

async def highlight_errors_on_image(image_bytes: bytes, error_positions: list) -> bytes:
    """在图片字节上根据坐标高亮显示错误，并返回处理后的图片字节。"""
    try:
        logging.info(f"开始处理图片高亮，错误位置数: {len(error_positions)}")
        img = Image.open(BytesIO(image_bytes)).convert("RGBA")
        overlay = Image.new("RGBA", img.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)
        for i, pos in enumerate(error_positions):
            logging.info(f"绘制第{i+1}个错误高亮区域: {pos}")
            draw.polygon(pos, fill=(255, 0, 0, 80), outline=(255, 0, 0, 120))
        combined = Image.alpha_composite(img, overlay).convert("RGB")
        
        output_buffer = BytesIO()
        combined.save(output_buffer, format="PNG")
        result_bytes = output_buffer.getvalue()
        logging.info(f"图片高亮处理完成，结果大小: {len(result_bytes)} 字节")
        return result_bytes
    except Exception as e:
        logging.error(f"图片处理失败: {str(e)}")
        logging.error(f"错误详情: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"图片处理失败: {str(e)}")

def normalize_text(text: str) -> str:
    """标准化文本，移除特殊字符和空格，便于比较。"""
    return ''.join(filter(str.isalnum, text))

def find_best_match(error_eq: str, ocr_results: list, threshold=60) -> dict | None:
    """使用模糊匹配在OCR结果中找到最接近的算式"""
    best_match = None
    highest_score = 0
    # 移除错误方程中的 $ 符号进行比较
    normalized_error_eq = normalize_text(error_eq.replace('$', ''))
    
    for item in ocr_results:
        text = item.get('text', '').replace('$', '')
        normalized_ocr_text = normalize_text(text)
        
        # 使用部分比率匹配以处理部分匹配的情况
        score = fuzz.partial_ratio(normalized_error_eq, normalized_ocr_text)
        
        logging.info(f"比较: '{normalized_error_eq}' vs '{normalized_ocr_text}' = {score}%")
        
        if score > highest_score:
            highest_score = score
            best_match = item
            
    if highest_score >= threshold:
        logging.info(f"模糊匹配成功: '{error_eq}' -> '{best_match['text']}' (相似度: {highest_score}%)")
        return best_match
    else:
        logging.warning(f"模糊匹配失败: 未能为 '{error_eq}' 找到相似度超过 {threshold}% 的匹配项。最高分: {highest_score}%")
        return None

# --- API 端点 ---
@app.post("/check-homework", response_model=HomeworkCheckResponse)
async def check_homework_endpoint(request: HomeworkCheckRequest):
    try:
        image_url = str(request.image_url)
        logging.info(f"开始处理图片: {image_url}")

        # 初始化异步客户端
        vision_client = AsyncOpenAI(api_key=DASHSCOPE_API_KEY, base_url="https://dashscope.aliyuncs.com/compatible-mode/v1")
        
        # 步骤 1: 调用视觉理解API
        logging.info("调用视觉理解API分析图片错误...")
        vision_result = await analyze_image_for_errors(vision_client, image_url)
        error_equations = vision_result.get("errors", [])
        summary_text = vision_result.get("summary", "未能生成总结。")
        logging.info(f"视觉理解API返回检查结果: {len(error_equations)}")

        if not error_equations:
            logging.info("未检测到错误，直接返回结果。")
            return HomeworkCheckResponse(highlighted_image_url=image_url, error_summary="太棒了，所有题目都做对了！", error_audio_url="", errors_found=[])

                # 步骤 2: 并行处理OCR和TTS
        async with httpx.AsyncClient() as http_client:
            logging.info("下载原始图片字节...")
            original_image_response = await http_client.get(image_url)
            original_image_response.raise_for_status()
            original_image_bytes = original_image_response.content

            logging.info("并行调用OCR和TTS服务...")
            ocr_task = get_ocr_results(http_client, image_url)
            tts_task = generate_tts_audio(http_client, summary_text)
            
            # 使用 return_exceptions=True 来捕获任务中的异常
            ocr_result, tts_result = await asyncio.gather(ocr_task, tts_task, return_exceptions=True)
            
            # 处理OCR结果或异常
            if isinstance(ocr_result, Exception):
                logging.error(f"OCR服务调用失败: {str(ocr_result)}")
                ocr_results = []  # 使用空列表继续处理
            else:
                ocr_results = ocr_result
                logging.info(f"OCR识别结果数: {len(ocr_results)}")
                
            # 处理TTS结果或异常
            if isinstance(tts_result, Exception):
                logging.error(f"TTS服务调用失败: {str(tts_result)}")
                # 使用默认音频内容继续处理
                tts_audio_bytes = b"default audio content"
            else:
                tts_audio_bytes = tts_result
                logging.info("TTS语音生成完成。")

        # 步骤 3: 使用模糊匹配找到错误位置
        logging.info("开始模糊匹配错误算式与OCR结果...")
        error_details = []
        for eq in error_equations:
            match = find_best_match(eq, ocr_results)
            if match:
                error_details.append(match)
        logging.info(f"成功定位错误算式数: {len(error_details)}")

        # 步骤 4: 在图片上高亮显示错误
        error_positions = [detail['position'] for detail in error_details if 'position' in detail]
        logging.info(f"高亮显示错误位置数: {len(error_positions)}")
        highlighted_image_bytes = await highlight_errors_on_image(original_image_bytes, error_positions)

        # 步骤 5: 并行上传文件到COS
        unique_id = uuid.uuid4()
        logging.info("开始并行上传高亮图片和语音到COS...")
        upload_image_task = upload_to_cos(highlighted_image_bytes, f"homework/highlighted_{unique_id}.png")
        upload_audio_task = upload_to_cos(tts_audio_bytes, f"homework/summary_{unique_id}.mp3")
        
        highlighted_url, audio_url = await asyncio.gather(upload_image_task, upload_audio_task)
        logging.info(f"图片已上传: {highlighted_url}")
        logging.info(f"语音已上传: {audio_url}")

        # 步骤 6: 构建并返回最终结果
        response_data = HomeworkCheckResponse(
            highlighted_image_url=highlighted_url,
            error_summary=summary_text,
            error_audio_url=audio_url,
            errors_found=error_details
        )
        logging.info("处理完成，返回结果。")
        return response_data
    except Exception as e:
        logging.error(f"处理作业检查请求时发生未预期的错误: {str(e)}")
        logging.error(f"错误详情: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"处理作业检查请求时发生错误: {str(e)}")

# --- 运行服务器 ---
if __name__ == "__main__":
    import uvicorn
    # 为了测试模拟COS上传，需要提供一个静态文件目录
    if MOCK_API_CALLS:
        app.mount("/output_mock", StaticFiles(directory="output_mock"), name="output_mock")
    uvicorn.run(app, host="0.0.0.0", port=8009) # 将端口修改为 8009



