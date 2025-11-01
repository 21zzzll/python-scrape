import requests
from bs4 import BeautifulSoup
import pandas as pd
import json
import time
import os
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('crawl.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

class StandardCrawler:
    def __init__(self, proxy_config=None, max_workers=10, max_retries=3):
        """
        初始化爬虫
        
        Args:
            proxy_config: 代理配置字典 {'host', 'port', 'username', 'password'}
            max_workers: 线程数（建议5-20之间）
            max_retries: 失败重试次数
        """
        self.proxy_config = proxy_config
        self.max_workers = max_workers
        self.max_retries = max_retries
        self.lock = Lock()
        self.success_count = 0
        self.fail_count = 0
        
        # 设置代理
        if proxy_config:
            proxy_url = f"http://{proxy_config['username']}:{proxy_config['password']}@{proxy_config['host']}:{proxy_config['port']}"
            self.proxies = {
                'http': proxy_url,
                'https': proxy_url
            }
            logging.info(f"已配置代理: {proxy_config['host']}:{proxy_config['port']}")
        else:
            self.proxies = None
            logging.info("未使用代理")
    
    def get_basic_info(self, soup, label_name):
        """查找dt对应的dd值"""
        dt = soup.find('dt', class_='basicInfo-item name', string=label_name)
        if dt:
            dd = dt.find_next_sibling('dd', class_='basicInfo-item value')
            return dd.get_text(strip=True) if dd else ""
        return ""
    
    def get_draft_units(self, soup):
        """提取起草单位"""
        draft_units = []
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
        url = f"https://std.samr.gov.cn/hb/search/stdHBDetailed?id={id_value}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
        }
        
        for attempt in range(self.max_retries):
            try:
                r = requests.get(
                    url=url, 
                    headers=headers, 
                    proxies=self.proxies,
                    timeout=15
                )
                r.raise_for_status()
                soup = BeautifulSoup(r.text, 'html.parser')
                
                # 提取数据
                data = {
                    'ID': id_value,
                    '行业标准名称': soup.find('h4').get_text(strip=True) if soup.find('h4') else "",
                    '现行状态': soup.find('span', class_='label-primary').get_text(strip=True) if soup.find('span', class_='label-primary') else "",
                    '标准号': self.get_basic_info(soup, '标准号'),
                    '发布日期': self.get_basic_info(soup, '发布日期'),
                    '实施日期': self.get_basic_info(soup, '实施日期'),
                    '中国标准分类号': self.get_basic_info(soup, '中国标准分类号'),
                    '国际标准分类号': soup.find('dt', string='国际标准分类号').find_next_sibling('dd').find('span').get_text(strip=True) if soup.find('dt', string='国际标准分类号') else "",
                    '归口单位': soup.find('dt', string='归口单位').find_next_sibling('dd').find('a').get_text(strip=True) if soup.find('dt', string='归口单位') else "",
                    '主管部门': soup.find('dt', string='主管部门').find_next_sibling('dd').find('a').get_text(strip=True) if soup.find('dt', string='主管部门') else "",
                    '行业分类': self.get_basic_info(soup, '行业分类'),
                    '备案号': soup.find('p', string=lambda t: t and '备案号' in t).get_text(strip=True).replace('备案号：', '').replace('。', '') if soup.find('p', string=lambda t: t and '备案号' in t) else "",
                    '起草单位': ', '.join(self.get_draft_units(soup)),
                    '起草人': ', '.join(self.get_draft_persons(soup)),
                }
                
                with self.lock:
                    self.success_count += 1
                
                return data
            
            except Exception as e:
                if attempt < self.max_retries - 1:
                    time.sleep(1 * (attempt + 1))  # 递增延迟
                    continue
                else:
                    # 最后一次重试失败
                    with self.lock:
                        self.fail_count += 1
                    
                    logging.warning(f"ID {id_value[:20]} 失败: {str(e)[:50]}")
                    return {
                        'ID': id_value,
                        '行业标准名称': '', '现行状态': '', '标准号': '',
                        '发布日期': '', '实施日期': '', '中国标准分类号': '',
                        '国际标准分类号': '', '归口单位': '', '主管部门': '',
                        '行业分类': '', '备案号': '', '起草单位': '', '起草人': '',
                        '爬取状态': f'失败: {str(e)[:80]}',
                        '重试次数': attempt,
                        '爬取时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }
    
    def save_checkpoint(self, data, output_file, completed_ids, progress_file):
        """保存检查点"""
        df = pd.DataFrame(data)
        df.to_excel(output_file, index=False, engine='openpyxl')
        
        with open(progress_file, 'w', encoding='utf-8') as f:
            json.dump(list(completed_ids), f, ensure_ascii=False)
        
        logging.info(f"检查点已保存: {len(data)}条数据, 成功:{self.success_count}, 失败:{self.fail_count}")
    
    def crawl_batch(self, json_file, output_excel='行业标准_批量.xlsx', 
                    progress_file='crawl_progress.json', checkpoint_interval=50):
        """
        批量爬取
        
        Args:
            json_file: 包含ID列表的JSON文件
            output_excel: 输出Excel文件名
            progress_file: 进度文件
            checkpoint_interval: 每爬取多少条保存一次（建议50-100）
        """
        # 读取ID列表
        with open(json_file, 'r', encoding='utf-8') as f:
            all_ids = json.load(f)
        
        # 加载已完成的ID
        completed_ids = set()
        if os.path.exists(progress_file):
            with open(progress_file, 'r', encoding='utf-8') as f:
                completed_ids = set(json.load(f))
        
        # 加载已有数据
        all_data = []
        if os.path.exists(output_excel):
            existing_df = pd.read_excel(output_excel)
            all_data = existing_df.to_dict('records')
            self.success_count = sum(1 for d in all_data if d.get('爬取状态') == '成功')
            self.fail_count = len(all_data) - self.success_count
        
        # 过滤出待爬取的ID
        pending_ids = [id_val for id_val in all_ids if id_val not in completed_ids]
        
        total = len(all_ids)
        already_done = len(completed_ids)
        remaining = len(pending_ids)
        
        logging.info("=" * 70)
        logging.info(f"总ID数: {total} | 已完成: {already_done} | 待爬取: {remaining}")
        logging.info(f"线程数: {self.max_workers} | 检查点间隔: {checkpoint_interval}")
        logging.info("=" * 70)
        
        if remaining == 0:
            logging.info("所有数据已爬取完成！")
            return
        
        start_time = time.time()
        
        # 使用线程池并发爬取
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_id = {executor.submit(self.crawl_single_id, id_val): id_val 
                           for id_val in pending_ids}
            
            # 处理完成的任务
            for i, future in enumerate(as_completed(future_to_id), 1):
                id_val = future_to_id[future]
                
                try:
                    result = future.result()
                    all_data.append(result)
                    completed_ids.add(id_val)
                    
                    # 显示进度
                    if result['爬取状态'] == '成功':
                        std_no = result['标准号']
                        name = result['行业标准名称'][:30]
                        logging.info(f"[{already_done + i}/{total}] ✓ {std_no} - {name}")
                    else:
                        logging.warning(f"[{already_done + i}/{total}] ✗ {id_val[:20]}")
                    
                    # 定期保存检查点
                    if i % checkpoint_interval == 0:
                        self.save_checkpoint(all_data, output_excel, completed_ids, progress_file)
                        
                        # 计算预估时间
                        elapsed = time.time() - start_time
                        speed = elapsed / i
                        eta = speed * (remaining - i)
                        logging.info(f"进度: {i}/{remaining} | 速度: {speed:.2f}秒/条 | 预计剩余: {eta/60:.1f}分钟")
                
                except Exception as e:
                    logging.error(f"处理ID {id_val} 时出错: {e}")
        
        # 最终保存
        self.save_checkpoint(all_data, output_excel, completed_ids, progress_file)
        
        # 清理进度文件
        if os.path.exists(progress_file):
            os.remove(progress_file)
            logging.info("进度文件已清理")
        
        # 统计
        elapsed_time = time.time() - start_time
        logging.info("=" * 70)
        logging.info("✅ 爬取完成！")
        logging.info(f"总数: {total} | 成功: {self.success_count} | 失败: {self.fail_count}")
        logging.info(f"耗时: {elapsed_time/60:.2f}分钟 | 平均: {elapsed_time/remaining:.2f}秒/条")
        logging.info(f"数据已保存到: {output_excel}")
        logging.info("=" * 70)


def main():
    """主函数"""
    
    # ==================== 配置区域 ====================
    
    # 代理配置（巨量代理）
    proxy_config = {
        'host': 't71.juliangip.cc',
        'port': 29157,
        'username': '13602664935',
        'password': 'rCVPkJPZ'
    }
    
    # 文件配置
    json_file = 'plan_pids_final_hb.json'      # 输入：ID列表JSON文件
    output_excel = '行业标准.xlsx'      # 输出：Excel文件
    progress_file = 'crawl_progress.json'   # 进度文件
    
    # 爬取配置
    max_workers = 15        # 并发线程数（建议10-20，根据代理性能调整）
    max_retries = 3         # 失败重试次数
    checkpoint_interval = 50  # 每50条保存一次
    
    # ===================================================
    
    # 创建爬虫实例
    crawler = StandardCrawler(
        proxy_config=proxy_config,
        max_workers=max_workers,
        max_retries=max_retries
    )
    
    # 开始爬取
    crawler.crawl_batch(
        json_file=json_file,
        output_excel=output_excel,
        progress_file=progress_file,
        checkpoint_interval=checkpoint_interval
    )


if __name__ == "__main__":
    main()