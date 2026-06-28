"""项目文件结构"""
import os

root = "."
print("项目文件结构:")
exclude = {"__pycache__", ".git", "node_modules"}
for dirpath, dirnames, filenames in os.walk(root):
    dirnames[:] = [d for d in dirnames if d not in exclude]
    level = dirpath.replace(root, "").count(os.sep)
    indent = "  " * level
    folder = os.path.basename(dirpath) or "."
    print(indent + folder + "/")
    subindent = "  " * (level + 1)
    for f in sorted(filenames):
        fp = os.path.join(dirpath, f)
        size = os.path.getsize(fp)
        print(subindent + f + " (" + str(size) + " bytes)")
