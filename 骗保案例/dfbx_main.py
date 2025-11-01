import requests
import json
import csv
from bs4 import BeautifulSoup
import re
import time

# 读取链接列表
with open('links.json', 'r', encoding='utf-8') as f:
    links = json.load(f)

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.131 Safari/537.36'
}

results = []

print(f"总共 {len(links)} 个链接需要处理...")

for idx, url in enumerate(links, 1):
    try:
        print(f"正在处理第 {idx}/{len(links)} 个链接: {url[:50]}...")
        
        # 发送请求
        response = requests.get(url, headers=headers, timeout=10)
        response.encoding = 'utf-8'
        
        if response.status_code != 200:
            print(f"  错误：状态码 {response.status_code}")
            results.append({'链接': url, '文本内容': ''})
            continue
        
        # 使用BeautifulSoup解析HTML
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 移除所有script标签（JavaScript）
        for script in soup.find_all('script'):
            script.decompose()
        
        # 移除所有style标签（CSS样式）
        for style in soup.find_all('style'):
            style.decompose()
        
        # 移除所有style属性（内联样式）
        for tag in soup.find_all(True):
            if tag.has_attr('style'):
                del tag['style']
        
        # 获取所有文本内容
        body = soup.find('body')
        if body:
            # 使用get_text提取文本，不保留换行（使用空格作为分隔符）
            text_content = body.get_text(separator=' ', strip=True)
        else:
            # 如果没有body标签，直接从soup提取
            text_content = soup.get_text(separator=' ', strip=True)
        
        # 去除HTML注释
        text_content = re.sub(r'<!--.*?-->', '', text_content, flags=re.DOTALL)
        
        # 移除所有换行符和制表符
        text_content = re.sub(r'[\n\r\t]+', ' ', text_content)
        
        # 将多个连续空格替换为单个空格
        text_content = re.sub(r'\s+', ' ', text_content)
        
        # 去除首尾空格
        text_content = text_content.strip()
        
        # 添加到结果列表
        results.append({
            '链接': url,
            '文本内容': text_content
        })
        
        print(f"  成功提取文本内容（长度：{len(text_content)} 字符）")
        
        # 避免请求过快
        time.sleep(0.5)
        
    except Exception as e:
        print(f"  错误：处理链接时出错 - {str(e)}")
        results.append({'链接': url, '文本内容': ''})
        continue

# 保存为CSV文件
csv_filename = 'dfbx_extracted_text.csv'
with open(csv_filename, 'w', encoding='utf-8-sig', newline='') as f:
    # 使用utf-8-sig编码，这样Excel打开时不会乱码
    fieldnames = ['链接', '文本内容']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    
    # 写入表头
    writer.writeheader()
    
    # 写入数据
    for row in results:
        writer.writerow(row)

print(f'\n处理完成！共处理 {len(links)} 个链接，已保存到 {csv_filename}')