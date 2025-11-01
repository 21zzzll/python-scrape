import requests
import re
import json
from bs4 import BeautifulSoup
import csv
import time

# POST接口地址
url = 'https://www.nhsa.gov.cn/module/web/jpage/dataproxy.jsp'
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.131 Safari/537.36',
    'Content-Type': 'application/x-www-form-urlencoded'
}

# 改为存储字典列表，包含链接、名称、日期
data_list = []
page_size = 45  # 每批获取45条记录
total_records = 172  # 总记录数
start = 1

while start <= total_records:
    # 计算当前批次的结束记录号
    end = min(start + page_size - 1, total_records)
    
    # POST参数 - 包含所有必要的表单数据
    data = {
        'startrecord': start,
        'endrecord': end,
        'perpage': 15,
        'col': '1',
        'appid': '1',
        'webid': '1',
        'path': '/',
        'columnid': '75',
        'sourceContentType': '1',
        'unitid': '2374',
        'webname': '国家医疗保障局',
        'permissiontype': '0'
    }
    
    print(f"正在获取第 {start} 到 {end} 条记录...")
    
    # 发送POST请求
    response = requests.post(url, headers=headers, data=data)
    response.encoding = 'utf-8'
    
    # 关键：用正则提取所有 CDATA 段内容
    # 匹配 <record><![CDATA[...]]></record> 中的 CDATA 内容
    cdata_segments = re.findall(r'<record><!\[CDATA\[(.*?)\]\]></record>', response.text, re.S)
    
    current_batch_count = 0
    # 解析每个 CDATA 段
    for segment in cdata_segments:
        soup = BeautifulSoup(segment, 'html.parser')
        
        # 找到所有包含链接的span（szqh-sp2）
        spans_with_link = soup.find_all('span', class_='szqh-sp2')
        
        for span in spans_with_link:
            a = span.find('a')
            if a and a.get('href'):
                href = a['href']
                # 处理相对路径（如果需要）
                if href.startswith('/art/'):
                    href = 'http://www.nhsa.gov.cn' + href
                
                # 提取名称（标题）
                name = a.get_text(strip=True)
                
                # 查找对应的日期span（szqh-sp3），可能在同一个父元素中，或者相邻
                date_text = ""
                # 方法1：查找相邻的下一个span
                next_span = span.find_next_sibling('span', class_='szqh-sp3')
                if next_span:
                    date_text = next_span.get_text(strip=True)
                else:
                    # 方法2：查找父元素的相邻兄弟元素
                    parent = span.parent
                    if parent:
                        # 查找父元素的下一个兄弟元素中的szqh-sp3
                        next_sibling = parent.find_next_sibling()
                        if next_sibling:
                            date_span = next_sibling.find('span', class_='szqh-sp3')
                            if date_span:
                                date_text = date_span.get_text(strip=True)
                        # 如果还没找到，在当前段落的范围内查找
                        if not date_text:
                            # 在整个segment中查找与当前span最接近的szqh-sp3
                            all_date_spans = soup.find_all('span', class_='szqh-sp3')
                            # 尝试找到最近的一个（通过位置关系）
                            # 这里简化处理，如果找不到，就找第一个
                            if all_date_spans:
                                # 获取当前span的索引，尝试找到对应的日期
                                span_index = list(soup.find_all('span', class_='szqh-sp2')).index(span)
                                if span_index < len(all_date_spans):
                                    date_text = all_date_spans[span_index].get_text(strip=True)
                
                # 添加到列表
                data_list.append({
                    '链接': href,
                    '名称': name,
                    '日期': date_text
                })
                current_batch_count += 1
    
    print(f"本批次获取到 {current_batch_count} 条记录")
    
    if current_batch_count == 0:
        print(f"警告：第 {start}-{end} 批没有获取到数据")
        print(f"找到 {len(cdata_segments)} 个CDATA段")
    
    # 更新start，准备获取下一批
    start = end + 1
    
    # 避免请求过快，添加延迟
    time.sleep(1)

# 保存所有数据到CSV
csv_filename = 'dfbx_data.csv'
with open(csv_filename, 'w', encoding='utf-8-sig', newline='') as f:
    # 使用utf-8-sig编码，这样Excel打开时不会乱码
    fieldnames = ['链接', '名称', '日期']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    
    # 写入表头
    writer.writeheader()
    
    # 写入数据
    for row in data_list:
        writer.writerow(row)

print(f'\n总共获取到 {len(data_list)} 条记录（预期 {total_records} 条），已保存到 {csv_filename}')
print(f'每条记录包含：链接、名称、日期')