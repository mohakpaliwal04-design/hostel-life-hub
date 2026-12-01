import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from db import BASE_DIR, UPLOAD_DIR, get_connection, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Hostel & Daily Student Life Hub", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "null",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------


class VotePayload(BaseModel):
    menu_id: int
    rating: int = Field(..., ge=1, le=5)
    voter_name: str = "Anonymous"


class MenuUpdatePayload(BaseModel):
    items: str = Field(..., min_length=2)
    timing: str = Field(..., min_length=2)
    calories_note: str = ""
    is_special: bool = False


class ComplaintPayload(BaseModel):
    category: str = Field(..., min_length=2)
    topic: str = Field(..., min_length=2)
    meal_type: str = Field(..., min_length=2)
    description: str = Field(..., min_length=3)
    reporter: str = "Student"


class ComplaintStatusPayload(BaseModel):
    status: str = Field(..., pattern="^(Open|In Progress|Resolved)$")


class RoommatePayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=40)
    room_no: str = "B-204"
    color: str = "#6366f1"


class ItemShareInput(BaseModel):
    item_label: str = Field(..., min_length=1)
    amount: float = Field(..., gt=0)
    roommate_ids: List[int] = Field(..., min_length=1)


class ExpensePayload(BaseModel):
    title: str = Field(..., min_length=2)
    category: str = Field(..., min_length=2)
    paid_by: int
    split_mode: str = Field(..., pattern="^(even|itemized)$")
    expense_date: str = Field(..., min_length=4)
    notes: str = ""
    # For even split:
    total_amount: Optional[float] = None
    participant_ids: Optional[List[int]] = None
    # For itemized split:
    items: Optional[List[ItemShareInput]] = None


class SettlementPayload(BaseModel):
    from_roommate: int
    to_roommate: int
    amount: float = Field(..., gt=0)
    note: str = "Settled via Hostel Hub"


class ClaimTogglePayload(BaseModel):
    claimed_by: str = ""


# ---------------------------------------------------------------------------
# Root & Health
# ---------------------------------------------------------------------------


@app.get("/")
def serve_index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# 1. Hostel Mess & Canteen Feedback / Menu Board
# ---------------------------------------------------------------------------


@app.get("/api/mess/menu")
def get_mess_menu(day: Optional[str] = None):
    conn = get_connection()
    try:
        query = """
            SELECT
                m.*,
                COALESCE(ROUND(AVG(v.rating), 2), 0) AS avg_rating,
                COUNT(v.id) AS vote_count
            FROM mess_menu m
            LEFT JOIN mess_votes v ON v.menu_id = m.id
        """
        params: list = []
        if day and day != "All":
            query += " WHERE m.day_of_week = ?"
            params.append(day)

        query += """
            GROUP BY m.id
            ORDER BY
                CASE m.day_of_week
                    WHEN 'Monday' THEN 1
                    WHEN 'Tuesday' THEN 2
                    WHEN 'Wednesday' THEN 3
                    WHEN 'Thursday' THEN 4
                    WHEN 'Friday' THEN 5
                    WHEN 'Saturday' THEN 6
                    WHEN 'Sunday' THEN 7
                END,
                CASE m.meal_type
                    WHEN 'Breakfast' THEN 1
                    WHEN 'Lunch' THEN 2
                    WHEN 'Snacks' THEN 3
                    WHEN 'Dinner' THEN 4
                END
        """
        rows = [dict(r) for r in conn.execute(query, params).fetchall()]
        return {"menu": rows}
    finally:
        conn.close()


@app.post("/api/mess/vote")
def vote_mess_meal(payload: VotePayload):
    conn = get_connection()
    try:
        exists = conn.execute(
            "SELECT id FROM mess_menu WHERE id = ?", (payload.menu_id,)
        ).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Menu item not found")

        conn.execute(
            "INSERT INTO mess_votes (menu_id, rating, voter_name) VALUES (?, ?, ?)",
            (payload.menu_id, payload.rating, payload.voter_name.strip() or "Anonymous"),
        )
        conn.commit()
        stats = conn.execute(
            "SELECT COALESCE(ROUND(AVG(rating), 2), 0) AS avg_rating, COUNT(*) AS vote_count FROM mess_votes WHERE menu_id = ?",
            (payload.menu_id,),
        ).fetchone()
        return {
            "menu_id": payload.menu_id,
            "avg_rating": stats["avg_rating"],
            "vote_count": stats["vote_count"],
        }
    finally:
        conn.close()


