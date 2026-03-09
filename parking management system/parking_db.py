import sqlite3
from contextlib import contextmanager
from datetime import datetime, date
from typing import List, Dict, Any, Optional, Tuple


DB_PATH = "parking.db"


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS parking_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate TEXT NOT NULL,
                vehicle_type TEXT NOT NULL,
                slot_number TEXT,
                driver_name TEXT,
                check_in TIMESTAMP NOT NULL,
                check_out TIMESTAMP,
                fee REAL,
                status TEXT NOT NULL CHECK (status IN ('IN', 'OUT')),
                notes TEXT
            );
            """
        )
        # Ensure older databases also have the driver_name column
        cur.execute("PRAGMA table_info(parking_records);")
        columns = [row["name"] for row in cur.fetchall()]
        if "driver_name" not in columns:
            cur.execute("ALTER TABLE parking_records ADD COLUMN driver_name TEXT;")

        # Parking slots table
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS parking_slots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK (status IN ('AVAILABLE', 'OCCUPIED', 'INACTIVE')) DEFAULT 'AVAILABLE',
                description TEXT
            );
            """
        )

        # Optionally seed a few default slots if table is empty
        cur.execute("SELECT COUNT(*) AS c FROM parking_slots;")
        row = cur.fetchone()
        if row and int(row["c"]) == 0:
            default_codes = [f"A{i}" for i in range(1, 21)]
            cur.executemany(
                "INSERT INTO parking_slots (code, status) VALUES (?, 'AVAILABLE');",
                [(code,) for code in default_codes],
            )

        conn.commit()


def create_parking_record(
    plate: str,
    vehicle_type: str,
    slot_number: Optional[str],
    driver_name: Optional[str] = None,
    notes: Optional[str] = None,
) -> None:
    now = datetime.now()
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO parking_records (plate, vehicle_type, slot_number, driver_name, check_in, status, notes)
            VALUES (?, ?, ?, ?, ?, 'IN', ?);
            """,
            (plate.upper().strip(), vehicle_type, slot_number, driver_name, now, notes),
        )
        if slot_number:
            cur.execute(
                """
                UPDATE parking_slots
                SET status = 'OCCUPIED'
                WHERE code = ? AND status != 'INACTIVE';
                """,
                (slot_number,),
            )
        conn.commit()


def get_active_records() -> List[sqlite3.Row]:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM parking_records
            WHERE status = 'IN'
            ORDER BY check_in DESC;
            """
        )
        return cur.fetchall()


def get_active_record_by_plate(plate: str) -> Optional[sqlite3.Row]:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT * FROM parking_records
            WHERE status = 'IN' AND plate = ?
            ORDER BY check_in DESC
            LIMIT 1;
            """,
            (plate.upper().strip(),),
        )
        return cur.fetchone()


def close_parking_record(record_id: int, fee: float) -> None:
    now = datetime.now()
    with get_connection() as conn:
        cur = conn.cursor()
        # Read slot before closing
        cur.execute(
            """
            SELECT slot_number
            FROM parking_records
            WHERE id = ?;
            """,
            (record_id,),
        )
        row = cur.fetchone()
        slot_number = row["slot_number"] if row else None

        cur.execute(
            """
            UPDATE parking_records
            SET status = 'OUT', check_out = ?, fee = ?
            WHERE id = ?;
            """,
            (now, fee, record_id),
        )

        if slot_number:
            cur.execute(
                """
                UPDATE parking_slots
                SET status = 'AVAILABLE'
                WHERE code = ? AND status != 'INACTIVE';
                """,
                (slot_number,),
            )

        conn.commit()


def get_all_slots() -> List[sqlite3.Row]:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT *
            FROM parking_slots
            ORDER BY code;
            """
        )
        return cur.fetchall()


def add_slot(code: str, description: Optional[str] = None) -> bool:
    code_clean = code.upper().strip()
    if not code_clean:
        return False
    with get_connection() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO parking_slots (code, status, description)
                VALUES (?, 'AVAILABLE', ?);
                """,
                (code_clean, description),
            )
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            # Slot already exists
            return False


def update_slot_status(slot_id: int, status: str) -> None:
    if status not in ("AVAILABLE", "OCCUPIED", "INACTIVE"):
        return
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE parking_slots
            SET status = ?
            WHERE id = ?;
            """,
            (status, slot_id),
        )
        conn.commit()


def get_occupancy_summary(total_slots: int) -> Dict[str, Any]:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COUNT(*) AS active_count
            FROM parking_records
            WHERE status = 'IN';
            """
        )
        row = cur.fetchone()
        active = int(row["active_count"]) if row else 0
    available = max(total_slots - active, 0)
    return {
        "active": active,
        "available": available,
        "total": total_slots,
    }


def get_occupancy_by_type() -> List[Tuple[str, int]]:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT vehicle_type, COUNT(*) AS count
            FROM parking_records
            WHERE status = 'IN'
            GROUP BY vehicle_type
            ORDER BY count DESC;
            """
        )
        rows = cur.fetchall()
        return [(r["vehicle_type"], int(r["count"])) for r in rows]


def get_revenue_summary(for_day: Optional[date] = None) -> Dict[str, Any]:
    if for_day is None:
        for_day = date.today()
    start_dt = datetime.combine(for_day, datetime.min.time())
    end_dt = datetime.combine(for_day, datetime.max.time())
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                COALESCE(SUM(fee), 0) AS total_revenue,
                COUNT(*) AS completed_count
            FROM parking_records
            WHERE status = 'OUT'
              AND check_out BETWEEN ? AND ?;
            """,
            (start_dt, end_dt),
        )
        row = cur.fetchone()
        total_revenue = float(row["total_revenue"] or 0.0)
        completed = int(row["completed_count"] or 0)
    return {
        "total_revenue": total_revenue,
        "completed": completed,
    }


def get_records_between(
    start: Optional[date] = None,
    end: Optional[date] = None,
) -> List[sqlite3.Row]:
    query = "SELECT * FROM parking_records WHERE 1=1"
    params: Tuple[Any, ...] = ()

    if start is not None:
        start_dt = datetime.combine(start, datetime.min.time())
        query += " AND check_in >= ?"
        params += (start_dt,)

    if end is not None:
        end_dt = datetime.combine(end, datetime.max.time())
        query += " AND check_in <= ?"
        params += (end_dt,)

    query += " ORDER BY check_in DESC;"

    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(query, params)
        return cur.fetchall()


def search_records_by_plate(plate_query: str) -> List[sqlite3.Row]:
    pattern = f"%{plate_query.upper().strip()}%"
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT *
            FROM parking_records
            WHERE plate LIKE ?
            ORDER BY check_in DESC;
            """,
            (pattern,),
        )
        return cur.fetchall()

