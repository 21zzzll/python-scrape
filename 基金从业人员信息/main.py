import requests
import csv
import json
import random
import time
from typing import List, Dict, Any, Optional
from collections import Counter

def fetch_data(page: int = 1, org_type: str = "gmjjglgs", max_retries: int = 3) -> Optional[Dict[str, Any]]:
    """
    获取机构数据（带重试机制）
    
    Args:
        page: 页码（从1开始）
        org_type: 机构类型
        max_retries: 最大重试次数
    
    Returns:
        返回的JSON数据
    """
    url = "https://gs.amac.org.cn/amac-infodisc/api/pof/personOrg"
    
    for attempt in range(max_retries):
        try:
            # 查询参数 - URL中的page参数用于实际分页，从1开始
            params = {
                "rand": str(random.random()),
                "page": page - 1,  # URL参数中的page用于分页（1, 2, 3...）
                "size": 20
            }
            
            # 请求负载 - page参数固定为1
            payload = {
                "page": 1,  # 请求负载中的page固定为1
                "orgType": org_type
            }
            
            headers = {
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            
            if attempt == 0:
                print(f"  [请求] 第 {page} 页")
                print(f"    URL参数: page={params['page']}, size={params['size']}, rand={params['rand'][:8]}...")
                print(f"    Payload: {json.dumps(payload, ensure_ascii=False)}")
            else:
                print(f"  [重试] 第 {page} 页 (尝试 {attempt + 1}/{max_retries})")
            
            response = requests.post(url, params=params, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            # 验证返回的数据结构
            if isinstance(data, dict) and "content" in data:
                content = data.get("content", [])
                content_len = len(content)
                
                # 显示这一页的前几个userId，用于验证是否真的翻页了
                first_userids = [str(item.get("userId", "")) for item in content[:3]]
                first_orgnames = [item.get("orgName", "") for item in content[:3]]
                
                print(f"  [成功] 第 {page} 页: 返回 {content_len} 条数据")
                print(f"    前3个userId: {first_userids}")
                print(f"    前3个机构名: {first_orgnames}")
                
                return data
            else:
                print(f"  [警告] 第 {page} 页: 返回数据结构异常")
                if isinstance(data, dict):
                    print(f"    返回的键: {list(data.keys())}")
                return data
                
        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 0.5
                print(f"  [失败] 第 {page} 页: {e}，{wait_time}秒后重试...")
                time.sleep(wait_time)
            else:
                print(f"  [失败] 第 {page} 页: 请求失败，已重试{max_retries}次")
                return None
    
    return None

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
                "userId": item.get("userId", ""),
                "orgType": item.get("orgType", ""),
                "orgName": item.get("orgName", ""),
                "workerTotalNum": item.get("workerTotalNum", ""),
                "operNum": item.get("operNum", ""),
                "salesmanNum": item.get("salesmanNum", ""),
                "fundManagerNum": item.get("fundManagerNum", ""),
                "investmentManagerNum": item.get("investmentManagerNum", "")
            }
            records.append(record)
    
    return records

def get_pagination_info(data: Dict[str, Any]) -> tuple[int, int, int]:
    """
    从返回数据中提取分页信息
    
    Returns:
        (total_pages, total_elements, size)
    """
    if not isinstance(data, dict):
        return 1, 0, 20
    
    total_pages = 1
    total_elements = 0
    size = 20
    
    # 优先使用totalPages
    if "totalPages" in data:
        total_pages = data["totalPages"]
        total_elements = data.get("totalElements", data.get("total", 0))
        size = data.get("size", 20)
        return total_pages, total_elements, size
    
    # 使用totalElements和size计算
    if "totalElements" in data and "size" in data:
        total_elements = data["totalElements"]
        size = data["size"]
        if size > 0:
            total_pages = (total_elements + size - 1) // size
        return total_pages, total_elements, size
    
    # 使用total和size计算
    if "total" in data and "size" in data:
        total_elements = data["total"]
        size = data["size"]
        if size > 0:
            total_pages = (total_elements + size - 1) // size
        return total_pages, total_elements, size
    
    # 其他可能的字段
    if "pages" in data:
        total_pages = data["pages"]
        return total_pages, total_elements, size
    
    if "pageInfo" in data and isinstance(data["pageInfo"], dict):
        if "totalPages" in data["pageInfo"]:
            total_pages = data["pageInfo"]["totalPages"]
            return total_pages, total_elements, size
    
    return total_pages, total_elements, size

def save_to_csv(records: List[Dict[str, Any]]):
    """
    将数据保存到两个CSV文件（自动去重）
    
    Args:
        records: 提取的数据记录列表
    """
    if not records:
        print("没有数据需要保存")
        return
    
    print(f"\n准备保存 {len(records)} 条记录...")
    
    # 基于userId去重，保留第一次出现的记录
    seen_userids = set()
    unique_records = []
    
    for record in records:
        user_id = str(record.get("userId", ""))
        if user_id and user_id not in seen_userids:
            seen_userids.add(user_id)
            unique_records.append(record)
    
    total_count = len(records)
    unique_count = len(unique_records)
    
    if total_count != unique_count:
        print(f"⚠️  发现重复数据: 原始 {total_count} 条，去重后 {unique_count} 条（去除了 {total_count - unique_count} 条重复数据）")
    
    # 重新编号序号
    for idx, record in enumerate(unique_records, start=1):
        record["序号"] = idx
    
    # 文件1: 只包含userId
    userid_file = "userid.csv"
    with open(userid_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["userid"])  # 表头
        for record in unique_records:
            writer.writerow([record["userId"]])
    print(f"✓ 已保存 {unique_count} 条userId数据到 {userid_file}")
    
    # 文件2: 包含其他字段（序号、机构类型、机构名称等，不包括userId）
    other_fields_file = "机构信息.csv"
    fieldnames = [
        "序号",
        "机构类型",
        "机构名称",
        "员工人数",
        "基金从业资格",
        "基金销售业务资格",
        "基金经理",
        "投资经理"
    ]
    
    field_mapping = {
        "序号": "序号",
        "机构类型": "orgType",
        "机构名称": "orgName",
        "员工人数": "workerTotalNum",
        "基金从业资格": "operNum",
        "基金销售业务资格": "salesmanNum",
        "基金经理": "fundManagerNum",
        "投资经理": "investmentManagerNum"
    }
    
    with open(other_fields_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in unique_records:
            row = {}
            for cn_name, en_key in field_mapping.items():
                row[cn_name] = record.get(en_key, "")
            writer.writerow(row)
    
    print(f"✓ 已保存 {unique_count} 条机构信息数据到 {other_fields_file}")

def main():
    """
    主函数：获取所有数据并保存到CSV
    """
    print("=" * 60)
    print("开始获取机构数据...")
    print("=" * 60)
    
    # 先获取第一页，查看数据结构和分页信息
    print("\n[步骤1] 获取第一页数据...")
    data = fetch_data(page=1)
    
    if data is None:
        print("\n❌ 无法获取数据，请检查网络连接或接口地址")
        return
    
    # 打印返回数据结构的关键信息
    print("\n返回数据结构:")
    if isinstance(data, dict):
        print(f"  顶层键: {list(data.keys())}")
        if "content" in data:
            print(f"  content字段: {len(data['content'])} 条记录")
    
    # 提取分页信息
    total_pages, total_elements, size = get_pagination_info(data)
    print(f"\n[分页信息]")
    print(f"  总页数: {total_pages}")
    print(f"  总记录数: {total_elements}")
    print(f"  每页大小: {size}")
    
    # 提取第一页数据
    all_records = []
    records = extract_fields(data)
    all_records.extend(records)
    
    # 记录第一页的userId和机构名，用于对比
    first_page_userids = [str(r.get("userId", "")) for r in records]
    first_page_orgnames = [r.get("orgName", "") for r in records]
    
    print(f"\n第 1 页: 获取到 {len(records)} 条记录")
    print(f"  第一页userId: {first_page_userids[:10]}")
    print(f"  第一页机构名: {first_page_orgnames[:5]}")
    
    # 如果只有1页，直接保存
    if total_pages <= 1:
        print("\n[步骤2] 只有1页数据，跳过翻页")
    else:
        print(f"\n[步骤2] 继续获取剩余 {total_pages - 1} 页数据...")
        print("-" * 60)
        
        failed_pages = []
        duplicate_pages = []  # 记录重复的页面
        
        for page in range(2, total_pages + 1):
            print(f"\n获取第 {page} 页...")
            page_data = fetch_data(page=page)
            
            if page_data is None:
                failed_pages.append(page)
                print(f"❌ 第 {page} 页: 请求失败")
                continue
            
            page_records = extract_fields(page_data)
            
            if not page_records:
                print(f"⚠️  第 {page} 页: 无数据返回")
                failed_pages.append(page)
                continue
            
            # 获取这一页的userId和机构名
            page_userids = [str(r.get("userId", "")) for r in page_records]
            page_orgnames = [r.get("orgName", "") for r in page_records]
            
            # 检查是否与第一页重复
            if page_userids and first_page_userids:
                # 检查前几条是否重复
                min_len = min(len(page_userids), len(first_page_userids), 7)
                if min_len > 0 and page_userids[:min_len] == first_page_userids[:min_len]:
                    print(f"❌ 严重警告: 第 {page} 页的前{min_len}条数据与第1页完全相同！分页参数可能无效！")
                    print(f"   第{page}页前{min_len}个userId: {page_userids[:min_len]}")
                    print(f"   第1页前{min_len}个userId: {first_page_userids[:min_len]}")
                    duplicate_pages.append(page)
            
            # 检查是否有重复
            page_userids_set = set(page_userids)
            all_userids_set = {str(r.get("userId", "")) for r in all_records}
            duplicates = page_userids_set & all_userids_set
            
            if duplicates:
                print(f"⚠️  第 {page} 页: 发现 {len(duplicates)} 个重复userId: {list(duplicates)[:5]}")
            else:
                print(f"✓ 第 {page} 页: 没有发现重复，数据是新的")
            
            all_records.extend(page_records)
            print(f"✓ 第 {page} 页: 获取到 {len(page_records)} 条记录，累计 {len(all_records)} 条")
            
            # 请求间隔，避免过快
            time.sleep(0.2)
        
        if duplicate_pages:
            print(f"\n❌ 严重问题: 以下页面返回了与第1页相同的数据: {duplicate_pages}")
            print(f"   这说明分页参数可能没有生效，需要检查API的分页机制")
        
        if failed_pages:
            print(f"\n⚠️  警告: 以下页面获取失败: {failed_pages}")
    
    print("\n" + "=" * 60)
    print(f"[统计] 总共获取到 {len(all_records)} 条记录")
    
    # 检查重复情况
    userids = [str(r.get("userId", "")) for r in all_records if r.get("userId")]
    unique_userids = set(userids)
    
    if len(userids) != len(unique_userids):
        duplicate_count = len(userids) - len(unique_userids)
        print(f"⚠️  发现 {duplicate_count} 个重复的userId")
        counter = Counter(userids)
        duplicates = {uid: count for uid, count in counter.items() if count > 1}
        if duplicates:
            print("重复的userId及出现次数（前10个）:")
            for uid, count in list(duplicates.items())[:10]:
                print(f"  {uid}: 出现 {count} 次")
    else:
        print("✓ 所有userId都是唯一的")
    
    # 验证记录数
    expected_records = total_elements if total_elements > 0 else total_pages * size
    if len(all_records) < expected_records:
        missing = expected_records - len(all_records)
        print(f"\n⚠️  警告: 预期 {expected_records} 条记录，实际获取 {len(all_records)} 条，缺少 {missing} 条")
    elif len(all_records) > expected_records:
        extra = len(all_records) - expected_records
        print(f"\n⚠️  警告: 预期 {expected_records} 条记录，实际获取 {len(all_records)} 条，多出 {extra} 条（可能是重复数据）")
    
    # 保存到CSV文件
    if all_records:
        print("\n[步骤3] 保存数据到CSV文件...")
        save_to_csv(all_records)
        print("\n" + "=" * 60)
        print("✓ 数据已成功保存！")
        print("=" * 60)
    else:
        print("\n❌ 警告: 没有提取到任何数据，请检查数据结构和字段名称")

if __name__ == "__main__":
    main()