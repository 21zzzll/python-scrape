import csv

input_file = 'data/s政府支持债券_detail.csv'
output_file = 'data/政府支持债券.csv'
bond_type = '政府支持债券'  # 你想区分的类型

with open(input_file, 'r', encoding='utf-8-sig') as fr, \
     open(output_file, 'w', newline='', encoding='utf-8-sig') as fw:
    reader = csv.reader(fr)
    writer = csv.writer(fw)

    rows = list(reader)
    # 原列名
    if rows:
        rows[0] = ['bond_type'] + rows[0]  # 添加新字段
        for i in range(1, len(rows)):
            rows[i] = [bond_type] + rows[i]
    writer.writerows(rows)

print('已生成带有bond_type字段的新CSV文件:', output_file)