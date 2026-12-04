import sqlite3
from datetime import datetime, timedelta
from typing import List, Dict
from fsrs import Scheduler, Card as FSRSCard, Rating
from app.config import DB_PATH


def init_card_review(card_id: str):
    """为新确认的卡片初始化 FSRS 调度"""
    card = FSRSCard()
    
    # 初始调度：新卡片第一次复习设为明天
    now = datetime.utcnow()
    due = now + timedelta(days=1)
    
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO reviews(id, card_id, due, stability, difficulty, elapsed_days, "
        "scheduled_days, reps, lapses, state, last_review) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (card_id, card_id, due.isoformat(),
         card.stability, card.difficulty, card.elapsed_days, card.scheduled_days, 
         0, 0, card.state, None)
    )
    conn.commit()
    conn.close()


def get_due_cards() -> List[Dict]:
    """获取今日到期的卡片（status=active 且 due <= now）"""
    now = datetime.utcnow().isoformat()
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("""
        SELECT c.id, c.front, c.back, c.type, c.project,
               r.due, r.stability, r.difficulty, r.state
        FROM cards c
        JOIN reviews r ON c.id = r.card_id
        WHERE c.status='active' AND r.due <= ?
        ORDER BY r.due ASC
    """, (now,)).fetchall()
    conn.close()
    
    return [{
        "id": r[0], "front": r[1], "back": r[2], "type": r[3], "project": r[4],
        "due": r[5], "stability": r[6], "difficulty": r[7], "state": r[8]
    } for r in rows]


def review_card(card_id: str, rating: str) -> Dict:
    """用户完成复习后更新调度
    rating: 'again' | 'hard' | 'good' | 'easy'
    """
    rating_map = {
        "again": Rating.Again,
        "hard": Rating.Hard,
        "good": Rating.Good,
        "easy": Rating.Easy
    }
    
    if rating not in rating_map:
        return {"success": False, "error": f"Invalid rating: {rating}"}
    
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT stability, difficulty, elapsed_days, scheduled_days, state, last_review "
        "FROM reviews WHERE card_id=?", (card_id,)
    ).fetchone()
    
    if not row:
        conn.close()
        return {"success": False, "error": "Card review not found"}
    
    # 恢复 FSRS Card 状态
    fsrs_card = FSRSCard(
        stability=row[0],
        difficulty=row[1],
        elapsed_days=row[2],
        scheduled_days=row[3],
        state=row[4],
        last_review=datetime.fromisoformat(row[5]) if row[5] else None
    )
    
    # 调度
    scheduler = Scheduler()
    updated_card, review_log = scheduler.review_card(fsrs_card, rating_map[rating])
    
    # 更新数据库
    now = datetime.utcnow()
    conn.execute("""
        UPDATE reviews SET
            due=?, stability=?, difficulty=?, elapsed_days=?,
            scheduled_days=?, state=?, last_review=?
        WHERE card_id=?
    """, (
        updated_card.due.isoformat(),
        updated_card.stability,
        updated_card.difficulty,
        updated_card.elapsed_days,
        updated_card.scheduled_days,
        updated_card.state,
        now.isoformat(),
        card_id
    ))
    conn.commit()
    conn.close()
    
    return {
        "success": True,
        "next_due": updated_card.due.isoformat(),
        "interval_days": updated_card.scheduled_days
    }


def get_review_stats() -> Dict:
    """统计：总卡片数、今日到期、待确认"""
    conn = sqlite3.connect(DB_PATH)
    total = conn.execute("SELECT COUNT(*) FROM cards WHERE status='active'").fetchone()[0]
    pending = conn.execute("SELECT COUNT(*) FROM cards WHERE status='pending'").fetchone()[0]
    
    now = datetime.utcnow().isoformat()
    due_today = conn.execute(
        "SELECT COUNT(*) FROM reviews r JOIN cards c ON r.card_id=c.id "
        "WHERE c.status='active' AND r.due <= ?", (now,)
    ).fetchone()[0]
    
    conn.close()
    return {
        "total_cards": total,
        "pending_cards": pending,
        "due_today": due_today
    }
