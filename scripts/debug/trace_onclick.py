"""追踪onclick中的模板残留"""
files = [
    "C:/Users/25714/Desktop/项目/wanweigang-kb/app/static/conn-panel.js",
    "C:/Users/25714/Desktop/项目/wanweigang-kb/app/static/index.html",
]
for fp in files:
    with open(fp, "r", encoding="utf-8") as f:
        lines = f.readlines()
    name = fp.split("/")[-1]
    for i, line in enumerate(lines):
        stripped = line.strip()
        # Check if line has onclick with template expressions that weren't evaluated
        if "onclick" in stripped and "${" in stripped:
            print(f"{name} L{i+1}: {stripped[:120]}")
        # Also check for template strings where ${} should be evaluated but are literal
        if "innerHTML" in stripped or "html +=" in stripped:
            if "${" in stripped:
                print(f"[可能正常] {name} L{i+1}: {stripped[:120]}")
