import json
from pathlib import Path
from typing import List, Dict
from datetime import datetime
from app.config import CLAUDE_PROJECTS_DIR


def scan_projects() -> List[Dict]:
    """扫描 ~/.claude/projects/，返回项目列表"""
    if not CLAUDE_PROJECTS_DIR.exists():
        return []
    
    projects = []
    for project_dir in CLAUDE_PROJECTS_DIR.iterdir():
        if not project_dir.is_dir():
            continue
        
        # 项目名从目录名提取（去掉前缀"-Users-zhangtianshuo-Desktop-"等）
        project_name = project_dir.name
        if project_name.startswith("-Users-"):
            # 提取最后一段路径作为项目名
            parts = project_name.split("-")
            project_name = parts[-1] if parts else project_dir.name
        
        # 统计该项目下的会话
        sessions = list(project_dir.glob("*.jsonl"))
        if not sessions:
            continue
        
        projects.append({
            "name": project_name,
            "path": str(project_dir),
            "session_count": len(sessions)
        })
    
    return projects


def parse_session(session_file: Path) -> Dict:
    """解析单个会话文件，提取元信息和对话片段"""
    messages = []
    user_count = 0
    assistant_count = 0
    min_time = None
    max_time = None
    
    with open(session_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                entry = json.loads(line.strip())
                
                # 提取时间戳
                if 'timestamp' in entry:
                    ts = entry['timestamp']
                    if min_time is None or ts < min_time:
                        min_time = ts
                    if max_time is None or ts > max_time:
                        max_time = ts
                
                # 提取对话内容
                if entry.get('type') == 'user':
                    user_count += 1
                    content = extract_text_content(entry.get('message', {}))
                    if content:
                        messages.append({
                            "role": "user",
                            "content": content,
                            "timestamp": entry.get('timestamp')
                        })
                
                elif entry.get('type') == 'assistant':
                    assistant_count += 1
                    content = extract_text_content(entry.get('message', {}))
                    if content:
                        messages.append({
                            "role": "assistant",
                            "content": content,
                            "timestamp": entry.get('timestamp')
                        })
                
                # 提取工具调用（命令执行等）
                elif entry.get('type') == 'tool_result':
                    tool_name = entry.get('name', 'unknown_tool')
                    result = entry.get('result', '')
                    # 截断过长结果
                    if isinstance(result, str) and len(result) > 500:
                        result = result[:500] + "...[truncated]"
                    messages.append({
                        "role": "tool",
                        "tool_name": tool_name,
                        "content": f"[Tool: {tool_name}]\n{result}",
                        "timestamp": entry.get('timestamp')
                    })
            
            except json.JSONDecodeError:
                continue
    
    return {
        "session_id": session_file.stem,
        "file_path": str(session_file),
        "message_count": len(messages),
        "user_messages": user_count,
        "assistant_messages": assistant_count,
        "time_range": {
            "start": min_time,
            "end": max_time
        },
        "messages": messages
    }


def extract_text_content(message: dict) -> str:
    """从消息对象中提取纯文本内容"""
    content_list = message.get('content', [])
    if isinstance(content_list, str):
        return content_list
    
    if isinstance(content_list, list):
        texts = []
        for item in content_list:
            if isinstance(item, dict) and item.get('type') == 'text':
                texts.append(item.get('text', ''))
        return '\n'.join(texts)
    
    return ''


def get_project_sessions(project_path: str) -> List[Dict]:
    """获取指定项目的所有会话（仅元信息）"""
    project_dir = Path(project_path)
    sessions = []
    
    for session_file in project_dir.glob("*.jsonl"):
        # 只返回基本信息，不解析完整对话
        try:
            parsed = parse_session(session_file)
            sessions.append({
                "session_id": parsed.get("session_id", session_file.stem),
                "file_path": parsed.get("file_path", str(session_file)),
                "message_count": parsed.get("message_count", 0),
                "time_range": parsed.get("time_range", {})
            })
        except Exception as e:
            print(f"Error parsing {session_file}: {e}")
            # 即使解析失败也返回基本信息
            sessions.append({
                "session_id": session_file.stem,
                "file_path": str(session_file),
                "message_count": 0,
                "time_range": {}
            })
    
    return sessions
