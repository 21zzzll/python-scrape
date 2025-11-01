
import requests
import re
import csv

# 目标页面URL（返回包含 onclick="downloadPdf1('...')" 的HTML）
url = 'http://eid.csrc.gov.cn/202014/dtl-1265.html'

def fetch_html(target_url: str) -> str:
    session = requests.Session()
    headers = {
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/122.0.0.0 Safari/537.36'
        ),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Referer': target_url,
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
    }

    candidates = [target_url]
    if target_url.startswith('http://'):
        candidates.append('https://' + target_url[len('http://'):])

    last_error = None
    for u in candidates:
        try:
            resp = session.get(u, headers=headers, timeout=20, allow_redirects=True)
            if resp.status_code == 405:
                last_error = requests.HTTPError(f"405 for {u}")
                continue
            resp.raise_for_status()
            resp.encoding = resp.apparent_encoding or resp.encoding
            return resp.text
        except requests.RequestException as e:
            last_error = e
            continue
    raise last_error if last_error else RuntimeError('fetch_html failed')

html = fetch_html(url)

# 提取 onclick="downloadPdf1('第一个参数', ...)" 的第一个参数（下载链接）
pattern = r"onclick=\"downloadPdf1\('([^']+)'"
links = re.findall(pattern, html)

# 提取债券代码：匹配 <td>债券代码：<span>018003</span></td>
# 兼容可能的空白与换行
bond_code = ''
match = re.search(r"<td>\s*债券代码：\s*<span>\s*([0-9A-Za-z]+)\s*</span>\s*</td>", html, flags=re.IGNORECASE | re.DOTALL)
if match:
    bond_code = match.group(1).strip()

# 如只想要 PDF，可取消注释下一行进行过滤
# links = [u for u in links if u.lower().endswith('.pdf')]

for link in links:
    print(link)

# 将链接写入 CSV（UTF-8 带 BOM，便于 Excel 打开）
csv_path = 'links.csv'
with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['债券代码', '公告链接'])
    for link in links:
        writer.writerow([bond_code, link])
print(f'已写入 {len(links)} 条链接到 {csv_path}')