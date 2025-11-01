import requests
import json
import re
import csv
from bs4 import BeautifulSoup
import time

# 读取链接列表
with open('links_2.json', 'r', encoding='utf-8') as f:
    links = json.load(f)

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.131 Safari/537.36'
}

results = []

print(f"总共 {len(links)} 个链接需要处理...")

for idx, link in enumerate(links, 1):
    try:
        print(f"正在处理第 {idx}/{len(links)} 个链接: {link[:50]}...")
        
        # 发送请求
        response = requests.get(link, headers=headers, timeout=10)
        response.encoding = 'utf-8'
        
        if response.status_code != 200:
            print(f"  警告：状态码 {response.status_code}")
            continue
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 提取标题 - 从 <div class="atricle-title"> 中提取
        title_div = soup.find('div', class_='atricle-title')
        if title_div:
            # 获取文本内容，去除HTML注释和空白
            title_text = title_div.get_text(strip=True)
            # 去除HTML注释标记（如果有的话）
            title_text = re.sub(r'<!--.*?-->', '', title_text, flags=re.DOTALL).strip()
        else:
            title_text = ""
        
        # 提取日期 - 从 <span class="wzy-rq">日期：2025-10-16</span> 中提取
        date_span = soup.find('span', class_='wzy-rq')
        date_text = ""
        if date_span:
            date_text = date_span.get_text(strip=True)
            # 提取日期部分（格式：日期：2025-10-16）
            date_match = re.search(r'(\d{4}-\d{1,2}-\d{1,2})', date_text)
            if date_match:
                date_text = date_match.group(1)
            else:
                # 如果没有匹配到，尝试提取"日期："之后的内容
                date_text = date_text.replace('日期：', '').replace('日期:', '').strip()
        
        # 提取内容 - 从 <div id="zoom"> 中提取，并拆分成案例
        content_div = soup.find('div', id='zoom')
        if content_div:
            # 找到所有段落标签
            paragraphs = content_div.find_all('p')
            
            current_case_title = ""
            current_case_content = ""
            
            for p in paragraphs:
                # 检查是否包含 <strong> 标签（案例标题）
                strong_tag = p.find('strong')
                if strong_tag:
                    # 如果已经有当前案例，先保存之前的案例
                    if current_case_title and current_case_content:
                        results.append({
                            '类型': '国家局曝光',
                            '名称': title_text,
                            '案例名': current_case_title,
                            '日期': date_text,
                            '内容': current_case_content.strip()
                        })
                        print(f"    提取案例：{current_case_title[:40]}...")
                    
                    # 开始新案例
                    current_case_title = strong_tag.get_text(strip=True)
                    # 清理标题：去除HTML注释和多余空白
                    current_case_title = re.sub(r'<!--.*?-->', '', current_case_title, flags=re.DOTALL).strip()
                    
                    # 提取该段落的其他文本（标题后面的内容）
                    p_text = p.get_text(strip=True)
                    # 移除标题部分，获取剩余内容
                    remaining_text = p_text.replace(current_case_title, '').strip()
                    
                    # 初始化当前案例内容
                    current_case_content = remaining_text if remaining_text else ""
                else:
                    # 普通段落，添加到当前案例内容
                    p_text = p.get_text(strip=True)
                    # 清理HTML注释
                    p_text = re.sub(r'<!--.*?-->', '', p_text, flags=re.DOTALL).strip()
                    if p_text:
                        if current_case_content:
                            current_case_content += "\n" + p_text
                        else:
                            current_case_content = p_text
            
            # 保存最后一个案例
            if current_case_title and current_case_content:
                results.append({
                    '类型': '国家局曝光',
                    '名称': title_text,
                    '案例名': current_case_title,
                    '日期': date_text,
                    '内容': current_case_content.strip()
                })
                print(f"    提取案例：{current_case_title[:40]}...")
            
            # 如果没有找到任何案例（可能格式不同），则保存整个内容
            if not current_case_title and not current_case_content:
                content_text = content_div.get_text(separator='\n', strip=True)
                content_text = re.sub(r'<!--.*?-->', '', content_text, flags=re.DOTALL).strip()
                content_text = re.sub(r'\n{3,}', '\n\n', content_text).strip()
                if content_text:
                    results.append({
                        '类型': '国家局曝光',
                        '名称': title_text,
                        '案例名': "",
                        '日期': date_text,
                        '内容': content_text
                    })
                    print(f"  未找到案例结构，保存完整内容")
        else:
            # 如果没有找到内容div，至少保存标题和日期
            results.append({
                '类型': '国家局曝光',
                '名称': title_text,
                '案例名': "",
                '日期': date_text,
                '内容': ""
            })
        
        print(f"  成功处理：标题={title_text[:30]}...，日期={date_text}，提取了 {len([r for r in results if r.get('日期') == date_text])} 个案例")
        
        # 避免请求过快
        time.sleep(0.5)
        
    except Exception as e:
        print(f"  错误：处理链接时出错 - {str(e)}")
        continue

# 保存为CSV文件
csv_filename = 'gjbx_data_2.csv'
with open(csv_filename, 'w', encoding='utf-8-sig', newline='') as f:
    # 使用utf-8-sig编码，这样Excel打开时不会乱码
    fieldnames = ['类型', '名称', '案例名', '日期', '内容']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    
    # 写入表头
    writer.writeheader()
    
    # 写入数据
    for row in results:
        writer.writerow(row)

print(f'\n处理完成！共提取 {len(results)} 条数据，已保存到 {csv_filename}')