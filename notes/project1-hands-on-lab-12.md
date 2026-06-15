# Lab 12: 进入真实岗位详情页并抽完整 JD

Lab 11 只能从列表页抽职位卡片，信息还不够完整。Lab 12 开始进入真实岗位详情页，但仍然只读：只点击岗位卡片打开详情，不点击“投递简历”。

## 本阶段新增了什么

- `browser-observe-detail`：从列表页点击匹配关键词的岗位，打开详情页。
- `detail_text.txt`：详情页可见文本。
- `detail_snapshot.html`：详情页 HTML 快照。
- `detail_screenshot.png`：详情页截图。
- `detail_job.json`：从详情页抽出的结构化 JD。
- `fit_score.json`：用你的 profile 对真实 JD 做匹配评分。
- `trace.json`：记录列表观察、详情导航、JD 抽取、安全扫描、评分。

## 运行命令

PowerShell：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot browser-observe-detail --url https://jobs.bilibili.com/campus/positions?type=0 --keyword '推荐算法实习生-LLM Agent' --task lab12_bilibili_llm_agent_detail"
```

## 你需要理解

这一步是从“列表页初筛”进入“详情页深度评估”：

1. 列表页只知道标题、地点、类别、发布时间。
2. 详情页才能看到工作职责和工作要求。
3. 只有抽到完整职责和要求，匹配评分才有意义。
4. 详情页出现“投递简历”是高风险动作，只记录，不点击。

## 高频面试题

问：为什么列表页不能直接做最终评分？

答：列表页信息太少，只适合初筛。最终评分需要岗位职责和岗位要求，否则容易因为标题关键词误判。

问：你这个 Agent 有没有自动投递？

答：没有。投递是高风险动作。系统只会识别并记录“投递简历”按钮，真正提交必须人工确认。

问：为什么你用 trace？

答：trace 是可观测性和可复盘的基础。它记录 Agent 访问了哪个页面、抽到了什么字段、是否发现风险动作、评分结果是什么。面试官追问错误时，可以用 trace 定位是页面加载问题、抽取问题，还是评分问题。

问：这个项目和普通爬虫有什么区别？

答：普通爬虫通常只抓数据；这个项目是 Agent 工作流：先观察页面，再结构化抽取，再做安全门控，再结合候选人 profile 评分，还保留截图和 trace 供人工复核。
