import json
from typing import List, Dict, Optional
from openai import OpenAI
from app.config import get_llm_config


ANALYSIS_PROMPT = """你是一位资深技术导师，正在分析一段AI辅助编程的会话记录。你的任务是深度理解这段开发工作，为后续生成学习材料做准备。

学习目标（用户想重点学的方向）：{learning_goal}

以下是会话记录（第 {chunk_index}/{total_chunks} 部分）：

{messages}

请深度分析这段会话，输出JSON对象，包含：

{{
  "business_logic": ["这里描述这段会话涉及的业务/系统设计逻辑，例如：为什么要做这个功能、模块间如何协作、架构选型理由"],
  "knowledge_points": [{{"topic": "知识点名称", "detail": "具体内容，包含技术细节和原理"}}],
  "process": ["整体过程的关键步骤，按时间顺序"],
  "problems": [{{"issue": "遇到的问题/报错", "cause": "根本原因", "solution": "怎么解决的", "lesson": "可以学到什么"}}],
  "commands_tools": [{{"command_or_tool": "用过的命令/工具", "purpose": "用它做了什么"}}]
}}

要求：
- 只输出JSON，不要其他文字
- 内容必须来自会话原文，不得编造
- detail/solution要具体，包含实际的命令、代码、参数
- 如果这段会话与学习目标无关的内容居多，也如实提取有价值的部分"""


SYNTHESIS_PROMPT = """你是一位资深技术导师。前面已经分段分析了整个AI辅助编程会话，下面是各段的分析结果。

学习目标：{learning_goal}

各段分析：
{analyses}

现在请综合所有分段分析，生成最终的原子化学习卡片。输出JSON数组：

[
  {{
    "type": "concept|command|error-fix|decision|procedure",
    "front": "问题（考察一个具体的知识点/设计逻辑/问题处理）",
    "back": "答案（具体、可操作，包含命令/代码/原因/方案）",
    "source_excerpt": "来源依据（简述来自哪个环节）"
  }}
]

卡片设计原则：
1. 每张卡考察一个原子知识点，问题要能检验理解而非背诵
2. 必须覆盖：业务设计逻辑（为什么这么设计）、关键知识点、报错及解决、整体流程
3. 优先生成用户学习目标相关的卡片，其余有价值的也保留
4. 生成8-15张卡片
5. 只输出JSON数组"""


def _build_chunks(messages: List[Dict], max_chars: int = 15000) -> List[List[Dict]]:
    """把会话消息分块，每块约 max_chars 字符（块越小，分析输出越不容易被截断）"""
    chunks, current, size = [], [], 0
    for msg in messages:
        content = msg.get('content', '')
        # 压缩：每条消息最多保留 1200 字符
        if len(content) > 1200:
            content = content[:1200] + "…[截断]"
        msg_chars = len(content)
        if size + msg_chars > max_chars and current:
            chunks.append(current)
            current, size = [], 0
        current.append({**msg, 'content': content})
        size += msg_chars
    if current:
        chunks.append(current)
    return chunks


def _messages_to_text(messages: List[Dict]) -> str:
    lines = []
    for msg in messages:
        role = msg.get('role', 'unknown')
        if role == 'tool':
            tool = msg.get('tool_name', 'tool')
            lines.append(f"[执行了工具 {tool}] {msg.get('content', '')}")
        else:
            lines.append(f"[{role}] {msg.get('content', '')}")
    return "\n\n".join(lines)


def _call_llm(llm_config: Dict, system: str, user: str, max_tokens: int = 8000) -> str:
    client = OpenAI(
        base_url=llm_config["base_url"],
        api_key=llm_config["api_key"]
    )
    response = client.chat.completions.create(
        model=llm_config["model"],
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ],
        temperature=0.3,
        max_tokens=max_tokens
    )
    content = response.choices[0].message.content or ""
    return content.strip()


def _parse_json(text: str) -> Optional[dict | list]:
    """解析JSON，支持截断修复"""
    if not text:
        return None
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        inner = []
        for line in lines[1:]:
            if line.startswith("```"):
                break
            inner.append(line)
        text = "\n".join(inner).strip()
    # 直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # 对象类型：尝试抢救截断
    if text.find("{") != -1:
        result = _salvage_partial(text)
        if result:
            return result
    # 数组类型
    s = text.find("[")
    e = text.rfind("]")
    if s != -1 and e > s:
        try:
            return json.loads(text[s:e+1])
        except json.JSONDecodeError:
            pass
    return None


