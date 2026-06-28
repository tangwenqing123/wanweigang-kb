"""检查HTML中的JS语法问题"""
import re
with open("app/static/index.html", "r", encoding="utf-8") as f:
    content = f.read()

# 检查反引号成对
backtick_count = content.count("`")
templ_count = content.count("${")
print(f"文件大小: {len(content)} 字符")
print(f"反引号个数: {backtick_count}")
print(f"JS模板插值: {templ_count}")

if backtick_count % 2 != 0:
    print(f"\n❌ 反引号数量为奇数: {backtick_count}")
    # 找未闭合的位置
    lines = content.split("\n")
    for i, line in enumerate(lines, 1):
        bt = line.count("`")
        if bt % 2 != 0:
            print(f"  行{i}: {line.strip()[:100]}")

# 检查 onclick 中的引号嵌套
print("\n检查onclick引号...")
for i, line in enumerate(content.split("\n"), 1):
    if "onclick=" in line and "${" not in line:
        # 简单检查单引号嵌套
        sq = line.count("'")
        if sq > 0 and sq % 2 != 0:
            print(f"  可能问题 行{i}: {line.strip()[:120]}")

# 检查 encodeURIComponent 调用
print("\n检查encodeURIComponent调用...")
enc_count = content.count("encodeURIComponent")
print(f"  encodeURIComponent调用: {enc_count}")

# 检查 fetch URL 是否正确
print("\n检查API路径...")
fetch_count = content.count("fetch(")
print(f"  fetch调用: {fetch_count}")
# 列出所有fetch URL
urls = re.findall(r"fetch\(['\"`]([^'\"`]+)['\"`]", content)
for u in urls:
    print(f"  {u[:60]}")

print("\n✅ 检查完成")
