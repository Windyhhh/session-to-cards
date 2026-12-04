# session-to-cards

从 AI 编程会话中提取知识卡片，用 FSRS 间隔重复巩固学习。

## 快速开始

```bash
# 1. 安装依赖
cd /Users/zhangtianshuo/Desktop/ai/session-to-cards
pip install -r requirements.txt

# 2. 配置LLM（可选，不配置只能浏览/复习已有卡片）
export LLM_API_KEY="your-api-key"
export LLM_BASE_URL="https://api.openai.com/v1"  # 可选，默认OpenAI
export LLM_MODEL="gpt-4"  # 可选，默认gpt-4

# 3. 启动服务
uvicorn app.main:app --reload

# 4. 打开浏览器
open http://localhost:8000
```

## 功能

- 扫描本机 Claude Code 会话（`~/.claude/projects/`）
- 输入学习目标（如"我想学Docker部署"），自动提取相关知识卡片
- 卡片确认后进入 FSRS 复习队列
- 每日到期卡片提醒

## 隐私

所有数据本地处理，仅 LLM 调用外发筛选后的片段（约30k tokens以内）。
会话原文不上传，数据库存储在 `data/cards.db`。

## 环境变量

- `LLM_API_KEY`：必需（提取功能），OpenAI兼容接口的API key
- `LLM_BASE_URL`：可选，默认 `https://api.openai.com/v1`
- `LLM_MODEL`：可选，默认 `gpt-4`
