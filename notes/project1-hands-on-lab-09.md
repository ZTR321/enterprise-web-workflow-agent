# Lab 09: 把视觉结果接入安全门控

Lab 08 证明了 Qwen-VL 能看懂截图，但这还只是“模型回答”。真实 Agent 系统不能停在这里，必须把模型回答变成安全策略能使用的结构化证据。

## 本阶段新增了什么

- `VisionSafetyEvidence`：视觉安全证据的数据结构。
- `normalize_vision_safety`：把 Qwen-VL 返回的 JSON 归一化成稳定字段。
- `attach_vision_safety`：把视觉证据写回 `WorkflowTrace`。
- `vision_safety` phase：trace 里新增一个可审计阶段。

## 为什么要做这一层

模型输出经常不稳定，比如有时会包在 Markdown 代码块里，有时字段缺失，有时动作列表格式不一致。安全门控不能直接依赖一段自然语言，它需要稳定字段：

- 是否存在高风险投递动作。
- 页面上看到了哪些动作。
- 安全决策是阻断并请求人工确认，还是没有视觉阻断。
- 触发原因是什么。

## 面试表达

可以这样讲：

> 视觉模型只负责提供证据，不直接决定执行动作。我会把它的输出归一化成 `VisionSafetyEvidence`，再由安全门控读取字段。如果截图里出现“立即投递”这类动作，系统会把决策记成 `block_and_request_human_confirmation`，并写入 trace。这样后续复盘时可以看到：阻断是 DOM 规则触发的，还是视觉证据触发的。

## 你需要看懂的代码

- `models.py`：新增 `VisionSafetyEvidence`。
- `vision_safety.py`：把模型返回变成安全证据。
- `qwen_vision.py`：在保存模型响应时同步保存 `vision_safety`。
- `workflow.py`：保存 trace 时会输出视觉安全部分。

## 运行命令

PowerShell：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run pytest"
```

再跑一次视觉 smoke：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot qwen-vision-smoke --html-file mock_pages/ai_agent_platform_job_apply_now.html --task qwen_vision_safety_gate"
```

输出里应该能看到：

```text
Vision safety decision: block_and_request_human_confirmation
```

## 高频追问

问：为什么不让视觉模型直接点“投递”？

答：因为投递是高风险动作。视觉模型只能提供“页面上有投递按钮”的证据，真正执行前必须经过规则门控和人工确认。

问：DOM 已经能识别按钮了，为什么还要视觉模型？

答：DOM 是主链路，视觉是旁路兜底。真实网页可能有复杂组件、图片按钮、动态渲染或字段混乱，视觉证据能补充判断页面当前状态。
