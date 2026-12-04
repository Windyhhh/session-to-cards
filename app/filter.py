import re
from typing import List, Dict, Set


# 常见技术关键词同义词表
TECH_SYNONYMS = {
    "docker": ["docker", "容器", "container", "dockerfile"],
    "kubernetes": ["kubernetes", "k8s", "kubectl", "pod", "deployment"],
    "redis": ["redis", "缓存", "cache"],
    "mysql": ["mysql", "数据库", "database", "sql"],
    "nginx": ["nginx", "反向代理", "proxy"],
    "git": ["git", "版本控制", "commit", "push", "pull"],
    "ci/cd": ["ci", "cd", "pipeline", "流水线", "构建", "部署"],
    "api": ["api", "接口", "endpoint", "restful"],
    "错误": ["error", "错误", "报错", "bug", "exception", "异常"],
    "部署": ["deploy", "部署", "发布", "上线"],
}


def extract_keywords(learning_goal: str) -> Set[str]:
    """从学习目标中提取关键词（含同义词扩展）"""
    keywords = set()
    goal_lower = learning_goal.lower()
    
    # 简单分词（中文按字、英文按空格）
    words = re.findall(r'[\w]+', goal_lower)
    keywords.update(words)
    
    # 同义词扩展
    for tech, synonyms in TECH_SYNONYMS.items():
        for syn in synonyms:
            if syn in goal_lower:
                keywords.update(synonyms)
                break
    
    return keywords


def score_message(message: Dict, keywords: Set[str]) -> float:
    """对单条消息打相关度分"""
    content = message.get('content', '').lower()
    
    # 关键词命中数
    hits = sum(1 for kw in keywords if kw in content)
    
    # 长度惩罚（过短或过长都降权）
    length = len(content)
    if length < 20:
        length_penalty = 0.5
    elif length > 2000:
        length_penalty = 0.8
    else:
        length_penalty = 1.0
    
    # 工具调用加权（命令、错误更重要）
    role_weight = 1.0
    if message.get('role') == 'tool':
        role_weight = 1.5
    
    return hits * length_penalty * role_weight


def filter_relevant_messages(
    messages: List[Dict],
    learning_goal: str,
    max_tokens: int = 30000
) -> Dict:
    """粗筛：按学习目标筛选相关消息片段，控制总token数"""
    
    keywords = extract_keywords(learning_goal)
    
    # 给每条消息打分
    scored = []
    for msg in messages:
        score = score_message(msg, keywords)
        if score > 0:
            scored.append({
                "message": msg,
                "score": score
            })
    
    # 按分数排序
    scored.sort(key=lambda x: x['score'], reverse=True)
    
    # 累积token直到上限（粗略估算：1 token ≈ 4 chars）
    selected = []
    total_chars = 0
    max_chars = max_tokens * 4
    
    for item in scored:
        msg_chars = len(item['message'].get('content', ''))
        if total_chars + msg_chars > max_chars:
            break
        selected.append(item['message'])
        total_chars += msg_chars
    
    # 是否截断
    is_truncated = len(scored) > len(selected)
    
    return {
        "selected_messages": selected,
        "total_messages": len(messages),
        "selected_count": len(selected),
        "is_truncated": is_truncated,
        "coverage": f"{len(selected)}/{len(scored)} relevant messages"
    }