def _salvage_partial(text: str) -> Optional[dict]:
    """抢救被截断的JSON：逐字符扫描，遇到解析失败时回退到上一个完整元素边界"""
    best = None
    decoder = json.JSONDecoder()
    idx = text.find("{")
    if idx == -1:
        return None
    pos = idx
    while pos < len(text):
        try:
            obj, end = decoder.raw_decode(text, pos)
            if isinstance(obj, dict):
                best = obj
            pos = end
            # 跳过空白找下一个可能的起点
            while pos < len(text) and text[pos] in " \n\r\t":
                pos += 1
            if pos >= len(text):
                break
            # 尝试从当前文档继续（截断时raw_decode会抛异常）
            try:
                obj2, end2 = decoder.raw_decode(text, idx)
                if isinstance(obj2, dict):
                    best = obj2
                break
            except json.JSONDecodeError:
                break
        except json.JSONDecodeError:
            # 回退：找到 pos 之前最后一个 '}' 尝试在那里闭合
            prev = text.rfind("}", idx, pos + 1000000)
            if prev == -1:
                break
            # 尝试在prev+1处加闭合括号
            for cut in range(prev + 1, min(prev + 2, len(text)) + 1):
                candidate = text[:cut]
                # 计算需要补的括号
                opens = 0
                for ch in candidate:
                    if ch == '{': opens += 1
                    elif ch == '}': opens -= 1
                if opens > 0:
                    candidate += '}' * opens
                try:
                    obj = json.loads(candidate)
                    if isinstance(obj, dict):
                        best = obj
                    break
                except json.JSONDecodeError:
                    continue
            break
    return best


def analyze_and_extract(
    messages: List[Dict],
    learning_goal: str,
    llm_config: Optional[Dict] = None
) -> Dict:
    """两阶段提取：先分段深度分析，再综合生成卡片"""
    if not llm_config:
        return {"success": False, "error": "LLM配置缺失，请设置环境变量 LLM_API_KEY", "cards": [], "analysis": []}

    if not messages:
        return {"success": False, "error": "会话没有可分析的内容", "cards": [], "analysis": []}

    # 阶段1：分段深度分析
    chunks = _build_chunks(messages)
    analyses = []
    for i, chunk in enumerate(chunks):
        prompt = ANALYSIS_PROMPT.format(
            learning_goal=learning_goal,
            chunk_index=i + 1,
            total_chunks=len(chunks),
            messages=_messages_to_text(chunk)
        )
        try:
            raw = _call_llm(
                llm_config,
                "你是资深技术导师，擅长从开发会话中提炼结构化知识。只输出JSON。",
                prompt, max_tokens=16000
            )
            parsed = _parse_json(raw)
            if parsed and isinstance(parsed, dict):
                analyses.append(parsed)
        except Exception as e:
            # 单段失败不中断整体
            continue

    if not analyses:
        return {"success": False, "error": "所有分段分析均失败，请检查API配置", "cards": [], "analysis": []}

    # 阶段2：综合生成卡片
    # 每段分析压缩为精简字段，避免上下文过大
    compact = []
    for a in analyses:
        compact.append({
            "business_logic": a.get("business_logic", [])[:3],
            "knowledge_points": a.get("knowledge_points", [])[:5],
            "process": a.get("process", [])[:6],
            "problems": a.get("problems", [])[:3],
            "commands_tools": a.get("commands_tools", [])[:5],
        })
    analyses_text = json.dumps(compact, ensure_ascii=False)
    if len(analyses_text) > 50000:
        analyses_text = analyses_text[:50000]
    try:
        raw = _call_llm(
            llm_config,
            "你是资深技术导师，擅长把开发过程转化为学习卡片。只输出JSON数组。",
            SYNTHESIS_PROMPT.format(learning_goal=learning_goal, analyses=analyses_text),
            max_tokens=16000
        )
        cards = _parse_json(raw)
        if not isinstance(cards, list):
            cards = []
    except Exception as e:
        return {"success": False, "error": f"综合生成失败: {e}", "cards": [], "analysis": analyses}

    # 校验卡片
    valid = []
    for c in cards:
        if isinstance(c, dict) and c.get("front") and c.get("back"):
            c.setdefault("type", "concept")
            c.setdefault("source_excerpt", "")
            valid.append(c)

    return {
        "success": True,
        "cards": valid,
        "analysis": analyses,  # 结构化分析结果（业务逻辑/知识点/过程/问题）
        "chunk_count": len(chunks)
    }
