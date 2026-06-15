# Lab 08: Qwen-VL 截图理解 Smoke Test

这一阶段把项目从“只读 DOM/文本”推进到“能看截图”。真实招聘网站经常有复杂前端组件、隐藏字段、按钮文案变化，甚至按钮不是干净的 HTML 文本。视觉模型可以作为旁路检查，帮助 Agent 判断页面上是否出现了高风险投递动作。

## 本阶段新增了什么

- `screenshot_renderer.py`：把本地 mock 职位页渲染成一张 PNG 截图。
- `qwen_vision.py`：通过 DashScope/OpenAI-compatible 接口调用 Qwen-VL。
- `jobpilot qwen-vision-smoke`：生成截图，把截图发给视觉模型，并保存返回结果。
- `runs/<timestamp>-<task>/screenshot.png`：视觉模型实际看到的页面。
- `runs/<timestamp>-<task>/qwen_vision_response.json`：视觉模型返回的结构化判断。

## 为什么不直接完全依赖截图

DOM/文本抽取更稳定、更便宜，也更容易做确定性测试。截图理解适合处理“页面上看得见但 DOM 不好抽”的信息，比如复杂按钮、图片化内容、视觉状态和弹窗。

这个项目的设计是：

1. 主链路：DOM/文本抽取，得到职位标题、公司、地点、JD。
2. 安全链路：识别投递、提交、申请等高风险动作，强制人工确认。
3. 视觉旁路：用 Qwen-VL 检查截图中是否存在高风险按钮，作为补充证据。

## 面试表达

可以这样讲：

> 我没有把截图模型当成唯一事实来源。我的主链路是结构化抽取，因为它便宜、稳定、可评测；视觉模型主要用于真实网页里的兜底，比如按钮是复杂组件、页面文案变化、DOM 字段不可靠时，帮助 Agent 做风险动作识别。最后真正投递仍然走 Human-in-loop，不自动提交。

## 运行命令

PowerShell 里运行：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot qwen-vision-smoke --html-file mock_pages/ai_agent_platform_job_apply_now.html --task qwen_vision_smoke"
```

本地测试：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run pytest"
```

## 你需要掌握

- Qwen-VL 负责看图，不负责直接点按钮。
- `screenshot.png` 是模型输入，`qwen_vision_response.json` 是模型输出。
- 视觉模型可能会误判，所以它是辅助证据，不是最终执行依据。
- 高风险动作必须经过安全门控和人工确认。
