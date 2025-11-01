import requests
import re
import json
from bs4 import BeautifulSoup

url = 'https://www.nhsa.gov.cn/col/col74/index.html?uid=2280&pageNum=2'
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) ...'}

response = requests.get(url, headers=headers)
response.encoding = 'utf-8'

# 用正则提取所有 CDATA 段内容
cdata_segments = re.findall(r'<!\[CDATA\[(.*?)\]\]>', response.text, re.S)

href_list = []
for segment in cdata_segments:
    soup = BeautifulSoup(segment, 'html.parser')
    spans = soup.find_all('span', class_='szqh-sp2')
    for span in spans:
        a = span.find('a')
        if a and a.get('href'):
            href_list.append(a['href'])

with open('links_2.json', 'w', encoding='utf-8') as f:
    json.dump(href_list, f, ensure_ascii=False, indent=2)

print('已保存到links.json，共', len(href_list), '个链接')