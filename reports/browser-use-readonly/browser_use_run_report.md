# Browser-use 只读运行报告

- Run Dir: `runs/20260614-170137-lab18-browser-use-qwen-readonly`
- Status: `completed`
- Done: `False`
- Successful: `None`
- Safety Block: `False`

## 部分观察

- 🔗 Navigated to https://jobs.bilibili.com/campus/positions?type=0
- On Bilibili campus recruitment page with 272 total positions across 28 pages. Found key AI-related position: '推荐算法实习生-LLM Agent【2027届】' in Shanghai (技术类). Need to scroll down to check for more content and high-risk buttons.
- 🔍 Scrolled down 1080px

## 错误

- LLM call timed out after 75 seconds. Keep your thinking and output short.
- 1 validation error for AgentOutput
  Invalid JSON: EOF while parsing a value at line 1 column 0 [type=json_invalid, input_value='', input_type=str]
    For further information visit https://errors.pydantic.dev/2.12/v/json_invalid
- Failed to complete task in maximum steps

## 降级策略

Use deterministic Playwright extraction or reduce browser-use task scope when model timeout/JSON errors occur.
