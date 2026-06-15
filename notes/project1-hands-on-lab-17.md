# Lab 17: 真实浏览器运行报告

Lab 16 保存的是离线评测报告。Lab 17 的目标是把真实浏览器跑出来的一次岗位详情页 run，也整理成可复盘报告。

## 本阶段新增了什么

- 新增 `real_run_report.py`：读取真实 run 目录，生成报告。
- 新增命令：`jobpilot report-detail-run --run-dir ...`
- 新增报告：
  - `reports/real-detail-run/real_detail_run_report.md`
  - `reports/real-detail-run/real_detail_run_report.json`
- 测试里新增真实 run 报告写入验证。

## 你不用掌握到什么程度

你不用背每一行代码，也不用能手写完整 Playwright 流程。

但是你必须能讲清楚下面 5 个问题：

- 输入是什么：一个招聘列表页 URL 和岗位关键词。
- Agent 做了哪几步：打开列表页、点击岗位卡片、读取详情页、抽取结构化岗位、安全扫描、评分。
- 每一步保存了什么：截图、HTML、可见文本、结构化岗位、评分、trace。
- 安全怎么做：只点击岗位卡片，不点击投递/提交；识别 `投递` 这类高风险词并记录 blocked action。
- 怎么证明不是一次性演示：真实 run 有报告，离线 fixture 有评测报告，两者互相补充。

## 运行命令

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot report-detail-run --run-dir runs/20260614-154234-lab12-bilibili-llm-agent-detail --report-dir reports/real-detail-run"
```

生成后看：

- `reports/real-detail-run/real_detail_run_report.md`
- `reports/real-detail-run/real_detail_run_report.json`

## 真实 run 报告里有什么

- 原始列表页 URL。
- 实际打开的详情页 URL。
- 匹配用的岗位关键词。
- 抽取出的岗位标题、公司、地点。
- 匹配分数和推荐层级。
- 发现的高风险词。
- 被阻止或需要人工确认的动作。
- Agent 执行步骤。
- 本次运行保存的所有产物路径。

## 和离线评测报告的区别

真实 run 报告回答：这次真实网页到底怎么跑的？

离线评测报告回答：一组固定样本上系统稳不稳？

所以面试时不要混在一起讲：

- `trace / real run report`：解释一次真实执行过程。
- `eval report`：解释系统质量和回归稳定性。

## 高频面试题

问：真实浏览器 run 和离线 fixture 评测为什么都要有？

答：真实浏览器 run 能证明系统能和真实网页交互，保存截图、HTML、文本和 trace。离线 fixture 评测能保证改代码后抽取、评分、安全逻辑不退化。前者偏集成验证，后者偏回归测试。

问：为什么真实 run 报告里要保存截图和 HTML？

答：因为网页可能变化。截图可以复盘当时页面长什么样，HTML 和可见文本可以复盘抽取输入是什么。如果抽取结果错了，可以判断是页面变化、文本读取问题，还是抽取规则问题。

问：为什么点击岗位卡片是允许的，但点击投递按钮不允许？

答：岗位卡片点击只是读取公开详情页，风险较低。投递、提交、确认申请会改变真实外部状态，必须进入人工确认流程，所以系统只记录风险，不自动执行。

问：你这个项目里的 human-in-the-loop 体现在哪里？

答：高风险动作不会自动执行，而是进入 blocked action 或需要人工确认。比如页面出现 `投递`，系统会记录风险词和拦截动作，但不会点击投递按钮。

问：如果真实 run 报告显示抽取结果错了，你会怎么排查？

答：先看截图和详情页文本，确认页面内容是否正常；再看 trace 中哪一步开始异常；然后看 `detail_job.json` 里结构化字段是否错；最后定位是页面读取、解析规则还是评分逻辑的问题。

## 面试表达

可以这样说：

> 我把真实浏览器执行结果也做成了可复盘报告。一次真实 run 会保存列表页截图、详情页截图、HTML、可见文本、结构化岗位、评分结果和 trace。报告里能看到 Agent 是如何打开岗位列表、点击非提交类岗位卡片、抽取详情、安全扫描并评分的。对于投递、提交这类高风险动作，系统只记录风险和 blocked action，不会自动执行。

## 最小代码掌握范围

你只需要重点看这几个入口：

- `real_browser_observer.py`：真实浏览器怎么打开页面、点击岗位卡片、保存截图和文本。
- `real_page_parser.py`：怎么把详情页文本抽成岗位结构。
- `scoring.py`：怎么按你的画像给岗位评分。
- `safety.py`：为什么投递/提交要人工确认。
- `real_run_report.py`：怎么把一次真实 run 汇总成报告。

## 你需要掌握

一句话：**不要背代码细节，要能解释数据从真实网页进入系统后，如何变成结构化岗位、评分、安全记录和可复盘报告。**

下一步会做一个项目一总复盘，把所有 Lab 串成一套面试版项目介绍。
