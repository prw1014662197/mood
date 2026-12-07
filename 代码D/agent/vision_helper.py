# 代码D/agent/vision_helper.py
# -*- coding: utf-8 -*-
import cv2
import base64
import numpy as np
from openai import OpenAI
import shutil
from dotenv import load_dotenv
load_dotenv(find_dotenv(usecwd=True))
import os

QwenVL_KEY = os.getenv("QwenVL_API_KEY")
# 配置多模态大模型
VISION_CLIENT = OpenAI(
    api_key=QwenVL_KEY, 
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)

def extract_face_image(video_path, target_time_sec, bbox, output_dir="output"):
    """从原视频截取特定时间点、特定坐标的人脸 (兼容中文路径)"""
    
    # 1. 路径格式标准化 (Windows下将反斜杠替换为正斜杠，OpenCV读取更稳定)
    video_path = video_path.replace("\\", "/")
    
    if not os.path.exists(video_path):
        print(f"❌ 找不到视频文件: {video_path}")
        return None
        
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"❌ OpenCV 无法打开视频: {video_path}")
        return None

    fps = cap.get(cv2.CAP_PROP_FPS)
    
    # 2. 跳转到目标帧
    target_frame = int(target_time_sec * fps)
    cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
    ret, frame = cap.read()
    cap.release()
    
    if not ret: 
        print(f"❌ 无法读取第 {target_frame} 帧")
        return None
    
    # 3. 裁剪人脸
    x, y, w, h = bbox
    # 稍微放大边框，防止切掉下巴或额头
    pad = int(h * 0.15)
    x1, y1 = max(0, x - pad), max(0, y - pad)
    x2, y2 = min(frame.shape[1], x + w + pad), min(frame.shape[0], y + h + pad)
    face = frame[y1:y2, x1:x2]
    
    if face.size == 0:
        print("❌ 裁剪后的图片为空")
        return None

    # 4. 保存图片 (使用 imencode 兼容中文路径)
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, f"temp_face_{int(target_time_sec*10)}.jpg")
    
    try:
        # cv2.imencode 是专门用来处理包含中文路径的保存方式
        is_success, im_buf = cv2.imencode(".jpg", face)
        if is_success:
            im_buf.tofile(out_path)
            return out_path
        else:
            return None
    except Exception as e:
        print(f"❌ 保存截图失败: {e}")
        return None

def image_to_base64(image_path):
    """将图片转成 Base64 编码"""
    # 这里的读取路径也做一下反斜杠替换处理
    image_path = image_path.replace("\\", "/")
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def analyze_image_with_vision(image_path, emotion_label):
    """调用多模态模型复核情绪"""
    base64_img = image_to_base64(image_path)
    vision_prompt = f"这是门店监控截图。基础算法认为这个人的情绪是【{emotion_label}】。请仔细观察这张人脸，判断算法准不准？他到底是在笑、发呆、还是真的在生气/悲伤？请简短回答，字数不要超过50字。"
    
    try:
        response = VISION_CLIENT.chat.completions.create(
            model="qwen3-vl-plus", # 或者 qwen-vl-max，看你的预算
            messages=[
                {"role": "user", "content": [
                    {"type": "text", "text": vision_prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_img}"}}
                ]}
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"多模态模型调用失败: {e}"