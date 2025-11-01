import requests
import csv
import sys
import io
import time
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0"
}

url = "https://xgzlyhd.samr.gov.cn/gjjly/message/getMessageList"
csv_filename = "留言数据_全部.csv"
fieldnames = ["留言标题", "留言内容", "留言时间", "留言人", "留言类型", "负责部门", "处理意见", "处理时间", "zj"]

all_items = []
total_pages = 49  # 根据第一次请求获得的总页数

for page in range(1, total_pages + 1):
    try:
        data = {
            "zs": "",
            "fzsj": None,
            "lybt": None,
            "clvj": "",
            "curPage": str(page),
            "endTime": "2025-10-31",
            "lynr": "",
            "startTime": "2024-08-01",
            "zj": ""
        }
        
        response = requests.post(url, json=data, headers=headers, timeout=10)
        result = response.json()
        
        if result.get("success") and result.get("data"):
            items = result["data"]["data"]
            all_items.extend(items)
            print(f"✓ 第 {page}/{total_pages} 页完成，获取 {len(items)} 条数据")
            
            # 每10页保存一次，防止意外丢失数据
            if page % 10 == 0:
                print(f"  → 已累计获取 {len(all_items)} 条数据，保存中...")
        else:
            print(f"✗ 第 {page} 页获取失败: {result}")
        
        # 延迟2秒，避免请求过快
        if page < total_pages:
            time.sleep(2)
            
    except Exception as e:
        print(f"✗ 第 {page} 页出错: {str(e)}")
        time.sleep(5)  # 出错后等待更长时间

# 写入CSV文件
with open(csv_filename, mode='w', encoding='utf-8-sig', newline='') as csvfile:
    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
    writer.writeheader()
    
    for item in all_items:
        writer.writerow({
            "留言标题": item.get("lybt", ""),
            "留言内容": item.get("lynr", ""),
            "留言时间": item.get("lysj", ""),
            "留言人": item.get("lyr", ""),
            "留言类型": item.get("cllx", ""),
            "负责部门": item.get("fzsjCn", ""),
            "处理意见": item.get("clyj", ""),
            "处理时间": item.get("clrq", ""),
            "zj": item.get("zj", "")
        })

print(f"\n✓ 全部完成！共导出 {len(all_items)} 条数据到 {csv_filename}")