"""HTML/JS 结构检查"""
import re

with open("app/static/index.html", "r", encoding="utf-8") as f:
    html = f.read()

# 标签配对
print("标签配对:")
for tag in ["div", "script", "button", "span", "a", "p", "strong"]:
    opens = len(re.findall(r"<" + tag + r"[^>]*>", html))
    closes = len(re.findall(r"</" + tag + r">", html))
    ok = "✅" if opens == closes else "❌"
    print(f"  <{tag}>: {opens}/{closes} {ok}")

# 行内 onclick 检查（连接面板已改用事件委托）
onclicks_with_content = re.findall(r'onclick="([^"]*)"', html)
dynamic_onclicks = [oc for oc in onclicks_with_content if "${" in oc or "+" in oc or "'" in oc]
print(f"\n行内onclick: {len(onclicks_with_content)}")
if dynamic_onclicks:
    print(f"  ⚠️ 含动态内容的: {len(dynamic_onclicks)}")
    for oc in dynamic_onclicks[:5]:
        print(f"    {oc[:60]}")

# 静态文件
with open("app/static/conn-panel.js", "r", encoding="utf-8") as f:
    cp = f.read()
print(f"\nconn-panel.js: {len(cp)} 字符")
print(f"  showConnections: {cp.count('showConnections')} 处")

# API 端点引用
api_refs = re.findall(r"/api/[a-z/_-]+", html)
api_refs = set(api_refs)  # 去重
print(f"\n前端引用的API端点 ({len(api_refs)}):")
for ref in sorted(api_refs):
    print(f"  {ref}")

print("\n前端检查完成")
