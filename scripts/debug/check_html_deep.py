"""彻底检查HTML结构"""
import re

with open("C:/Users/25714/Desktop/项目/wanweigang-kb/app/static/index.html", "r", encoding="utf-8") as f:
    c = f.read()

# 1. 标签配对
opens = len(re.findall(r"<div[^>]*>", c))
closes = len(re.findall(r"</div>", c))
print(f"div: open={opens} close={closes} {'OK' if opens==closes else '❌ MISMATCH'}")

opens = len(re.findall(r"<script[^>]*>", c))
closes = len(re.findall(r"</script>", c))
print(f"script: open={opens} close={closes} {'OK' if opens==closes else '❌ MISMATCH'}")

opens = len(re.findall(r"<button[^>]*>", c))
closes = len(re.findall(r"</button>", c))
print(f"button: open={opens} close={closes} {'OK' if opens==closes else '❌ MISMATCH'}")

# 2. 检查 onclicks 中是否混了模板字面量
onclicks = re.findall(r'onclick="([^"]*)"', c)
bad_onclicks = [oc for oc in onclicks if "`" in oc or "${" in oc]
print(f"\nonclick总数: {len(onclicks)}")
if bad_onclicks:
    for bc in bad_onclicks[:5]:
        print(f"  ❌ onclick含模板: {bc[:60]}")

# 3. 检查 fetch URL 是否包含模板插值但没被正确解析
# 在JS代码块中的 fetch 调用
js_blocks = re.findall(r"<script[^>]*>(.*?)</script>", c, re.DOTALL)
# 只取最后一个（最大的inline script）
if js_blocks:
    main_js = js_blocks[-1]
    fetches = re.findall(r"fetch\(([^)]+)\)", main_js)
    for f in fetches:
        if "\\${" in f:
            print(f"  ❌ fetch有未转义模板: {f[:50]}")

# 4. 检查 #graph-connections 等容器是否存在
containers = ["graph-connections", "resonate-connections", "article-connections"]
for cont in containers:
    if f'id="{cont}"' in c:
        print(f"  ✅ 容器 #{cont} 存在")
    else:
        print(f"  ❌ 容器 #{cont} 缺失")

print("\n检查完成")
