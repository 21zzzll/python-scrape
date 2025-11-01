#获取详细信息
import requests
from bs4 import BeautifulSoup
import csv
import time
import random
import os
import json
import concurrent.futures
import threading

# ========== 代理配置 ==========
PROXY_CONFIG = {
    'host': 't71.juliangip.cc',
    'port': 29157,
    'username': '13602664935',
    'password': 'rCVPkJPZ'
}

# 是否使用代理（临时关闭设为 False）
USE_PROXY = True

# ========== 主要配置 ==========
LINKS_FILE = 's可转换公司债券.json'  # 所有待爬详情页相对链接的csv或json
OUTPUT_FILE = 's可转换公司债券_detail.csv'
PROGRESS_FILE = 's可转换公司债券_detail_progress.json'
RETRY_TIMES = 3
TIMEOUT = 30
REQUEST_DELAY = (0.4, 2.5)  # 每请求随机休眠
BASE_URL = 'http://eid.csrc.gov.cn'

FIELDNAMES = [
    '债券代码', '名称', '上市地', '全称', '发行人',
    '发行量（亿元）', '发行价格（元）', '发行方式',
    '期限（年）', '票面利率（%）', '付息方式',
    '起息日期', '上市日期', '到期日期'
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36 Edg/141.0.0.0"
}

# ========== 线程配置 ==========
USE_THREADS = True
MAX_WORKERS = 6  # 设置为5线程
BATCH_SIZE = MAX_WORKERS * 3  # 批量处理大小
LOCK = threading.Lock()

def build_proxies(cfg):
    auth = f"{cfg['username']}:{cfg['password']}@" if cfg.get('username') else ''
    hostport = f"{cfg['host']}:{cfg['port']}"
    proxy_url = f"http://{auth}{hostport}"
    return {'http': proxy_url, 'https': proxy_url}

# ========== 解析单个详情页 ==========
def parse_bond_detail(html: str) -> dict:
    soup = BeautifulSoup(html, 'html.parser')
    table = soup.find('table', class_='m-table3')
    if not table:
        return {}
    raw_fields = {}
    for td in table.find_all('td'):
        label_text = (td.find(string=True, recursive=False) or '').strip()
        label_text = label_text.replace('：', '').replace(':', '').strip()
        span = td.find('span')
        if span:
            value_text = span.get_text(strip=True)
        else:
            full_text = td.get_text(separator='', strip=True)
            value_text = full_text.replace(label_text, '').lstrip('：:').strip()
        if label_text:
            raw_fields[label_text] = value_text
    result = {k: raw_fields.get(k, '') for k in FIELDNAMES}
    return result

# ========== 读取进度 ==========
def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'cursor': 0, 'failed': []}

def save_progress(cursor, failed):
    with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
        json.dump({'cursor': cursor, 'failed': failed, 'update_time': time.strftime('%Y-%m-%d %H:%M:%S')}, f, ensure_ascii=False, indent=2)

# ========== 读取链接（支持 CSV / JSON） ==========
def _extract_links_from_sequence(seq):
    links = []
    for item in seq:
        if not item:
            continue
        if isinstance(item, str):
            links.append(item.strip())
        elif isinstance(item, (list, tuple)):
            # 取第一个非空字符串
            cand = next((str(x).strip() for x in item if isinstance(x, str) and x.strip()), '')
            if cand:
                links.append(cand)
        elif isinstance(item, dict):
            cand = item.get('href') or item.get('链接') or item.get('url') or ''
            if isinstance(cand, str) and cand.strip():
                links.append(cand.strip())
    # 去除可能的表头
    if links and links[0] in ('链接', 'href', 'url'):
        links = links[1:]
    return links

def load_links_from_file(path: str):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.json':
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, dict):
            seq = data.get('links') or data.get('data') or data.get('items') or []
        else:
            seq = data
        return _extract_links_from_sequence(seq)
    # 默认当作 CSV 读取
    with open(path, 'r', encoding='utf-8-sig') as f:
        reader = csv.reader(f)
        rows = [row for row in reader if row]
    # 如果首行是表头，跳过
    if rows and rows[0] and rows[0][0].strip() in ('链接', 'href', 'url'):
        rows = rows[1:]
    return _extract_links_from_sequence(rows)

