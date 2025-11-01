import requests
import re
import json
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Set, Dict

BASE_URL_PATTERN = "http://eid.csrc.gov.cn/202015/index_{page}.html"
BASE_DOMAIN = "http://eid.csrc.gov.cn"

# 配置页码范围（包含端点）
PAGE_START = 1
PAGE_END = 598 # 根据需要调整为 1000+ 页

# 代理配置
PROXY_CONFIG = {
    'host': 't71.juliangip.cc',
    'port': 29157,
    'username': '13602664935',
    'password': 'rCVPkJPZ'
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Connection": "keep-alive",
}

HREF_REGEX = re.compile(r'<td>\s*<a[^>]*href=\"([^\"]+)\"[^>]*>\s*\d{6}\s*</a>\s*</td>', re.IGNORECASE)


def build_proxies(config: Dict[str, str]) -> Dict[str, str]:
    auth = f"{config['username']}:{config['password']}@{config['host']}:{config['port']}"
    proxy = f"http://{auth}"
    return {"http": proxy, "https": proxy}


def fetch_page(session: requests.Session, page: int) -> str:
    url = BASE_URL_PATTERN.format(page=page)
    resp = session.get(url, timeout=20)
    resp.encoding = "utf-8"
    return resp.text


def parse_hrefs(html: str) -> List[str]:
    matches = HREF_REGEX.findall(html)
    return matches


def to_absolute(href: str) -> str:
    return urljoin(BASE_DOMAIN, href)


def create_session() -> requests.Session:
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    session.headers.update(HEADERS)

    retry_strategy = Retry(
        total=5,
        backoff_factor=0.6,
        status_forcelist=(500, 502, 503, 504),
        allowed_methods=("HEAD", "GET", "OPTIONS")
    )
    adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=64, pool_maxsize=64)
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    # 配置代理
    proxies = build_proxies(PROXY_CONFIG)
    session.proxies.update(proxies)
    return session


def crawl_pages(page_start: int, page_end: int, max_workers: int = 24) -> List[str]:
    session = create_session()
    all_hrefs: Set[str] = set()
    total = page_end - page_start + 1
    done = 0

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_page = {executor.submit(fetch_page, session, p): p for p in range(page_start, page_end + 1)}
        for future in as_completed(future_to_page):
            page = future_to_page[future]
            try:
                html = future.result()
                hrefs = parse_hrefs(html)
                for h in hrefs:
                    all_hrefs.add(to_absolute(h))
            except Exception:
                # 忽略单页失败，继续其他页
                pass
            finally:
                done += 1
                if done % 10 == 0 or done == total:
                    percent = done * 100 // total
                    print(f"progress: {done}/{total} ({percent}%)")

    return sorted(all_hrefs)


def save_json(data: List[str], filepath: str) -> None:
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main() -> None:
    links = crawl_pages(PAGE_START, PAGE_END, max_workers=5)
    output_path = "links.json"
    save_json(links, output_path)
    print(f"TOTAL: {len(links)} -> {output_path}")


if __name__ == "__main__":
    main()