# Lab 13: 详情页抽取回归评测

Lab 12 证明了单个真实岗位详情页能跑通。Lab 13 的目标是把这件事变成可重复评测，避免项目只是“这次刚好成功”。

## 本阶段新增了什么

- `eval/fixtures/bilibili_llm_agent_detail.txt`：从真实 B 站详情页保存下来的稳定文本。
- `eval/detail_tasks.jsonl`：详情页抽取评测任务。
- `run_detail_eval`：重新抽取 JD、重新评分、检查关键字段。
- `jobpilot eval-detail`：输出详情页抽取通过率。

## 评测检查什么

- 标题是否正确。
- 地点是否正确。
- 职责里是否包含关键内容，比如 `大语言模型`、`Agent`、`LLM / Agent 工作流`、`自动化评测`。
- 要求里是否包含 `Prompt Engineering`、`RAG`、`工具调用`、`多 Agent 协作`。
- 是否识别出 `投递` 这类高风险词。
- 匹配评分是否达到最低阈值。

## 运行命令

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot eval-detail"
```

## 高频面试题

问：为什么 Agent 项目一定要做评测？

答：因为 Agent 会受页面结构、模型输出、网络状态和工具调用影响。没有评测，只能说明一次 demo 成功；有评测，才能说明系统在一组任务上稳定达到预期。

问：你评测的是最终效果还是中间过程？

答：两者都有。最终效果是字段抽取和评分是否正确；中间过程是 trace 里是否记录了详情导航、安全扫描和风险词。

问：为什么要保存 fixture？

答：真实网页会变，直接用线上页面做单元测试不稳定。保存真实页面文本作为 fixture，可以让抽取逻辑做确定性回归测试；线上浏览器观察则作为集成测试单独跑。

问：评测指标为什么用 accuracy？

答：目前任务量小，先用通过数 / 总数衡量稳定性。后续任务变多后，可以继续拆成字段准确率、风险识别准确率、评分阈值通过率和页面加载成功率。

## 你需要掌握

一句话：**Agent 不只是能跑，还要能被评测。**

面试时可以说：

> 我把真实详情页保存为 fixture，设计了回归任务，检查标题、地点、职责、要求、风险词和最低匹配分。这样每次改抽取器或评分器，都能用 `eval-detail` 验证没有把真实岗位抽取链路改坏。
