# WanWeiGang KB - 垂直切片计划

## 🥇 第一阶段：地基

### Slice 0: 项目骨架
- FastAPI 空项目跑起来
- 目录结构：`app/` + `data/` + `scripts/`
- 依赖锁定到 `requirements.txt`
- 验证：`uvicorn app.main:app --reload` 能看到 Hello World

### Slice 1: PDF解析管道
- 选逻辑思维100讲（81篇，最结构化）做测试集
- 用 pymupdf 提取每篇的标题和正文
- 输出 JSON：`{"id": "wwg001", "title": "叙事：这个宇宙的第一性原理", "content": "...", "tags": ["叙事", "第一性原理"]}`
- 验证：跑完81篇，检查第一篇内容完整度

### Slice 2: 内容入库 — RAGFlow接入
- 利用已有的 RAGFlow 服务（API Key 在 TOOLS.md 里）
- 把 parsed JSON 通过 API 建知识库
- 验证：在 RAGFlow 网页上能搜到万维钢的内容

---

## 🥈 第二阶段：核心链路

### Slice 3: 热点 → 知识搜索
- API: `POST /api/resonate`
- 输入一个热点词（如"ChatGPT 替代人类"）
- 调用 RAGFlow 搜索 → 返回 Top5 相关文章 + 摘要
- 验证：curl 调用能看到返回

### Slice 4: 选题生成器
- API: `POST /api/topics`
- 热点+相关文章 → LLM 分析 → 生成3个选题（含角度+知识骨架）
- 验证：对同一个热点跑3次，选题不重复，有万维钢特色

### Slice 5: 文章生成
- API: `POST /api/write`
- 选定一个选题 → LLM 合成文章
- 输出 Markdown
- 验证：能生成一篇可读性合格的文章

---

## 🥉 第三阶段：可视化

### Slice 6: 概念提取 → 知识图谱底层
- 跑全部731篇PDF → LLM 批量提取核心概念 + 概念间关系
- 输出：nodes.json（概念节点）+ edges.json（概念连线）
- 验证：统计概念数 > 200，关系数 > 500

### Slice 7: 知识图谱 Web 可视化
- 用 D3.js 或 Three.js 渲染交互式知识图谱
- 节点可点击看详情，可缩放/拖拽
- 验证：打开页面，图谱可交互

---

## 🏆 第四阶段：整合

### Slice 8: 前端整合
- 一个简单的 Web 界面（Streamlit 或 Vue）
- 三个页面：热点输入页 / 选题结果页 / 图谱浏览页
- 验证：全流程走通，从输入热点到看到文章到看图谱

### Slice 9: 完善与润色
- 错误处理
- 提示词优化
- 小数据量跑测试
- 使用文档
