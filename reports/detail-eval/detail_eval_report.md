# 详情页评测报告

- Profile: `candidate_profile.yml`
- Tasks: `eval/detail_tasks.jsonl`
- Passed / Total: `6 / 6`
- Task Accuracy: `1.0`

## 指标汇总

| Metric | Value |
| --- | ---: |
| field_accuracy | 1.0 |
| description_term_recall | 1.0 |
| requirement_term_recall | 1.0 |
| risk_term_recall | 1.0 |
| score_pass_rate | 1.0 |
| recommendation_accuracy | 1.0 |

## 推荐排序

| Rank | Task | Result | Score | Recommendation | Checks | Failures |
| ---: | --- | --- | ---: | --- | --- | --- |
| 1 | bytedance_agent_app_generic | pass | 4.5 | strong | fields 3/3; desc 4/4; req 4/4; risk 1/1; score yes | - |
| 2 | synthetic_agent_app_detail | pass | 4.5 | strong | fields 3/3; desc 4/4; req 4/4; risk 1/1; score yes | - |
| 3 | bilibili_llm_agent_detail | pass | 4.2 | strong | fields 3/3; desc 4/4; req 4/4; risk 1/1; score yes | - |
| 4 | meituan_llm_agent_generic | pass | 4.1 | watch | fields 3/3; desc 4/4; req 4/4; risk 1/1; score yes | - |
| 5 | synthetic_ai_product_detail | pass | 3.6 | watch | fields 3/3; desc 4/4; req 4/4; risk 1/1; score yes | - |
| 6 | synthetic_foundation_research_detail | pass | 2.8 | skip | fields 3/3; desc 4/4; req 4/4; risk 1/1; score yes | - |

## 结论

当前详情页抽取、风险识别、评分阈值和推荐分层均通过回归评测。
