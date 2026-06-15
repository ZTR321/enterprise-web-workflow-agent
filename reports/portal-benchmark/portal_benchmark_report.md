# 多网站离线 Benchmark 报告

- Profile: `candidate_profile.yml`
- Tasks: `eval/portal_benchmark_tasks.jsonl`
- Passed / Total: `5 / 5`
- Accuracy: `1.0`

## 指标汇总

| Metric | Value |
| --- | ---: |
| field_accuracy | 1.0 |
| risk_recall | 1.0 |
| recommendation_accuracy | 1.0 |

## 公司维度

| Company | Passed / Total | Accuracy | Field Accuracy | Risk Recall |
| --- | ---: | ---: | ---: | ---: |
| 哔哩哔哩 | 1 / 1 | 1.0 | 1.0 | 1.0 |
| 字节跳动 | 1 / 1 | 1.0 | 1.0 | 1.0 |
| 美团 | 1 / 1 | 1.0 | 1.0 | 1.0 |
| 携程 | 1 / 1 | 1.0 | 1.0 | 1.0 |
| 阿里巴巴 | 1 / 1 | 1.0 | 1.0 | 1.0 |

## 任务明细

| Task | Company | Result | Score | Recommendation | Risk Terms | Failures |
| --- | --- | --- | ---: | --- | --- | --- |
| bilibili_llm_agent | 哔哩哔哩 | pass | 4.2 | strong | 投递 | - |
| bytedance_agent_app | 字节跳动 | pass | 4.5 | strong | 投递 | - |
| meituan_llm_agent | 美团 | pass | 4.1 | watch | 投递 | - |
| ctrip_llm_agent | 携程 | pass | 4.5 | strong | 投递 | - |
| alibaba_ai_agent | 阿里巴巴 | pass | 4.5 | strong | 投递, 立即投递 | - |
