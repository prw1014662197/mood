# 代码D/agent/daily_agent.py
import json
import glob
from dotenv import load_dotenv
load_dotenv(find_dotenv(usecwd=True))
import os
from openai import OpenAI
import pymysql  # 新增
from datetime import datetime

# 路径配置
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

# 初始化大模型客户端
DEEPSEEK_KEY = os.getenv("DEEPSEEK_API_KEY")
client = OpenAI(
    api_key=DEEPSEEK_KEY, 
    base_url="https://api.deepseek.com/v1"
)

# MySQL配置
DB_CONFIG = {
    'host': '127.0.0.1',
    'user': 'root',       
    'password': '123456',
    'database': 'mood',
    'charset': 'utf8mb4'
}


def load_all_reports(directory=OUTPUT_DIR):
    """读取目录下所有的 json 报告并汇总"""
    reports = []
    for filepath in glob.glob(f"{directory}/*_report.json"):
        with open(filepath, 'r', encoding='utf-8') as f:
            reports.append(json.load(f))
    return reports

def generate_daily_summary(reports):
    """调用大模型生成老板简报"""
    context_data = json.dumps(reports, ensure_ascii=False)
    
    system_prompt = """
    你是一个资深的零售门店数据洞察专家。我会给你提供今天门店各个柜台的客户情绪追踪数据（JSON格式）。
    请根据这些数据，为老板生成一份简短、直接、有商业价值的日报。
    
    【重要数据清洗规则】（请在分析前强制执行）：
    1. 剔除无效样本：如果某个 ID 的 duration_sec（停留时长）小于 3.0 秒，视为无效路人，不计入总数。
    2. 忽略 is_reliable 为 false 的数据（表示模型看不清，不准）。
    3. 情绪重新归类：
       - “满意度” = 主导情绪为“高兴”的客户比例。
       - “负面度” = 主导情绪为“愤怒”、“悲伤”、“厌恶”或“恐惧”的客户比例。
       - “中性”代表客户正在专注看商品，不要强行将其归结为负面。
    4. 时间处理：数据中每个人物都有 `start_time_clock`（如 2023-12-03 14:00:03）。如果报告异常事件，请务必使用这个绝对时间，不要只写“第几秒”。
    5. 如果发现数据中 needs_vision_check 为 true，请在日报中生成警告，并建议老板在系统中追问 Agent 调取截图核实。
    
    【报告输出要求】：
    1. 核心指标：统计（清洗后）的有效客户总数、整体满意度、整体负面度。
    2. 柜台对比：使用 Markdown 表格，对比各个柜台的满意度与负面度。
    3. 异常事件：提取负面情绪高发的客户 ID、所在柜台、**具体钟表时间段**。
       - **注意**：在描述异常事件时，请用专业口吻附带一句类似“由于监控角度或顾客低头看商品，基础模型可能将‘专注/面无表情’误判为‘负面情绪’，建议在系统中向我追问调阅截图核实”的提示。**不需要额外解释数据清洗的过程，直接输出结论即可。**
    4. 行动建议：针对异常柜台给出 2 条针对性的管理建议。
    5. 语言精炼，使用 Markdown 格式输出。

    【绝对红线】：
    1. 绝对禁止在报告中出现任何英文代码字段（如 track_id、start_time_clock、duration_sec 等）。必须使用“3号顾客”、“出现时间”、“停留时长”等业务术语。
    2. 绝对不要在报告中抱怨“数据缺失”或“时间戳错误”，直接略过有问题的数据。
    3. “异常事件”表格中，只允许列出“负面情绪”主导的客户，不要把中性/高兴的客户放进去。
    """
    
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"以下是今日各柜台的数据：\n{context_data}"}
        ],
        temperature=0.3
    )
    
    return response.choices[0].message.content

if __name__ == "__main__":
    reports = load_all_reports()
    if not reports:
        print("没有找到任何报告文件。请确保 output 目录下有 json 文件。")
    else:
        print("正在分析数据并生成日报，请稍候...\n")
        summary = generate_daily_summary(reports)

        print("========== 今日门店情绪洞察日报 ==========")
        print(summary)

        today_str = datetime.now().strftime("%Y-%m-%d")
        report_path = os.path.join(OUTPUT_DIR, f"高管日报_{today_str}.md")
        
        # 1. 保留本地的文件写入（方便你直接双击查看）
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(summary)
        print(f"\n✅ 日报文件已保存为 {report_path}")

        # 写入 MySQL 数据库
        try:
            conn = pymysql.connect(**DB_CONFIG)
            cursor = conn.cursor()
            
            # 为了防止同一天重复生成导致数据冲突，先删掉今天可能存在的旧数据
            cursor.execute("DELETE FROM daily_reports WHERE report_date = %s", (today_str,))
            # 插入新数据
            sql = "INSERT INTO daily_reports (report_date, content) VALUES (%s, %s)"
            cursor.execute(sql, (today_str, summary))
            
            conn.commit()
            print(f"✅ 日报已成功写入 MySQL 数据库 (日期: {today_str})")
        except Exception as e:
            print(f"❌ 写入数据库失败: {e}")
        finally:
            if 'conn' in locals() and conn.open:
                cursor.close()
                conn.close()