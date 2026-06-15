# Lab 10: 真实浏览器只读观察

前面 01-09 都是在可控 mock 页面上验证 Agent 的核心链路。Lab 10 开始接入真实网页，但第一步只做观察，不做点击、不做输入、不做投递。

## 本阶段新增了什么

- `browser-observe` 命令：打开白名单 URL，保存页面观察结果。
- `real_browser_observer.py`：基于 Playwright 的只读浏览器观察工具。
- `observation.json`：记录标题、最终 URL、HTTP 状态、文本长度、风险词。
- `page_text.txt`：页面可见文本。
- `page_snapshot.html`：页面 HTML 快照。
- `screenshot.png`：真实网页截图。
- `trace.json`：本次观察过程的可审计记录。

## 为什么先只读

真实招聘网站有登录、弹窗、验证码、动态渲染和真实投递按钮。如果一上来就让 Agent 自主点击，风险太高，也不好排查问题。

正确顺序是：

1. 先能打开白名单页面。
2. 再能保存页面文本、HTML 和截图。
3. 再做抽取和安全检查。
4. 最后才考虑带人工确认的动作执行。

## 运行命令

PowerShell：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot browser-preflight --url https://jobs.bilibili.com/campus/positions?type=0"
```

只读观察：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run jobpilot browser-observe --url https://jobs.bilibili.com/campus/positions?type=0 --task lab10_bilibili_observe"
```

如果提示缺少浏览器内核，可以先执行：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run python -m playwright install chromium"
```

如果提示缺少 `libnspr4`、`libnss3` 等系统库，需要在 WSL 里执行下面这条。它会要求输入 WSL 密码：

```powershell
wsl -e bash -lc "cd /mnt/c/Users/86191/Desktop/ai-agent-projects/projects/01-jobpilot-browser-agent && /home/ztr321ztr/.local/bin/uv run python -m playwright install-deps chromium"
```

## 面试表达

可以这样讲：

> 我没有直接让 Agent 操作真实招聘网站，而是先实现了只读观察工具。它只允许访问白名单域名，只保存页面文本、HTML、截图和 trace，不会点击投递按钮。这样可以先验证真实网页加载、动态渲染和截图能力，再逐步接入抽取、安全门控和人工确认。

## 你需要掌握

- mock 页面用于确定性评测，真实网页用于验证落地能力。
- `browser-observe` 是只读工具，不是自动投递工具。
- 白名单是第一层安全边界。
- trace 是复盘依据，能说明 Agent 当时看到了什么、保存了什么、有没有发现风险词。