@app.put("/api/mess/menu/{menu_id}")
def update_mess_menu(menu_id: int, payload: MenuUpdatePayload):
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            UPDATE mess_menu
            SET items = ?, timing = ?, calories_note = ?, is_special = ?
            WHERE id = ?
            """,
            (
                payload.items.strip(),
                payload.timing.strip(),
                payload.calories_note.strip(),
                1 if payload.is_special else 0,
                menu_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Menu item not found")
        conn.commit()
        row = conn.execute("SELECT * FROM mess_menu WHERE id = ?", (menu_id,)).fetchone()
        return {"item": dict(row)}
    finally:
        conn.close()


@app.get("/api/mess/complaints")
def get_mess_complaints(status: Optional[str] = None):
    conn = get_connection()
    try:
        query = "SELECT * FROM mess_complaints"
        params: list = []
        if status and status != "All":
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY upvotes DESC, id DESC"
        complaints = [dict(r) for r in conn.execute(query, params).fetchall()]

        recurring = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    topic,
                    category,
                    COUNT(*) AS report_count,
                    SUM(upvotes) AS total_impact,
                    SUM(CASE WHEN status != 'Resolved' THEN 1 ELSE 0 END) AS active_count
                FROM mess_complaints
                GROUP BY topic, category
                ORDER BY total_impact DESC, report_count DESC
                """
            ).fetchall()
        ]
        category_stats = [
            dict(r)
            for r in conn.execute(
                """
                SELECT category, COUNT(*) AS count, SUM(upvotes) AS impact
                FROM mess_complaints
                GROUP BY category
                ORDER BY impact DESC
                """
            ).fetchall()
        ]
        return {
            "complaints": complaints,
            "recurring": recurring,
            "category_stats": category_stats,
        }
    finally:
        conn.close()


@app.post("/api/mess/complaints")
def create_complaint(payload: ComplaintPayload):
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO mess_complaints (category, topic, meal_type, description, reporter)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.category.strip(),
                payload.topic.strip(),
                payload.meal_type.strip(),
                payload.description.strip(),
                payload.reporter.strip() or "Student",
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM mess_complaints WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return {"complaint": dict(row)}
    finally:
        conn.close()


@app.post("/api/mess/complaints/{complaint_id}/upvote")
def upvote_complaint(complaint_id: int):
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE mess_complaints SET upvotes = upvotes + 1 WHERE id = ?",
            (complaint_id,),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Complaint not found")
        conn.commit()
        row = conn.execute(
            "SELECT * FROM mess_complaints WHERE id = ?", (complaint_id,)
        ).fetchone()
        return {"complaint": dict(row)}
    finally:
        conn.close()


