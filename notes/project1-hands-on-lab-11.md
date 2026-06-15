# Lab 11: 从真实页面文本抽取职位卡片

Lab 10 证明了浏览器能打开真实招聘页，并保存 `page_text.txt`、HTML、截图和 trace。Lab 11 的目标是把页面可见文本继续转成结构化职位卡片。

## 本阶段新增了什么

- `real_page_parser.py`：从真实页面可见文本里抽取职位卡片。
- `ObservedJobCard`：职位卡片结构，包括标题、公司、地点、类别、实习类型、发布时间。
- `browser-extract-list` 命令：读取某次 `browser-observe` 的 run 目录，生成 `job_cards.json`。
- 轻量排序：优先展示 Agent、LLM、大模型、算法、推荐、上海、技术类实习相关岗位。

## 运行命令

PowerShell：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot browser-extract-list --run-dir runs/20260614-152743-lab10-bilibili-observe"
```

## 你需要理解

真实网页 Agent 的链路不是一步到位的：

1. 浏览器观察：保存页面当前状态。
2. 文本抽取：把页面文本转成职位卡片。
3. 候选排序：用目标关键词做初筛。
4. 深度详情页：后续再进入单个岗位详情页抽 JD。

这一步还不是完整 JD 评估，因为列表页只有标题、地点、类别和发布时间，没有完整职责和要求。它的作用是先从几百个岗位里筛出值得点开的候选。

## 面试表达

可以这样讲：

> 我把真实网页处理拆成两层：第一层只读观察，保存页面文本和截图；第二层从可见文本抽取职位卡片。列表页信息不够完整，所以我只做轻量排序，不直接给最终匹配结论。真正的匹配评分要等进入岗位详情页，抽到职责和要求后再做。
