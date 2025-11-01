import csv

# 读取dfbx_data.csv（包含链接、名称、日期）
data_dict = {}
with open('dfbx_data.csv', 'r', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    for row in reader:
        link = row['链接']
        data_dict[link] = {
            '名称': row['名称'],
            '日期': row['日期']
        }

# 读取dfbx_extracted_text.csv（包含链接、文本内容）
text_dict = {}
with open('dfbx_extracted_text.csv', 'r', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    for row in reader:
        link = row['链接']
        text_dict[link] = row['文本内容']

# 合并数据
results = []
# 使用dfbx_data.csv中的链接作为主键（因为它的数据更完整）
for link, data in data_dict.items():
    merged_row = {
        '名称': data['名称'],
        '日期': data['日期'],
        '文本内容': text_dict.get(link, '')  # 如果找不到对应的文本内容，则为空
    }
    results.append(merged_row)

# 如果有文本文件中的链接不在数据文件中，也添加进来
for link, text_content in text_dict.items():
    if link not in data_dict:
        merged_row = {
            '名称': '',
            '日期': '',
            '文本内容': text_content
        }
        results.append(merged_row)

# 输出到新的CSV文件
output_filename = 'dfbx_merged_data.csv'
with open(output_filename, 'w', encoding='utf-8-sig', newline='') as f:
    fieldnames = ['名称', '日期', '文本内容']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    
    # 写入表头
    writer.writeheader()
    
    # 写入数据
    for row in results:
        writer.writerow(row)

print(f'合并完成！共 {len(results)} 条记录，已保存到 {output_filename}')
print(f'其中匹配到的记录：{len([r for r in results if r["名称"]])} 条')