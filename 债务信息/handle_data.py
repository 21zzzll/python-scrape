import csv

# 输入文件
RESULTS_CSV = 's_results.csv'  # 债券代码,公告名称,公告链接
BOND_INFO_CSV = '深市债券.csv'  # 包含债券基本信息，其中有债券代码列
OUTPUT_CSV = '深市债券数据.csv'

# 读取债券基本信息，按债券代码建立索引
bond_dict = {}
with open(BOND_INFO_CSV, 'r', encoding='utf-8-sig', newline='') as f:
    reader = csv.reader(f)
    bond_header = next(reader)  # 读取表头
    for row in reader:
        if len(row) > 1:
            code = row[1]  # 债券代码在第2列（索引1）
            if code not in bond_dict:
                bond_dict[code] = row

# 按债券代码分组收集公告
announcements_dict = {}  # {债券代码: [(公告名称, 公告链接), ...]}
with open(RESULTS_CSV, 'r', encoding='utf-8-sig', newline='') as f:
    reader = csv.reader(f)
    next(reader)  # 跳过表头
    
    for row in reader:
        if len(row) >= 3:
            code = row[0]  # 债券代码
            announcement_name = row[1]  # 公告名称
            announcement_link = row[2]  # 公告链接
            
            if code not in announcements_dict:
                announcements_dict[code] = []
            announcements_dict[code].append((announcement_name, announcement_link))

# 合并数据：每个债券代码一行，多个公告用分号分隔
merged_rows = []
for code, announcements in announcements_dict.items():
    # 合并多个公告名称和链接（用分号分隔）
    names = '; '.join([ann[0] for ann in announcements])
    links = '; '.join([ann[1] for ann in announcements])
    
    # 查找对应的债券基本信息
    if code in bond_dict:
        merged_row = bond_dict[code] + [names, links]
    else:
        # 如果找不到基本信息，用空值填充基本信息部分
        merged_row = [''] * len(bond_header) + [names, links]
    merged_rows.append(merged_row)

# 构建输出表头
output_header = bond_header + ['公告名称', '公告链接']

# 写入合并后的文件
with open(OUTPUT_CSV, 'w', encoding='utf-8-sig', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(output_header)
    writer.writerows(merged_rows)

print(f'合并完成！共 {len(merged_rows)} 条记录，已保存到 {OUTPUT_CSV}')
print(f'输出列数：{len(output_header)} 列')