@app.patch("/api/mess/complaints/{complaint_id}")
def update_complaint_status(complaint_id: int, payload: ComplaintStatusPayload):
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE mess_complaints SET status = ? WHERE id = ?",
            (payload.status, complaint_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Complaint not found")
        conn.commit()
        row = conn.execute(
            "SELECT * FROM mess_complaints WHERE id = ?", (complaint_id,)
        ).fetchone()
        return {"complaint": dict(row)}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 2. Roommate / Flat Expense Splitter
# ---------------------------------------------------------------------------


def _simplify_debts(balances: dict[int, float], names: dict[int, str], colors: dict[int, str]) -> list[dict]:
    """Minimize the number of transfers to settle all roommate balances."""
    debtors = []
    creditors = []
    for rid, net in balances.items():
        rounded = round(net, 2)
        if rounded < -0.01:
            debtors.append([rid, -rounded])
        elif rounded > 0.01:
            creditors.append([rid, rounded])

    debtors.sort(key=lambda x: x[1], reverse=True)
    creditors.sort(key=lambda x: x[1], reverse=True)

    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        d_id, d_amt = debtors[i]
        c_id, c_amt = creditors[j]
        pay = round(min(d_amt, c_amt), 2)
        if pay > 0.01:
            transfers.append(
                {
                    "from_id": d_id,
                    "from_name": names[d_id],
                    "from_color": colors[d_id],
                    "to_id": c_id,
                    "to_name": names[c_id],
                    "to_color": colors[c_id],
                    "amount": pay,
                }
            )
        debtors[i][1] = round(d_amt - pay, 2)
        creditors[j][1] = round(c_amt - pay, 2)
        if debtors[i][1] <= 0.01:
            i += 1
        if creditors[j][1] <= 0.01:
            j += 1
    return transfers


@app.get("/api/expenses/summary")
def get_expense_summary():
    conn = get_connection()
    try:
        roommates = [
            dict(r)
            for r in conn.execute("SELECT * FROM roommates ORDER BY id ASC").fetchall()
        ]
        names = {r["id"]: r["name"] for r in roommates}
        colors = {r["id"]: r["color"] for r in roommates}
        paid_totals = {r["id"]: 0.0 for r in roommates}
        share_totals = {r["id"]: 0.0 for r in roommates}
        net_balances = {r["id"]: 0.0 for r in roommates}

        expenses_raw = [
            dict(r)
            for r in conn.execute(
                """
                SELECT e.*, rm.name AS paid_by_name, rm.color AS paid_by_color
                FROM expenses e
                JOIN roommates rm ON rm.id = e.paid_by
                ORDER BY e.expense_date DESC, e.id DESC
                """
            ).fetchall()
        ]

        shares_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT es.*, rm.name AS roommate_name, rm.color AS roommate_color
                FROM expense_shares es
                JOIN roommates rm ON rm.id = es.roommate_id
                ORDER BY es.id ASC
                """
            ).fetchall()
        ]
        shares_by_expense: dict[int, list[dict]] = {}
        for s in shares_rows:
            shares_by_expense.setdefault(s["expense_id"], []).append(s)
            if s["roommate_id"] in share_totals:
                share_totals[s["roommate_id"]] += float(s["share_amount"])
                net_balances[s["roommate_id"]] -= float(s["share_amount"])

        for exp in expenses_raw:
            exp["shares"] = shares_by_expense.get(exp["id"], [])
            if exp["paid_by"] in paid_totals:
                paid_totals[exp["paid_by"]] += float(exp["total_amount"])
                net_balances[exp["paid_by"]] += float(exp["total_amount"])

        settlements = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.*, r1.name AS from_name, r2.name AS to_name
                FROM settlements s
                JOIN roommates r1 ON r1.id = s.from_roommate
                JOIN roommates r2 ON r2.id = s.to_roommate
                ORDER BY s.id DESC
                """
            ).fetchall()
        ]
        for st in settlements:
            if st["from_roommate"] in net_balances:
                net_balances[st["from_roommate"]] += float(st["amount"])
            if st["to_roommate"] in net_balances:
                net_balances[st["to_roommate"]] -= float(st["amount"])

        member_summary = []
        for rm in roommates:
            rid = rm["id"]
            member_summary.append(
                {
                    **rm,
                    "total_paid": round(paid_totals[rid], 2),
                    "total_share": round(share_totals[rid], 2),
                    "net_balance": round(net_balances[rid], 2),
                }
            )

        transfers = _simplify_debts(net_balances, names, colors)
        total_spend = round(sum(float(e["total_amount"]) for e in expenses_raw), 2)

        return {
            "roommates": member_summary,
            "expenses": expenses_raw,
            "settlements": settlements,
            "transfers": transfers,
            "total_spend": total_spend,
        }
    finally:
        conn.close()


