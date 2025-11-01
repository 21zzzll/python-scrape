import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime
import json
import time
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

class DBCrawler:
    def __init__(self, json_file, max_workers=5):
        """
        初始化爬虫
        json_file: JSON文件路径
        max_workers: 并发线程数（建议5-10）
        """
        self.json_file = json_file
        self.max_workers = max_workers
        
        # 代理配置
        proxy_config = {
            'host': 't71.juliangip.cc',
            'port': 29157,
            'username': '13602664935',
            'password': 'rCVPkJPZ'
        }
        
        proxy_url = f"http://{proxy_config['username']}:{proxy_config['password']}@{proxy_config['host']}:{proxy_config['port']}"
        self.proxies = {
            'http': proxy_url,
            'https': proxy_url
        }
        
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
        }
        
        self.all_data = []
        self.lock = threading.Lock()
        self.success_count = 0
        self.fail_count = 0
        
    def load_ids(self):
        """加载JSON文件中的ID列表"""
        with open(self.json_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def get_basic_info(self, soup, label_name):
        """提取基本信息"""
        dt = soup.find('dt', class_='basicInfo-item name', string=label_name)
        if dt:
            dd = dt.find_next_sibling('dd', class_='basicInfo-item value')
            return dd.get_text(strip=True) if dd else ""
        return ""
    
    def get_draft_units(self, soup):
        """提取起草单位"""
        draft_units = []
        
        # 方法1: 查找带 DRAFT_UNIT='1' 属性的元素
        for elem in soup.find_all(attrs={'DRAFT_UNIT': '1'}):
            unit_name = elem.get_text(strip=True)
            if unit_name and unit_name not in draft_units:
                draft_units.append(unit_name)
        
        # 方法2: 如果方法1失败，从 basic-info 区域提取
        if not draft_units:
            title = soup.find('h2', class_='title-text', string='起草单位')
            if title:
                para_div = title.find_parent('div', class_='para-title')
                if para_div:
                    info_div = para_div.find_next_sibling('div', class_='basic-info')
                    if info_div:
                        links = info_div.find_all('a')
                        for link in links:
                            unit_name = link.get_text(strip=True)
                            if unit_name:
                                draft_units.append(unit_name)
        
        return draft_units
    
    def get_draft_persons(self, soup):
        """提取起草人"""
        draft_persons = []
        
        # 方法1: 查找带 DRAFT_USER='1' 属性的元素
        for elem in soup.find_all(attrs={'DRAFT_USER': '1'}):
            person_name = elem.get_text(strip=True)
            if person_name and person_name not in draft_persons:
                draft_persons.append(person_name)
        
        # 方法2: 如果方法1失败，从 basic-info 区域提取
        if not draft_persons:
            title = soup.find('h2', class_='title-text', string='起草人')
            if title:
                para_div = title.find_parent('div', class_='para-title')
                if para_div:
                    info_div = para_div.find_next_sibling('div', class_='basic-info')
                    if info_div:
                        dds = info_div.find_all('dd', class_='basicInfo-item')
                        for dd in dds:
                            person_name = dd.get_text(strip=True)
                            if person_name:
                                draft_persons.append(person_name)
        
        return draft_persons
    
    def crawl_single_id(self, id_value):
        """爬取单个ID的数据（带重试机制）"""
        url = f"https://std.samr.gov.cn/db/search/stdDBDetailed?id={id_value}"
        
        max_retries = 3
        for retry in range(max_retries):
            try:
                time.sleep(random.uniform(0.5, 1.5))
                
                response = requests.get(url, headers=self.headers, proxies=self.proxies, timeout=15)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 提取数据
                data = {
                    'ID': id_value,
                    '地方标准名称': soup.find('h4').get_text(strip=True) if soup.find('h4') else "",
                    '标准类型': soup.find('span', class_='label-success').get_text(strip=True) if soup.find('span', class_='label-success') else "",
                    '现行状态': soup.find('span', class_='label-primary').get_text(strip=True) if soup.find('span', class_='label-primary') else "",
                    '标准号': self.get_basic_info(soup, '标准号'),
                    '发布日期': self.get_basic_info(soup, '发布日期'),
                    '实施日期': self.get_basic_info(soup, '实施日期'),
                    '中国标准分类号': self.get_basic_info(soup, '中国标准分类号'),
                    '国际标准分类号': "",
                    '主管部门': self.get_basic_info(soup, '主管部门'),
                    '行业分类': self.get_basic_info(soup, '行业分类'),
                    '备案号': "",
                    '起草单位': ', '.join(self.get_draft_units(soup)),
                    '起草人': ', '.join(self.get_draft_persons(soup))
                }
                
                # 国际标准分类号特殊处理
                dt_ics = soup.find('dt', class_='basicInfo-item name', string='国际标准分类号')
                if dt_ics:
                    dd_ics = dt_ics.find_next_sibling('dd')
                    if dd_ics:
                        span_ics = dd_ics.find('span')
                        if span_ics:
                            data['国际标准分类号'] = span_ics.get_text(strip=True)
                
                # 备案号特殊处理
                p_tag = soup.find('p', string=lambda t: t and '备案号' in t)
                if p_tag:
                    data['备案号'] = p_tag.get_text(strip=True).replace('备案号：', '').replace('。', '')
                
                with self.lock:
                    self.all_data.append(data)
                    self.success_count += 1
                
                return {'success': True, 'id': id_value, 'data': data}
                
            except Exception as e:
                if retry < max_retries - 1:
                    time.sleep(random.uniform(2, 4))
                    continue
                else:
                    with self.lock:
                        self.fail_count += 1
                    return {'success': False, 'id': id_value, 'error': str(e)}
    
    def crawl_all(self, batch_size=500, save_interval=1000):
        """
        批量爬取所有ID
        batch_size: 每批处理的ID数量
        save_interval: 每爬取多少条保存一次进度
        """
        ids = self.load_ids()
        total = len(ids)
        
        print(f"📊 开始爬取，共 {total} 条数据")
        print(f"⚙️  并发线程数: {self.max_workers}")
        print(f"💾 每 {save_interval} 条保存一次进度")
        print("=" * 80)
        
        start_time = time.time()
        
        # 分批处理
        for batch_start in range(0, total, batch_size):
            batch_ids = ids[batch_start:batch_start + batch_size]
            batch_num = batch_start // batch_size + 1
            
            print(f"\n📦 处理第 {batch_num} 批 ({batch_start + 1}-{min(batch_start + batch_size, total)}/{total})")
            
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_id = {
                    executor.submit(self.crawl_single_id, id_value): id_value 
                    for id_value in batch_ids
                }
                
                for future in as_completed(future_to_id):
                    id_value = future_to_id[future]
                    try:
                        result = future.result()
                        if result['success']:
                            if self.success_count % 50 == 0:
                                print(f"✅ 成功: {self.success_count} | 失败: {self.fail_count} | 进度: {(self.success_count + self.fail_count) / total * 100:.1f}%")
                        else:
                            print(f"❌ ID {id_value[:8]}... 失败: {result.get('error', 'Unknown')}")
                    except Exception as e:
                        print(f"⚠️  ID {id_value[:8]}... 异常: {e}")
            
            # 定期保存进度
            if (batch_start + batch_size) % save_interval < batch_size:
                self.save_progress()
                print(f"💾 进度已保存 (成功: {self.success_count}, 失败: {self.fail_count})")
        
        # 最终保存
        elapsed_time = time.time() - start_time
        self.save_final_results()
        
        print("\n" + "=" * 80)
        print(f"🎉 爬取完成！")
        print(f"✅ 成功: {self.success_count}")
        print(f"❌ 失败: {self.fail_count}")
        print(f"⏱️  耗时: {elapsed_time / 60:.2f} 分钟")
        print(f"📊 平均速度: {self.success_count / elapsed_time * 60:.1f} 条/分钟")
        print("=" * 80)
    
    def save_progress(self):
        """保存进度到Excel"""
        if self.all_data:
            df = pd.DataFrame(self.all_data)
            filename = 'db_progress.xlsx'
            df.to_excel(filename, index=False, engine='openpyxl')
    
    def save_final_results(self):
        """保存最终结果"""
        if self.all_data:
            df = pd.DataFrame(self.all_data)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'地方标准.xlsx'
            df.to_excel(filename, index=False, engine='openpyxl')
            print(f"📄 最终数据已保存至: {filename}")

if __name__ == "__main__":
    # 配置参数
    JSON_FILE = 'plan_pids_final_db.json'  # JSON文件名
    MAX_WORKERS = 10 # 并发线程数（建议5-10，太高可能被封）
    BATCH_SIZE = 500  # 每批处理数量
    SAVE_INTERVAL = 1000  # 每爬取多少条保存一次
    
    print("地方标准批量爬取程序")
    print("=" * 80)
    
    # 创建爬虫实例
    crawler = DBCrawler(json_file=JSON_FILE, max_workers=MAX_WORKERS)
    
    try:
        # 开始爬取
        crawler.crawl_all(batch_size=BATCH_SIZE, save_interval=SAVE_INTERVAL)
    except KeyboardInterrupt:
        print("\n⚠️用户中断，保存当前进度...")
        crawler.save_progress()
        print("进度已保存至 db_progress.xlsx")
    except Exception as e:
        print(f"\n程序出错: {e}")
        crawler.save_progress()
        print("已保存已爬取的数据")