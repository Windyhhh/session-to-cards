import os
from pathlib import Path

# LLM配置
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4")

# 数据库路径
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "cards.db"

# Claude Code会话目录
CLAUDE_PROJECTS_DIR = Path.home() / ".claude" / "projects"

# Token限制
MAX_CONTEXT_TOKENS = 30000  # 粗筛后进入LLM的最大token数

def get_llm_config():
    """返回LLM配置，如果API key缺失返回None"""
    if not LLM_API_KEY:
        return None
    return {
        "base_url": LLM_BASE_URL,
        "api_key": LLM_API_KEY,
        "model": LLM_MODEL
    }
