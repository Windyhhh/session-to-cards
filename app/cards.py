import sqlite3
import uuid
from datetime import datetime
from typing import List, Dict, Optional
from app.config import DB_PATH


def init_db():
    """初始化数据库表"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS cards (
            id          TEXT PRIMARY KEY,
            session_id  TEXT NOT NULL,
            project     TEXT NOT NULL,
            type        TEXT NOT NULL DEFAULT 'concept',
            front       TEXT NOT NULL,
            back        TEXT NOT NULL,
            source_excerpt TEXT DEFAULT '',
            status      TEXT NOT NULL DEFAULT 'pending',
            created_at  TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id          TEXT PRIMARY KEY,
            card_id     TEXT NOT NULL REFERENCES cards(id),
            due         TEXT NOT NULL,
            stability   REAL NOT NULL DEFAULT 0,
            difficulty  REAL NOT NULL DEFAULT 0,
            elapsed_days INTEGER NOT NULL DEFAULT 0,
            scheduled_days INTEGER NOT NULL DEFAULT 0,
            reps        INTEGER NOT NULL DEFAULT 0,
            lapses      INTEGER NOT NULL DEFAULT 0,
            state       INTEGER NOT NULL DEFAULT 0,
            last_review TEXT
        );
    """)
    conn.commit()
    conn.close()


def _row_to_card(row) -> Dict:
    return {
        "id": row[0], "session_id": row[1], "project": row[2],
        "type": row[3], "front": row[4], "back": row[5],
        "source_excerpt": row[6], "status": row[7], "created_at": row[8]
    }


def add_pending_cards(cards: List[Dict], session_id: str, project: str) -> List[str]:
    """批量写入待确认卡片，返回生成的 id 列表"""
    conn = sqlite3.connect(DB_PATH)
    ids = []
    for card in cards:
        card_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO cards(id,session_id,project,type,front,back,source_excerpt,status,created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (card_id, session_id, project,
             card.get("type", "concept"),
             card["front"], card["back"],
             card.get("source_excerpt", ""),
             "pending",
             datetime.utcnow().isoformat())
        )
        ids.append(card_id)
    conn.commit()
    conn.close()
    return ids


def list_pending_cards(project: Optional[str] = None) -> List[Dict]:
    conn = sqlite3.connect(DB_PATH)
    if project:
        rows = conn.execute(
            "SELECT id,session_id,project,type,front,back,source_excerpt,status,created_at "
            "FROM cards WHERE status='pending' AND project=? ORDER BY created_at DESC",
            (project,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id,session_id,project,type,front,back,source_excerpt,status,created_at "
            "FROM cards WHERE status='pending' ORDER BY created_at DESC"
        ).fetchall()
    conn.close()
    return [_row_to_card(r) for r in rows]


def confirm_card(card_id: str):
    """将 pending 卡片改为 active，触发 FSRS 初始化（由 review.py 处理）"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE cards SET status='active' WHERE id=? AND status='pending'", (card_id,))
    conn.commit()
    conn.close()


def update_card(card_id: str, front: str, back: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE cards SET front=?,back=? WHERE id=?", (front, back, card_id))
    conn.commit()
    conn.close()


def delete_card(card_id: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM reviews WHERE card_id=?", (card_id,))
    conn.execute("DELETE FROM cards WHERE id=?", (card_id,))
    conn.commit()
    conn.close()


def get_card(card_id: str) -> Optional[Dict]:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT id,session_id,project,type,front,back,source_excerpt,status,created_at "
        "FROM cards WHERE id=?", (card_id,)
    ).fetchone()
    conn.close()
    return _row_to_card(row) if row else None