# ========== 主流程 ==========
def main():
    # 1. 读所有链接（支持 CSV/JSON）
    links = load_links_from_file(LINKS_FILE)
    total = len(links)

    # 2. 按照进度断点续爬
    progress = load_progress()
    cursor = progress.get('cursor', 0)
    failed = set(progress.get('failed', []))

    print(f'共 {total} 条，起始序号 {cursor} ...')
    is_new = not os.path.exists(OUTPUT_FILE) or cursor <= 0
    mode = 'w' if is_new else 'a'

    # 3. 初始化代理（可临时关闭）
    proxies = build_proxies(PROXY_CONFIG) if USE_PROXY else {'http': None, 'https': None}

    # 4. 主循环
    with open(OUTPUT_FILE, mode, newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if is_new:
            writer.writeheader()
        for idx in range(cursor, total):
            rel_url = links[idx]
            url = rel_url if rel_url.startswith('http') else BASE_URL + rel_url
            row = None
            for t in range(RETRY_TIMES):
                try:
                    resp = requests.get(url, headers=HEADERS, proxies=proxies, timeout=TIMEOUT)
                    resp.raise_for_status()
                    resp.encoding = 'utf-8'
                    row = parse_bond_detail(resp.text)
                    if row and any(row.values()):
                        writer.writerow(row)
                        print(f'[{idx+1}/{total}] ok:', url)
                        break
                    else:
                        raise Exception('解析为空')
                except Exception as e:
                    print(f'[{idx+1}/{total}] 第{t+1}次失败: {e}, url={url}')
                    time.sleep(1.5)
            if not row or not any(row.values()):
                failed.add(idx)
                print(f'!!! 失败: {url}')
            if (idx+1) % 10 == 0:
                save_progress(idx+1, list(failed))
            time.sleep(random.uniform(*REQUEST_DELAY))
        save_progress(total, list(failed))

    print(f'全部完成，失败 {len(failed)} 条，写入 {OUTPUT_FILE}\n')
    if failed:
        print('失败索引:', sorted(list(failed)))
        with open('bond_detail_failed_idx.txt', 'w', encoding='utf-8') as f2:
            f2.write('\n'.join(str(i) for i in failed))

# ========== 多线程实现（优化版） ==========
def fetch_one(idx, url, session=None, proxies=None):
    """获取单个页面数据，支持Session复用"""
    if session is None:
        # 如果没有传入session，创建临时session
        s = requests.Session()
        s.headers.update(HEADERS)
        if proxies:
            s.proxies.update(proxies)
    else:
        s = session
    
    for t in range(RETRY_TIMES):
        try:
            resp = s.get(url, timeout=TIMEOUT)
            resp.raise_for_status()
            resp.encoding = 'utf-8'
            row = parse_bond_detail(resp.text)
            if row and any(row.values()):
                return idx, row
            else:
                raise Exception('解析为空')
        except Exception as e:
            print(f'[{idx+1}] 第{t+1}次失败: {e}, url={url}')
            time.sleep(1.2 + 0.6 * t)
    
    if session is None:
        s.close()
    return idx, None

def main_multithread():
    """优化的多线程版本，解决大数据量内存问题"""
    links = load_links_from_file(LINKS_FILE)
    total = len(links)

    progress = load_progress()
    cursor = progress.get('cursor', 0)
    failed = set(progress.get('failed', []))

    print(f'共 {total} 条，起始序号 {cursor} ...')
    is_new = not os.path.exists(OUTPUT_FILE) or cursor <= 0
    mode = 'w' if is_new else 'a'

    # 初始化代理
    proxies = build_proxies(PROXY_CONFIG) if USE_PROXY else {'http': None, 'https': None}
    
    # 创建共享Session，减少连接开销
    session = requests.Session()
    session.headers.update(HEADERS)
    if USE_PROXY:
        session.proxies.update(proxies)

    try:
        with open(OUTPUT_FILE, mode, newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            if is_new:
                writer.writeheader()

            done_count = cursor
            idx = cursor
            
            # 批量处理，避免内存溢出
            while idx < total:
                batch_end = min(idx + BATCH_SIZE, total)
                print(f'处理批次: {idx+1}-{batch_end}/{total}')
                
                with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
                    futures = {}
                    
                    # 提交当前批次的任务
                    for batch_idx in range(idx, batch_end):
                        rel_url = links[batch_idx]
                        url = rel_url if rel_url.startswith('http') else BASE_URL + rel_url
                        fut = ex.submit(fetch_one, batch_idx, url, session, proxies)
                        futures[fut] = (batch_idx, url)
                        time.sleep(random.uniform(0.02, 0.08))

                    # 处理完成的任务
                    for fut in concurrent.futures.as_completed(futures):
                        batch_idx, url = futures[fut]
                        try:
                            i, row = fut.result()
                        except Exception as e:
                            i, row = batch_idx, None
                            print(f'[{batch_idx+1}] 线程异常: {e}')

                        with LOCK:
                            if row:
                                writer.writerow(row)
                                print(f'[{batch_idx+1}/{total}] ok: {url}')
                            else:
                                failed.add(batch_idx)
                                print(f'!!! 失败: {url}')

                            done_count += 1
                            if done_count % 10 == 0:
                                save_progress(done_count, list(failed))
                
                idx = batch_end
                # 批次间稍作休息，避免资源耗尽
                time.sleep(0.5)

    finally:
        # 确保Session被关闭
        session.close()

    save_progress(total, list(failed))
    print(f'全部完成，失败 {len(failed)} 条，写入 {OUTPUT_FILE}')
    if failed:
        with open('bond_detail_failed_idx.txt', 'w', encoding='utf-8') as f2:
            f2.write('\n'.join(str(i) for i in sorted(failed)))
        print('失败索引已写入 bond_detail_failed_idx.txt')

if __name__ == '__main__':
    if USE_THREADS:
        main_multithread()
    else:
        main()