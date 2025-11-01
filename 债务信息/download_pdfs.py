import os
import csv
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from time import time
import re

# 配置
PDF_CSV = 's_pdf_links.csv'  # 输入文件，格式为：公告名称, 公告链接
OUT_DIR = 'pdfs'  # 输出文件夹
FAIL_CSV = 'failed_pdfs.csv'
CONCURRENCY = 15
TIMEOUT = 30

def sanitize_filename(name):
    """ 清理非法文件名字符，并去除两端空白 """
    s = re.sub(r'[\\\\/:*?"<>|]', '_', name)  # 替换Windows非法字符为下划线
    s = s.strip()
    return s or 'unnamed'

def download_pdf(row):
    name, url = row[0], row[1]
    filename = sanitize_filename(name) + '.pdf'
    out_path = os.path.join(OUT_DIR, filename)
    # 文件已存在则跳过
    if os.path.exists(out_path):
        return True, url, None
    try:
        r = requests.get(url, timeout=TIMEOUT)
        r.raise_for_status()
        with open(out_path, 'wb') as f:
            f.write(r.content)
        return True, url, None
    except Exception as e:
        return False, url, str(e)

def main():
    if not os.path.exists(OUT_DIR):
        os.makedirs(OUT_DIR)
    tasks = []
    with open(PDF_CSV, newline='', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        header = next(reader, None)  # 跳过表头
        links = list(reader)

    # 对公告链接去重（保留首个公告名称）
    seen = set()
    dedup_links = []
    for row in links:
        url = row[1]  # 公告链接在第二列
        if url not in seen:
            dedup_links.append(row)
            seen.add(url)
    links = dedup_links

    print(f'共需要下载{len(links)}个PDF')
    start = time()
    fail_list = []
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
        future_to_url = {pool.submit(download_pdf, row): row for row in links}
        done = 0
        for future in as_completed(future_to_url):
            success, url, err = future.result()
            done += 1
            if done % 50 == 0 or done == len(links):
                print(f'已完成 {done}/{len(links)}')
            if not success:
                fail_list.append((url, err))

    if fail_list:
        with open(FAIL_CSV, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            w.writerow(['链接', '错误'])
            w.writerows(fail_list)
        print(f'有{len(fail_list)}个文件下载失败，详情见{FAIL_CSV}')
    print(f'全部结束，总耗时{int(time()-start)}秒')

if __name__ == '__main__':
    main()