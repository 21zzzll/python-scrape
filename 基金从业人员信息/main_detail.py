import requests
import csv
import json
import random
import time
import concurrent.futures
from datetime import datetime
from typing import List, Dict, Any, Optional
from threading import Lock

# 代理配置
proxy_config = {
    'host': 't71.juliangip.cc',
    'port': 29157,
    'username': '13602664935',
    'password': 'rCVPkJPZ'
}

# 构建代理URL
PROXY_URL = f"http://{proxy_config['username']}:{proxy_config['password']}@{proxy_config['host']}:{proxy_config['port']}"
PROXIES = {
    'http': PROXY_URL,
    'https': PROXY_URL
}

# 线程安全的锁，用于保护共享数据
records_lock = Lock()

# 配置参数
MAX_WORKERS = 3  # 并发线程数，建议3-5个
REQUEST_DELAY_MIN = 0.1  # 最小请求间隔（秒）
REQUEST_DELAY_MAX = 0.3  # 最大请求间隔（秒）
MAX_RETRIES = 3  # 最大重试次数
USE_PROXY = False  # 是否使用代理，False表示不使用代理

def fetch_person_detail(user_id: str, page: int = 1, use_proxy: bool = True, retry_count: int = 0) -> Optional[Dict[str, Any]]:
    """
    根据userId获取人员详细信息
    
    Args:
        user_id: 用户ID
        page: 页码（从1开始，内部转换为0-based用于URL参数）
        use_proxy: 是否使用代理
        retry_count: 重试次数
    
    Returns:
        返回的JSON数据
    """
    url = "https://gs.amac.org.cn/amac-infodisc/api/pof/person"
    
    # 查询参数 - rand参数每次随机生成，page参数用于实际翻页（从0开始）
    params = {
        "rand": str(random.random()),
        "page": page - 1,  # URL中的page参数（从0开始，所以page-1）
        "size": 20
    }
    
    # 请求负载 - page参数固定为1，翻页通过URL查询参数控制
    payload = {
        "userId": str(user_id),
        "page": 1  # 请求体中的page固定为1
    }
    
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    try:
        proxies = PROXIES if use_proxy else None
        response = requests.post(
            url, 
            params=params, 
            json=payload, 
            headers=headers, 
            proxies=proxies,
            timeout=60  # 增加超时时间到60秒
        )
        response.raise_for_status()
        return response.json()
    except (requests.exceptions.RequestException, ConnectionError) as e:
        # 检查是否是连接被关闭的错误
        error_str = str(e)
        is_connection_error = any(keyword in error_str.lower() for keyword in [
            'connection aborted', 
            'remote end closed', 
            'connection reset',
            'broken pipe'
        ])
        
        if retry_count < MAX_RETRIES:
            # 连接错误时等待更长时间
            if is_connection_error:
                wait_time = 2 + retry_count * 1.0  # 连接错误等待更久：2秒、3秒、4秒
                print(f"  连接错误 (userId: {user_id}, page: {page}): {error_str[:100]}")
                print(f"  等待 {wait_time:.1f} 秒后重试 ({retry_count + 1}/{MAX_RETRIES})...")
            else:
                wait_time = 1 + retry_count * 0.5
                print(f"  请求错误 (userId: {user_id}, page: {page}): {error_str[:100]}")
                print(f"  等待 {wait_time:.1f} 秒后重试 ({retry_count + 1}/{MAX_RETRIES})...")
            
            time.sleep(wait_time)
            return fetch_person_detail(user_id, page, use_proxy, retry_count + 1)
        else:
            print(f"  ❌ 请求失败 (userId: {user_id}, page: {page}): 已重试{MAX_RETRIES}次 - {error_str[:100]}")
            return None

def timestamp_to_date(timestamp: int) -> str:
    """
    将时间戳转换为年月日格式（YYYY-MM-DD）
    
    Args:
        timestamp: 毫秒时间戳
    
    Returns:
        格式化的日期字符串
    """
    if not timestamp or timestamp == 0:
        return ""
    
    try:
        # 如果是毫秒时间戳，需要除以1000
        dt = datetime.fromtimestamp(timestamp / 1000)
        return dt.strftime("%Y-%m-%d")
    except (ValueError, OSError):
        return ""

