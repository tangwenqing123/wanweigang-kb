"""最终验证"""
import urllib.request, json

# 1. 页面加载
r = urllib.request.urlopen("http://127.0.0.1:8011/static/index.html")
page = r.read().decode("utf-8")
print("1. 页面: OK, " + str(len(page)) + " bytes")

# 2. conn-panel
r = urllib.request.urlopen("http://127.0.0.1:8011/static/conn-panel.js")
js = r.read().decode("utf-8")
print("2. conn-panel.js: OK, " + str(len(js)) + " bytes")
print("   showConnections: " + str("showConnections" in js))

# 3. API
r = urllib.request.urlopen("http://127.0.0.1:8011/api/links/concept/9")
d = json.loads(r.read())
ht = len(d["connections"]["hot_topics"])
print("3. 概念AI关联热点: " + str(ht) + " 条")

# 4. 容器
for cid in ["graph-connections", "resonate-connections", "article-connections"]:
    exists = 'id="' + cid + '"' in page
    print("4. #" + cid + ": " + ("存在" if exists else "缺失"))

# 5. onclick统计（conn-panel已无行内onclick）
panel_onclicks = js.count("onclick=")
page_onclicks = page.count("onclick=")
print("5. conn-panel.js中onclick: " + str(panel_onclicks) + " 处")
print("   index.html中onclick: " + str(page_onclicks) + " 处")
print("\n全部检查完成")