@app.post("/api/roommates")
def add_roommate(payload: RoommatePayload):
    conn = get_connection()
    try:
        clean_name = payload.name.strip()
        existing = conn.execute(
            "SELECT id FROM roommates WHERE LOWER(name) = LOWER(?)", (clean_name,)
        ).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="Roommate already exists")
        cur = conn.execute(
            "INSERT INTO roommates (name, room_no, color) VALUES (?, ?, ?)",
            (clean_name, payload.room_no.strip() or "B-204", payload.color),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM roommates WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return {"roommate": dict(row)}
    finally:
        conn.close()


@app.post("/api/expenses")
def add_expense(payload: ExpensePayload):
    conn = get_connection()
    try:
        payer = conn.execute(
            "SELECT id FROM roommates WHERE id = ?", (payload.paid_by,)
        ).fetchone()
        if not payer:
            raise HTTPException(status_code=404, detail="Payer roommate not found")

        share_entries: list[tuple[int, str, float]] = []
        if payload.split_mode == "even":
            if not payload.total_amount or payload.total_amount <= 0:
                raise HTTPException(status_code=400, detail="Total amount must be > 0")
            participants = list(dict.fromkeys(payload.participant_ids or []))
            if not participants:
                raise HTTPException(status_code=400, detail="Select at least one roommate")

            total = round(payload.total_amount, 2)
            base_share = round(total / len(participants), 2)
            remainder = round(total - base_share * len(participants), 2)
            for idx, rid in enumerate(participants):
                amt = round(base_share + (remainder if idx == 0 else 0.0), 2)
                share_entries.append((rid, "Even Split", amt))
        else:
            if not payload.items:
                raise HTTPException(status_code=400, detail="Add at least one item for itemized split")
            total = 0.0
            for item in payload.items:
                rids = list(dict.fromkeys(item.roommate_ids))
                item_total = round(item.amount, 2)
                total = round(total + item_total, 2)
                base_share = round(item_total / len(rids), 2)
                remainder = round(item_total - base_share * len(rids), 2)
                for idx, rid in enumerate(rids):
                    amt = round(base_share + (remainder if idx == 0 else 0.0), 2)
                    share_entries.append((rid, item.item_label.strip(), amt))

        cur = conn.execute(
            """
            INSERT INTO expenses (title, category, paid_by, total_amount, split_mode, expense_date, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.title.strip(),
                payload.category.strip(),
                payload.paid_by,
                total,
                payload.split_mode,
                payload.expense_date,
                payload.notes.strip(),
            ),
        )
        expense_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO expense_shares (expense_id, roommate_id, item_label, share_amount) VALUES (?, ?, ?, ?)",
            [(expense_id, rid, lbl, amt) for rid, lbl, amt in share_entries],
        )
        conn.commit()
        return {"expense_id": expense_id, "total_amount": total}
    finally:
        conn.close()


@app.delete("/api/expenses/{expense_id}")
def delete_expense(expense_id: int):
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Expense not found")
        conn.commit()
        return {"deleted": expense_id}
    finally:
        conn.close()


@app.post("/api/settlements")
def record_settlement(payload: SettlementPayload):
    if payload.from_roommate == payload.to_roommate:
        raise HTTPException(status_code=400, detail="Cannot settle with self")
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO settlements (from_roommate, to_roommate, amount, note) VALUES (?, ?, ?, ?)",
            (
                payload.from_roommate,
                payload.to_roommate,
                round(payload.amount, 2),
                payload.note.strip() or "Settled via Hostel Hub",
            ),
        )
        conn.commit()
        return {"status": "settled"}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 3. Campus Lost & Found Board
# ---------------------------------------------------------------------------


@app.get("/api/lost-found")
def get_lost_found(
    post_type: Optional[str] = None,
    status: Optional[str] = None,
    category: Optional[str] = None,
    q: Optional[str] = None,
):
    conn = get_connection()
    try:
        query = "SELECT * FROM lost_found_items WHERE 1=1"
        params: list = []
        if post_type and post_type != "All":
            query += " AND post_type = ?"
            params.append(post_type)
        if status == "Active":
            query += " AND is_claimed = 0"
        elif status == "Claimed":
            query += " AND is_claimed = 1"
        if category and category != "All":
            query += " AND category = ?"
            params.append(category)
        if q and q.strip():
            like = f"%{q.strip()}%"
            query += " AND (title LIKE ? OR location LIKE ? OR description LIKE ? OR poster_name LIKE ?)"
            params.extend([like, like, like, like])
        query += " ORDER BY is_claimed ASC, id DESC"
        items = [dict(r) for r in conn.execute(query, params).fetchall()]
        return {"items": items}
    finally:
        conn.close()


@app.post("/api/lost-found")
async def create_lost_found(
    post_type: str = Form(...),
    title: str = Form(...),
    category: str = Form(...),
    location: str = Form(...),
    contact_info: str = Form(...),
    poster_name: str = Form(...),
    description: str = Form(""),
    photo: Optional[UploadFile] = File(None),
):
    if post_type not in ("Lost", "Found"):
        raise HTTPException(status_code=400, detail="post_type must be Lost or Found")

    photo_url = ""
    if photo and photo.filename:
        ext = Path(photo.filename).suffix.lower()
        if ext not in ALLOWED_IMAGE_EXTS:
            raise HTTPException(
                status_code=400,
                detail="Unsupported image format. Use PNG, JPG, WEBP, or GIF.",
            )
        filename = f"{uuid.uuid4().hex}{ext}"
        dest = UPLOAD_DIR / filename
        content = await photo.read()
        if len(content) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Image must be under 5 MB")
        dest.write_bytes(content)
        photo_url = f"/static/uploads/{filename}"

    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO lost_found_items
            (post_type, title, category, location, contact_info, poster_name, description, photo_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                post_type,
                title.strip(),
                category.strip(),
                location.strip(),
                contact_info.strip(),
                poster_name.strip(),
                description.strip(),
                photo_url,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM lost_found_items WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return {"item": dict(row)}
    finally:
        conn.close()


@app.patch("/api/lost-found/{item_id}/toggle-claim")
def toggle_claim(item_id: int, payload: ClaimTogglePayload):
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM lost_found_items WHERE id = ?", (item_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item not found")
        new_claimed = 0 if row["is_claimed"] else 1
        claimed_by = (payload.claimed_by.strip() or "Owner") if new_claimed else ""
        conn.execute(
            "UPDATE lost_found_items SET is_claimed = ?, claimed_by = ? WHERE id = ?",
            (new_claimed, claimed_by, item_id),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM lost_found_items WHERE id = ?", (item_id,)
        ).fetchone()
        return {"item": dict(updated)}
    finally:
        conn.close()


@app.delete("/api/lost-found/{item_id}")
def delete_lost_found(item_id: int):
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM lost_found_items WHERE id = ?", (item_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Item not found")
        conn.commit()
        return {"deleted": item_id}
    finally:
        conn.close()
