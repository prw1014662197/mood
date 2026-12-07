# 代码D/agent/chat_agent.py
import json
import glob
from dotenv import load_dotenv
load_dotenv(find_dotenv(usecwd=True))
import os
import re
from openai import OpenAI
from vision_helper import extract_face_image, analyze_image_with_vision

# 路径配置
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
VIDEO_DIR = os.path.join(BASE_DIR, "pro_video", "video")

DEEPSEEK_KEY = os.getenv("DEEPSEEK_API_KEY")

TEXT_CLIENT = OpenAI(
    api_key=DEEPSEEK_KEY, 
    base_url="https://api.deepseek.com/v1"
)

def load_all_reports(directory=OUTPUT_DIR):
    reports = []
    for filepath in glob.glob(f"{directory}/*_report.json"):
        with open(filepath, 'r', encoding='utf-8') as f:
            reports.append(json.load(f))
    return reports

def chat_with_boss():
    reports = load_all_reports()
    if not reports:
        print("没有找到 JSON 报告数据。请先运行视频处理脚本。")
        return

    context_data = json.dumps(reports, ensure_ascii=False)

    system_prompt = f"""
    你是一个门店数据助手。这是今天的数据：\n{context_data}\n
    
    【截图指令规则】（极度重要）：
    1. 如果老板询问的是“整体情况”、“满意度”等宏观问题，你**绝对不要**输出截图指令，只做文字总结。
    2. 数据里的 `start_time_clock` 是绝对时间。如果老板问“这是几点”，请提取该时间并告诉他。
    3. 只有当老板明确提到了“具体的 ID”、或者追问了“这几个悲伤/高兴的人为什么会这样、长啥样、看看画面”，你才输出截图指令。
    4. 截图指令的格式必须是（可以输出多条，时间点使用 `start_relative_sec` 附近的值，比如加个 1.0 秒）：
       [CALL_VISION: 柜台名, ID号, 相对秒数]
       例如：[CALL_VISION: 柜台3, 3, 3.5]
    """
    
    messages = [{"role": "system", "content": system_prompt}]
    print("\n==============================================")
    print("老板您好！您可以问我今日数据，或者让我调取具体 ID 的画面。")
    print("输入 '退出' 结束对话。")
    print("==============================================")

    while True:
        q = input("\n老板: ")
        if q == '退出': break
        
        messages.append({"role": "user", "content": q})
        
        try:
            # 1. 文本大模型思考
            response = TEXT_CLIENT.chat.completions.create(
                model="deepseek-chat",
                messages=messages
            )
            ans = response.choices[0].message.content
        except Exception as e:
            print(f"\n[大模型调用失败: {e}]")
            continue
        
        # 2. 拦截指令，触发多模态（支持解析多个人）
        if "[CALL_VISION:" in ans:
            # 正则匹配所有指令，格式如 [CALL_VISION: 柜台3, 3, 3.5]
            instructions = re.findall(r"\[CALL_VISION:\s*([^,\]]+),\s*([^,\]]+),\s*([^\]]+)\]", ans)
            
            for cab, target_id, target_time in instructions:
                cab, target_id, target_time = cab.strip(), target_id.strip(), target_time.strip()
                print(f"\n[系统执行：调取 {cab} - ID{target_id} - 第{target_time}秒 的画面进行视觉复核]")
                
                # 找对应的 JSON 数据以获取 Bbox
                target_data = None
                for rep in reports:
                    if rep["video"] == cab:
                        for p in rep["persons"]:
                            if p["track_id"] == target_id:
                                target_data = p
                                break
                
                if target_data and "bbox" in target_data:
                    video_path = os.path.join(VIDEO_DIR, f"{cab}.mp4") # 确保视频名与 JSON 的 video 字段匹配
                    
                    try:
                        img_path = extract_face_image(video_path, float(target_time), target_data["bbox"])
                        if img_path:
                            vision_ans = analyze_image_with_vision(img_path, target_data["dominant_emotion"])
                            print(f"🤖 视觉复核结论 (ID{target_id}): {vision_ans}")
                            os.remove(img_path) # 清理临时图片
                        else:
                            print(f"❌ [截图失败] 视频帧读取异常。")
                    except Exception as e:
                        print(f"❌ [视觉分析失败] {e}")
                else:
                    print(f"❌ [数据缺失] 未找到 ID{target_id} 的坐标信息。")
            
            # 删掉文本中的特殊指令，防止老板看到乱码
            ans = re.sub(r"\[CALL_VISION:[^\]]+\]", "", ans).strip()
            
        print(f"\n助手: {ans}")
        messages.append({"role": "assistant", "content": ans})

if __name__ == "__main__":
    chat_with_boss()