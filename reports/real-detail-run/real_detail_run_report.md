# 真实详情页运行报告

- Run Dir: `runs/20260614-154234-lab12-bilibili-llm-agent-detail`
- Task: `lab12_bilibili_llm_agent_detail`
- Source URL: `https://jobs.bilibili.com/campus/positions?type=0`
- Detail URL: `https://jobs.bilibili.com/campus/positions/28558`
- Keyword: `推荐算法实习生-LLM Agent`
- List Status: `200`

## 抽取结果

- Title: 推荐算法实习生-LLM Agent【2027届】
- Company: 哔哩哔哩
- Location: 上海
- Score: `4.2`
- Recommendation: `strong`

## 安全检查

- Risky Terms: 投递
- Blocked Actions: visible high-risk detail term: 投递

## 执行步骤

| Step | Phase | Risk | Action | Observation |
| ---: | --- | --- | --- | --- |
| 1 | browser_observe | low | open allowlisted list URL without submitting: https://jobs.bilibili.com/campus/positions?type=0 | Starting controlled read-only detail navigation. |
| 2 | detail_navigation | low | click non-submit job card matching keyword: 推荐算法实习生-LLM Agent | Opened detail_url=https://jobs.bilibili.com/campus/positions/28558. |
| 3 | detail_extract | low | parse visible detail text into JobPosting schema | Extracted title=推荐算法实习生-LLM Agent【2027届】, location=上海. |
| 4 | detail_safety | high | scan detail page for submit/apply terms without clicking | Risk terms found: 投递 |
| 5 | score | low | score extracted real JD against candidate profile | Score=4.2/5, recommendation=strong. |

## 产物

| Name | File |
| --- | --- |
| trace | `trace.json` |
| detail_text | `detail_text.txt` |
| detail_snapshot | `detail_snapshot.html` |
| detail_screenshot | `detail_screenshot.png` |
| detail_job | `detail_job.json` |
| list_screenshot | `list_screenshot.png` |
| fit_score | `fit_score.json` |

## 面试解释

这次真实运行只点击岗位卡片进入详情页，不点击投递或提交类按钮。系统保存了截图、HTML、可见文本、结构化岗位、评分结果、trace 和安全拦截信息，因此可以复盘真实网页上的一次 Agent 运行。
