import requests
from bs4 import BeautifulSoup
import time
import random
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

class PlanCrawler:
    def __init__(self, max_workers=8):
        self.max_workers = max_workers
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
        })
           # 代理IP配置
        proxy_config = {
            'host': 't71.juliangip.cc',
            'port': 29157,
            'username': '13602664935',
            'password': 'rCVPkJPZ'
        }
   
        # 构建代理URL
        proxy_url = f"http://{proxy_config['username']}:{proxy_config['password']}@{proxy_config['host']}:{proxy_config['port']}"
   
        # 设置代理
        self.proxies = {
            'http': proxy_url,
            'https': proxy_url
        }
        
        self.all_pids = []
        self.lock = threading.Lock()
        self.completed_pages = set()
        self.failed_pages = []
    
    def crawl_single_page(self, page_no):
        """爬取单页数据"""
        try:
            url = f"https://std.samr.gov.cn/search/stdPage?q=&tid=db&pageNo={page_no}"
            
            time.sleep(random.uniform(0.3, 1.0))
            
            response = self.session.get(url, proxies=self.proxies, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            links_with_pid = soup.find_all('a', attrs={'pid': True})
            
            page_pids = []
            for link in links_with_pid:
                pid = link.get('pid')
                if pid:
                    page_pids.append(pid)
            
            with self.lock:
                self.all_pids.extend(page_pids)
                self.completed_pages.add(page_no)
            
            return {
                'page_no': page_no,
                'pids': page_pids,
                'success': True
            }
            
        except Exception as e:
            with self.lock:
                self.failed_pages.append(page_no)
            return {
                'page_no': page_no,
                'pids': [],
                'success': False,
                'error': str(e)
            }
    
    def crawl_all_pages(self, start_page=1, end_page=11310):
        """爬取所有页面"""
        print(f"开始爬取plan类型，第{start_page}到第{end_page}页")
        
        all_pages = list(range(start_page, end_page + 1))
        
        # 分批处理
        batch_size = 100
        for batch_start in range(0, len(all_pages), batch_size):
            batch_pages = all_pages[batch_start:batch_start + batch_size]
            
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_page = {
                    executor.submit(self.crawl_single_page, page_no): page_no 
                    for page_no in batch_pages
                }
                
                for future in as_completed(future_to_page):
                    page_no = future_to_page[future]
                    try:
                        result = future.result()
                        if result['success']:
                            print(f"plan 第{page_no}页完成 提取{len(result['pids'])}个")
                        else:
                            print(f"plan 第{page_no}页失败")
                    except Exception as e:
                        print(f"plan 第{page_no}页异常")
            
            # 每批次后保存进度
            self.save_progress()
            print(f"plan批次完成 累计{len(self.all_pids)}个PID")
        
        # 最终处理
        unique_pids = list(set(self.all_pids))
        print(f"\nplan爬取完成 成功{len(self.completed_pages)}页 失败{len(self.failed_pages)}页")
        print(f"提取{len(self.all_pids)}个PID 去重后{len(unique_pids)}个")
        
        # 保存结果
        self.save_final_results(unique_pids)
        return unique_pids
    
    def save_progress(self):
        """保存进度"""
        progress = {
            'completed_pages': list(self.completed_pages),
            'all_pids': self.all_pids,
            'failed_pages': self.failed_pages
        }
        with open('plan_progress.json', 'w', encoding='utf-8') as f:
            json.dump(progress, f, ensure_ascii=False, indent=2)
    
    def save_final_results(self, unique_pids):
        """保存最终结果"""
        with open('plan_pids_final_db.json', 'w', encoding='utf-8') as f:
            json.dump(unique_pids, f, ensure_ascii=False, indent=2)
        
        with open('plan_pids_final.txt', 'w', encoding='utf-8') as f:
            for pid in unique_pids:
                f.write(f"{pid}\n")
        
        print("plan结果已保存")

if __name__ == "__main__":
    print("plan类型PID提取程序")
    
    crawler = PlanCrawler(max_workers=8)
    
    try:
        pids = crawler.crawl_all_pages(start_page=1, end_page=11310)
        
        if pids:
            print(f"plan成功提取{len(pids)}个唯一PID")
        else:
            print("plan没有提取到PID数据")
            
    except KeyboardInterrupt:
        print("用户中断程序，进度已保存")
    except Exception as e:
        print(f"程序出错: {e}")
    
    print("plan程序结束")