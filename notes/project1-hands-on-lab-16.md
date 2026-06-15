# Lab 16: 详情页评测报告落盘

Lab 15 已经能在终端里看到多岗位评测结果。Lab 16 的目标是把评测结果保存成文件，方便复盘、对比和面试展示。

## 本阶段新增了什么

- `write_detail_eval_report`：把详情页评测结果写成报告。
- `jobpilot eval-detail --report-dir ...`：命令行支持指定报告目录。
- `reports/detail-eval/detail_eval_report.json`：结构化报告，适合程序读取。
- `reports/detail-eval/detail_eval_report.md`：Markdown 报告，适合人直接阅读。
- 测试里新增报告写入验证，确保 JSON 和 Markdown 不会悄悄坏掉。

## 为什么要保存报告

只在终端输出有两个问题：

- 结果不容易长期保留。
- 很难对比“这次改代码前后，哪些指标变了”。

保存报告后，每次评测都可以留下证据。后续你改抽取器、评分器、安全策略时，可以拿报告对比是否退化。

## 报告里有什么

- 使用的候选人画像文件。
- 使用的评测任务文件。
- 总体通过率。
- 字段准确率。
- 职责关键词召回率。
- 要求关键词召回率。
- 风险词召回率。
- 评分阈值通过率。
- 推荐分层准确率。
- 按分数排序的岗位列表。
- 每个岗位的失败原因。

## 运行命令

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot eval-detail --report-dir reports/detail-eval"
```

生成后看这两个文件：

- `reports/detail-eval/detail_eval_report.md`
- `reports/detail-eval/detail_eval_report.json`

## 高频面试题

问：为什么 Agent 系统要做报告落盘？

答：因为 Agent 行为链路长，失败原因可能来自页面变化、抽取规则、模型输出、安全策略或评分逻辑。报告落盘可以把每次评测的指标和失败项保留下来，便于回归对比和问题定位。

问：JSON 报告和 Markdown 报告分别给谁用？

答：JSON 给程序用，后续可以接入可视化面板、CI 或自动对比脚本。Markdown 给人看，方便复盘、面试展示和写项目总结。

问：这和 trace 有什么区别？

答：trace 记录单次 Agent 执行过程，比如观察、抽取、安全检查、评分这些步骤。评测报告聚合多条任务的结果，看的是一组任务上的整体质量和失败分布。

问：为什么报告里要按分数排序？

答：因为这个项目最终服务的是岗位筛选和投递优先级。按分数排序能直接看到系统认为最值得投的岗位，也能检查强匹配岗位是否排在弱匹配和硬门槛岗位前面。

问：如果某次报告里 `recommendation_accuracy` 降了，你会怎么排查？

答：先看失败任务的推荐结果和分数，再看岗位文本命中了哪些能力组，最后检查评分器的加减分规则，比如硬门槛、地点、实习属性和 Agent / RAG / 工具调用等关键词是否被正确识别。

## 面试表达

可以这样说：

> 我把详情页评测结果同时保存成 JSON 和 Markdown。JSON 方便后续接自动化对比或可视化面板，Markdown 方便人工复盘。报告里会记录总体通过率、字段准确率、关键词召回、风险词召回、评分通过率和推荐分层准确率，还会按分数输出岗位排序，帮助判断评分器是否把强匹配岗位排在前面。

## 你需要掌握

一句话：**trace 解释一次 Agent 怎么跑，评测报告解释一组任务跑得稳不稳。**

下一步会把报告输出和真实浏览器抓取结果接起来，让真实网页观察结果也能进入同一套可复盘流程。