def extract_fields(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    从返回数据中提取所需字段
    
    Args:
        data: API返回的JSON数据
    
    Returns:
        提取后的数据列表
    """
    records = []
    
    if not data:
        return records
    
    # 从content字段读取数据
    items = []
    if isinstance(data, dict):
        if "content" in data:
            items = data["content"]
        elif "records" in data:
            items = data["records"]
        elif "list" in data:
            items = data["list"]
        elif "data" in data:
            if isinstance(data["data"], list):
                items = data["data"]
            elif isinstance(data["data"], dict) and "content" in data["data"]:
                items = data["data"]["content"]
            elif isinstance(data["data"], dict) and "records" in data["data"]:
                items = data["data"]["records"]
    elif isinstance(data, list):
        items = data
    
    # 提取字段
    for item in items:
        if isinstance(item, dict):
            record = {
                "机构名称": item.get("orgName", ""),
                "姓名": item.get("userName", ""),
                "性别": item.get("sex", ""),
                "证书编号": item.get("certCode", ""),
                "从业资格类别": item.get("certName", ""),
                "证书取得日期": timestamp_to_date(item.get("certObtainDate", 0)),
                "证书状态变更记录": item.get("certStatusChangeTimes", ""),
                "诚信记录": item.get("creditRecordNum", "")
            }
            records.append(record)
    
    return records

def read_userids_from_csv(filename: str = "userid.csv") -> List[str]:
    """
    从CSV文件读取所有userId
    
    Args:
        filename: CSV文件名
    
    Returns:
        userId列表
    """
    userids = []
    try:
        with open(filename, "r", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            next(reader)  # 跳过表头
            for row in reader:
                if row and row[0].strip():  # 确保有数据且不为空
                    userids.append(row[0].strip())
        print(f"从 {filename} 读取到 {len(userids)} 个userId")
    except FileNotFoundError:
        print(f"错误: 找不到文件 {filename}")
    except Exception as e:
        print(f"读取文件错误: {e}")
    
    return userids

def save_to_csv(records: List[Dict[str, Any]], filename: str = "人员详细信息.csv"):
    """
    将数据保存到CSV文件，机构名称作为第一列
    
    Args:
        records: 提取的数据记录列表
        filename: 输出文件名
    """
    if not records:
        print("没有数据需要保存")
        return
    
    # 字段顺序：机构名称作为第一列
    fieldnames = [
        "机构名称",
        "姓名",
        "性别",
        "证书编号",
        "从业资格类别",
        "证书取得日期",
        "证书状态变更记录",
        "诚信记录"
    ]
    
    with open(filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(record)
    print(f"已保存 {len(records)} 条记录到 {filename}")

def process_user_detail(user_id: str, use_proxy: bool = True) -> List[Dict[str, Any]]:
    """
    处理单个用户的详细信息获取（支持多线程）
    
    Args:
        user_id: 用户ID
        use_proxy: 是否使用代理
    
    Returns:
        该用户的所有记录列表
    """
    user_records = []
    page = 1
    
    while True:
        # 获取当前页数据
        data = fetch_person_detail(user_id, page=page, use_proxy=use_proxy)
        
        if data is None:
            break
        
        records = extract_fields(data)
        if not records:
            break
        
        user_records.extend(records)
        
        # 判断是否有更多页
        has_more = False
        size = 20
        
        if isinstance(data, dict):
            if "totalPages" in data:
                total_pages = data["totalPages"]
                has_more = page < total_pages
            elif "totalElements" in data and "size" in data:
                total_elements = data.get("totalElements", 0)
                size = data.get("size", 20)
                if size > 0:
                    total_pages = (total_elements + size - 1) // size
                    has_more = page < total_pages
            elif "total" in data and "size" in data:
                total = data.get("total", 0)
                size = data.get("size", 20)
                if size > 0:
                    total_pages = (total + size - 1) // size
                    has_more = page < total_pages
            elif "hasNext" in data:
                has_more = data["hasNext"]
            elif "hasMore" in data:
                has_more = data["hasMore"]
            
            # 如果当前页数据少于size，说明已经是最后一页
            if not has_more and len(records) < size:
                break
        
        if has_more:
            page += 1
            # 随机延迟，避免请求过快
            delay = random.uniform(REQUEST_DELAY_MIN, REQUEST_DELAY_MAX)
            time.sleep(delay)
        else:
            break
    
    return user_records

def main():
    """
    主函数：从userid.csv读取userId，使用多线程并发获取详细信息并保存到CSV
    """
    # 读取所有userId
    userids = read_userids_from_csv("userid.csv")
    
    if not userids:
        print("没有找到userId，请先运行main.py生成userid.csv")
        return
    
    all_records = []
    
    print(f"\n开始获取 {len(userids)} 个用户的详细信息...")
    print(f"使用 {MAX_WORKERS} 个线程并发处理...")
    if USE_PROXY:
        print(f"代理设置: {proxy_config['host']}:{proxy_config['port']}")
    else:
        print("不使用代理，直接连接")
    print("=" * 50)
    
    start_time = time.time()
    
    # 使用线程池并发处理
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # 提交所有任务
        future_to_userid = {
            executor.submit(process_user_detail, user_id, use_proxy=USE_PROXY): user_id 
            for user_id in userids
        }
        
        # 收集结果
        completed = 0
        for future in concurrent.futures.as_completed(future_to_userid):
            user_id = future_to_userid[future]
            completed += 1
            try:
                records = future.result()
                with records_lock:
                    all_records.extend(records)
                print(f"  [{completed}/{len(userids)}] ✓ userId {user_id}: 获取到 {len(records)} 条记录")
            except Exception as e:
                print(f"  [{completed}/{len(userids)}] ✗ userId {user_id}: 处理失败 - {e}")
    
    elapsed_time = time.time() - start_time
    
    print("=" * 50)
    print(f"\n总共获取到 {len(all_records)} 条记录")
    print(f"总耗时: {elapsed_time:.2f} 秒")
    
    # 保存到CSV文件
    if all_records:
        save_to_csv(all_records)
        print("\n数据已成功保存！")
    else:
        print("\n警告: 没有提取到任何数据")

if __name__ == "__main__":
    main()