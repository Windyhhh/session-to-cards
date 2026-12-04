#!/bin/bash
# session-to-cards 启动脚本
# 用法: ./start.sh  （或先 export 环境变量）
cd "$(dirname "$0")"

# LLM 配置从环境变量读取，未设置时提示
if [ -z "$LLM_API_KEY" ]; then
  echo "提示: 未设置 LLM_API_KEY，提取功能不可用（浏览/复习不受影响）"
  echo "用法: LLM_API_KEY=sk-xxx LLM_BASE_URL=https://xxx/v1 LLM_MODEL=xxx ./start.sh"
  echo "或先在浏览器「设置」页配置"
fi

echo "服务启动中... 打开 http://127.0.0.1:8000"
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
