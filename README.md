# 🃏 session-to-cards

> 你用 AI 写了代码，但你真的学到东西了吗？

把每一次 AI 编程会话，变成你真正记得住的知识。

---

## 为什么需要它

用 AI 结对编程效率很高，但问题也很明显：**AI 写代码，你只是在旁边看**。项目做完了，报错怎么解决的、用了什么命令、架构为什么这么设计——一概想不起来。

session-to-cards 把这个过程反过来：

1. 读取你本机的 Claude Code 会话记录
2. 让 LLM 深度分析——业务逻辑、技术决策、报错原因、解决过程
3. 生成原子化问答卡片
4. 用 [FSRS](https://github.com/open-spaced-repetition/fsrs4anki) 算法安排间隔复习

**从旁观者变成真正的学习者。**

---

## 效果示例

从一次 k8s 部署会话中提取的卡片：

| 类型 | 问题 | 答案摘要 |
|------|------|----------|
| `decision` | 为什么 file-server 要把文件实体和元数据分离存储？ | 实体存对象存储承载大文件，元数据存 PG 支持分页/配额；解耦后应用层无状态，可水平扩展 |
| `error-fix` | 前端登录返回 404，根因是什么？ | client.ts 统一加了 `/api/v1` 前缀，但鉴权路由挂在 `/api/auth`，前缀错位导致 |
| `procedure` | 生产环境部署后端变更的标准流程？ | rsync 同步代码 → alembic upgrade head → systemctl restart |
| `command` | 如何查看 gunicorn 多副本的实际进程状态？ | `ps aux \| grep gunicorn` 确认 worker 数量和 PID |

---

## 快速开始

```bash
# 1. 克隆并安装依赖
git clone https://github.com/Windyhhh/session-to-cards
cd session-to-cards
pip install -r requirements.txt

# 2. 启动服务
LLM_API_KEY="sk-..." \
LLM_BASE_URL="https://api.openai.com/v1" \
LLM_MODEL="gpt-4" \
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3. 打开浏览器
open http://localhost:8000
```

> 不配置 LLM key 也能启动——浏览会话历史和复习已有卡片不需要 key。

---

## 使用流程

```
选择会话  →  输入学习目标  →  AI 深度分析  →  确认卡片  →  每日复习
```

**第一步：选会话**
自动扫描 `~/.claude/projects/`，按项目分组展示所有历史会话。

**第二步：输入学习目标**
用自然语言告诉它你想学什么，比如：
- "我想重点学 Docker 部署和报错处理"
- "帮我整理这个项目的整体架构和设计决策"
- "我想搞懂这次数据库迁移的完整流程"

**第三步：AI 两阶段分析**

- **阶段一**：分段读取会话，提取业务逻辑、知识点、整体过程、遇到的问题
- **阶段二**：综合所有分析，生成 8-15 张原子化问答卡片

**第四步：确认卡片**
LLM 生成的卡片先进入待确认队列，你可以编辑、删除，确认后才进入复习。

**第五步：间隔复习**
每天打开「今日复习」，翻面自答，按记忆程度评分（忘了 / 困难 / 记得 / 简单）。FSRS 算法根据你的评分决定下次复习时间——真正掌握的知识会越来越少出现，薄弱点会被反复强化。

---

## 技术栈

| 层 | 技术 |
|----|------|
| 后端 | Python 3.11 · FastAPI · SQLite |
| LLM | OpenAI 兼容接口（支持任意端点） |
| 记忆算法 | [FSRS 4.x](https://github.com/open-spaced-repetition/py-fsrs) |
| 前端 | 单 HTML 文件，无构建依赖 |

---

## 配置

| 环境变量 | 说明 | 默认值 |
|----------|------|--------|
| `LLM_API_KEY` | LLM 接口 key，提取功能必需 | — |
| `LLM_BASE_URL` | API 端点，兼容任意 OpenAI 格式接口 | `https://api.openai.com/v1` |
| `LLM_MODEL` | 模型名称 | `gpt-4` |

也可以在浏览器「设置」页直接配置，保存在本地 localStorage，不经过服务器。

---

## 隐私说明

- 所有会话数据留在本机，不上传
- LLM 调用只发送筛选后的会话片段（单次约 15k 字符）
- 卡片数据库存储在 `data/cards.db`，不会同步到任何云端

---

## 适合什么会话

消息数越多、开发过程越完整，提取质量越好：

- ✅ 功能开发全程（需求 → 实现 → 调试 → 部署）
- ✅ 报错排查过程（有问题 → 有分析 → 有解决）
- ✅ 架构设计讨论（有方案 → 有取舍 → 有决策）
- ⚠️ 只有几条对话的简短问答（提取内容有限）

---

## License

MIT
