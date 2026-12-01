import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
DB_PATH = DATA_DIR / "hostel_hub.db"


def get_connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS mess_menu (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day_of_week TEXT NOT NULL,
                meal_type TEXT NOT NULL,
                items TEXT NOT NULL,
                timing TEXT NOT NULL,
                calories_note TEXT DEFAULT '',
                is_special INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS mess_votes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                menu_id INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                voter_name TEXT DEFAULT 'Anonymous',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (menu_id) REFERENCES mess_menu(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS mess_complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                topic TEXT NOT NULL,
                meal_type TEXT NOT NULL,
                description TEXT NOT NULL,
                reporter TEXT DEFAULT 'Student',
                status TEXT DEFAULT 'Open' CHECK(status IN ('Open', 'In Progress', 'Resolved')),
                upvotes INTEGER DEFAULT 1,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS roommates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                room_no TEXT DEFAULT 'B-204',
                color TEXT DEFAULT '#6366f1'
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                paid_by INTEGER NOT NULL,
                total_amount REAL NOT NULL CHECK(total_amount > 0),
                split_mode TEXT NOT NULL CHECK(split_mode IN ('even', 'itemized')),
                expense_date TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (paid_by) REFERENCES roommates(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS expense_shares (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                expense_id INTEGER NOT NULL,
                roommate_id INTEGER NOT NULL,
                item_label TEXT DEFAULT 'Even Split',
                share_amount REAL NOT NULL CHECK(share_amount >= 0),
                FOREIGN KEY (expense_id) REFERENCES expenses(id) ON DELETE CASCADE,
                FOREIGN KEY (roommate_id) REFERENCES roommates(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS settlements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                from_roommate INTEGER NOT NULL,
                to_roommate INTEGER NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                note TEXT DEFAULT 'Settled via Hostel Hub',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (from_roommate) REFERENCES roommates(id) ON DELETE CASCADE,
                FOREIGN KEY (to_roommate) REFERENCES roommates(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS lost_found_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_type TEXT NOT NULL CHECK(post_type IN ('Lost', 'Found')),
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                location TEXT NOT NULL,
                contact_info TEXT NOT NULL,
                poster_name TEXT NOT NULL,
                description TEXT DEFAULT '',
                photo_url TEXT DEFAULT '',
                is_claimed INTEGER DEFAULT 0,
                claimed_by TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            );
            """
        )

        # Seed only if empty
        menu_count = conn.execute("SELECT COUNT(*) FROM mess_menu").fetchone()[0]
        if menu_count == 0:
            _seed_data(conn)
        conn.commit()
    finally:
        conn.close()


def _seed_data(conn: sqlite3.Connection) -> None:
    days_menus = [
        # Monday
        ("Monday", "Breakfast", "Aloo Paratha, Curd, Pickle, Sprouts, Masala Chai / Milk", "7:30 AM - 9:30 AM", "High-energy start", 0),
        ("Monday", "Lunch", "Rajma Masala, Jeera Rice, Tawa Roti, Boondi Raita, Salad", "12:30 PM - 2:30 PM", "Comfort classic", 0),
        ("Monday", "Snacks", "Samosa (2 pcs), Mint Chutney, Ginger Tea", "5:00 PM - 6:00 PM", "Canteen hot favorite", 0),
        ("Monday", "Dinner", "Paneer Butter Masala, Dal Tadka, Chapati, Rice, Gulab Jamun", "7:45 PM - 9:45 PM", "Hostel special", 1),
        # Tuesday
        ("Tuesday", "Breakfast", "Masala Dosa, Sambar, Coconut Chutney, Boiled Eggs / Banana, Coffee", "7:30 AM - 9:30 AM", "South Indian morning", 1),
        ("Tuesday", "Lunch", "Chole Bhature / Roti, Plain Rice, Onion Salad, Chaas", "12:30 PM - 2:30 PM", "Popular lunch", 0),
        ("Tuesday", "Snacks", "Bread Pakora, Tomato Ketchup, Coffee", "5:00 PM - 6:00 PM", "Evening snack", 0),
        ("Tuesday", "Dinner", "Mix Veg Curry, Yellow Dal, Chapati, Steamed Rice, Kheer", "7:45 PM - 9:45 PM", "Light dinner", 0),
        # Wednesday
        ("Wednesday", "Breakfast", "Poha with Sev & Peanuts, Jalebi, Omelette / Sprouts, Tea", "7:30 AM - 9:30 AM", "Midweek breakfast", 0),
        ("Wednesday", "Lunch", "Kadhi Pakora, Aloo Jeera, Steamed Rice, Roti, Papad", "12:30 PM - 2:30 PM", "Homestyle", 0),
        ("Wednesday", "Snacks", "Veg Maggi / Corn Chaat, Iced Lemon Tea", "5:00 PM - 6:00 PM", "Canteen counter", 1),
        ("Wednesday", "Dinner", "Chicken Curry / Kadai Paneer, Dal Makhani, Butter Naan, Rice", "7:45 PM - 9:45 PM", "Wednesday feast", 1),
        # Thursday
        ("Thursday", "Breakfast", "Idli, Medu Vada, Sambar, Chutney, Milk / Coffee", "7:30 AM - 9:30 AM", "Steamed & light", 0),
        ("Thursday", "Lunch", "Aloo Gobhi, Dal Fry, Chapati, Pulao, Cucumber Raita", "12:30 PM - 2:30 PM", "Balanced meal", 0),
        ("Thursday", "Snacks", "Puff Patty, Banana Shake / Chai", "5:00 PM - 6:00 PM", "Evening fuel", 0),
        ("Thursday", "Dinner", "Palak Paneer, Masoor Dal, Chapati, Jeera Rice, Fruit Custard", "7:45 PM - 9:45 PM", "Iron-rich dinner", 0),
        # Friday
        ("Friday", "Breakfast", "Chole Kulche / Bread Butter Jam, Boiled Eggs, Tea", "7:30 AM - 9:30 AM", "Friday special", 0),
        ("Friday", "Lunch", "Veg Biryani, Mirchi Ka Salan, Onion Raita, Roasted Papad", "12:30 PM - 2:30 PM", "Aromatic lunch", 1),
        ("Friday", "Snacks", "Aloo Tikki Chaat, Masala Chai", "5:00 PM - 6:00 PM", "Canteen stall", 0),
        ("Friday", "Dinner", "Egg Curry / Malai Kofta, Dal Tadka, Chapati, Rice, Ice Cream", "7:45 PM - 9:45 PM", "Weekend kickoff", 1),
        # Saturday
        ("Saturday", "Breakfast", "Pav Bhaji, Chopped Onions, Lemon, Coffee / Milk", "8:00 AM - 10:00 AM", "Weekend brunch", 1),
        ("Saturday", "Lunch", "Khichdi / Dal Fry, Aloo Chokha, Curd, Papad, Pickle", "12:30 PM - 2:30 PM", "Saturday classic", 0),
        ("Saturday", "Snacks", "Cheese Sandwich, Cold Coffee", "5:00 PM - 6:00 PM", "Canteen favorite", 0),
        ("Saturday", "Dinner", "Matar Paneer, Chana Dal, Chapati, Pulao, Rasgulla", "7:45 PM - 9:45 PM", "Dinner special", 0),
        # Sunday
        ("Sunday", "Breakfast", "Chole Puri, Suji Halwa, Masala Chai", "8:30 AM - 10:30 AM", "Sunday special", 1),
        ("Sunday", "Lunch", "Hyderabadi Veg/Chicken Dum Biryani, Raita, Boiled Egg, Pepsi", "1:00 PM - 3:00 PM", "Sunday Feast", 1),
        ("Sunday", "Snacks", "Bhel Puri, Nimbu Pani", "5:00 PM - 6:00 PM", "Light evening", 0),
        ("Sunday", "Dinner", "Tomato Soup, Dal Tadka, Bhindi Fry, Chapati, Rice", "7:45 PM - 9:45 PM", "Light Sunday night", 0),
    ]
    conn.executemany(
        "INSERT INTO mess_menu (day_of_week, meal_type, items, timing, calories_note, is_special) VALUES (?, ?, ?, ?, ?, ?)",
        days_menus,
    )

    sample_votes = [
        (1, 4, "Aarav"), (1, 5, "Diya"), (2, 4, "Kabir"), (2, 3, "Meera"),
        (3, 5, "Aarav"), (4, 5, "Diya"), (4, 4, "Rohan"), (5, 5, "Kabir"),
        (6, 4, "Meera"), (8, 3, "Aarav"), (11, 5, "Diya"), (12, 5, "Kabir"),
    ]
    conn.executemany(
        "INSERT INTO mess_votes (menu_id, rating, voter_name) VALUES (?, ?, ?)",
        sample_votes,
    )

    sample_complaints = [
        ("Taste/Quality", "Watery Sambar / Dal", "Lunch", "Dal in the second batch around 1:45 PM is consistently too watery.", "Aarav (B-204)", "Open", 14),
        ("Taste/Quality", "Watery Sambar / Dal", "Dinner", "Sambar lacked tempering and felt diluted today.", "Meera (G-112)", "Open", 9),
        ("Hygiene", "Plate Drying & Trays", "Breakfast", "Steel plates near counter 2 still had water/soap residue.", "Diya (G-114)", "In Progress", 11),
        ("Timing/Service", "Chapati Counter Queue", "Dinner", "Only one person serving rotis during 8:15 PM rush, causing 15-min queue.", "Kabir (B-204)", "Open", 17),
        ("Quantity/Portions", "Late Evening Snacks Stock", "Snacks", "Samosas ran out by 5:30 PM even though timing is until 6:00 PM.", "Rohan (B-301)", "Resolved", 6),
        ("Hygiene", "Water Cooler Filter", "Lunch", "Drinking water cooler near mess exit needs filter servicing.", "Ananya (G-205)", "Open", 12),
    ]
    conn.executemany(
        "INSERT INTO mess_complaints (category, topic, meal_type, description, reporter, status, upvotes) VALUES (?, ?, ?, ?, ?, ?, ?)",
        sample_complaints,
    )

    roommates = [
        ("Aarav", "B-204", "#6366f1"),
        ("Kabir", "B-204", "#0ea5e9"),
        ("Rohan", "B-204", "#10b981"),
        ("Siddharth", "B-204", "#f59e0b"),
    ]
    conn.executemany(
        "INSERT INTO roommates (name, room_no, color) VALUES (?, ?, ?)",
        roommates,
    )

    # Seed expenses:
    # 1) Even split: Hostel Wi-Fi Recharge 1200 paid by Aarav (split among all 4 -> 300 each)
    cur = conn.execute(
        "INSERT INTO expenses (title, category, paid_by, total_amount, split_mode, expense_date, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("JioFiber Monthly Wi-Fi", "Wi-Fi & Bills", 1, 1200.0, "even", "2026-11-28", "November Room B-204 plan"),
    )
    exp1 = cur.lastrowid
    for rid in (1, 2, 3, 4):
        conn.execute(
            "INSERT INTO expense_shares (expense_id, roommate_id, item_label, share_amount) VALUES (?, ?, ?, ?)",
            (exp1, rid, "Monthly Wi-Fi", 300.0),
        )

    # 2) Itemized split: Late-Night Zomato Order 640 paid by Kabir
    cur = conn.execute(
        "INSERT INTO expenses (title, category, paid_by, total_amount, split_mode, expense_date, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("Late-Night Roll & Maggi Run", "Late-Night Food", 2, 640.0, "itemized", "2026-11-30", "1 AM study session order"),
    )
    exp2 = cur.lastrowid
    item_shares = [
        (exp2, 1, "Paneer Kathi Roll", 180.0),
        (exp2, 2, "Chicken Roll + Coke", 220.0),
        (exp2, 3, "Cheese Maggi + Cold Coffee", 160.0),
        (exp2, 4, "Shared Fries (1/2)", 40.0),
        (exp2, 1, "Shared Fries (1/2)", 40.0),
    ]
    conn.executemany(
        "INSERT INTO expense_shares (expense_id, roommate_id, item_label, share_amount) VALUES (?, ?, ?, ?)",
        item_shares,
    )

    # 3) Even split: Weekly Groceries & Milk 480 paid by Rohan (split among 1, 2, 3)
    cur = conn.execute(
        "INSERT INTO expenses (title, category, paid_by, total_amount, split_mode, expense_date, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("DMart Groceries (Milk, Oats, Coffee)", "Groceries", 3, 480.0, "even", "2026-12-01", "Siddharth was home on weekend"),
    )
    exp3 = cur.lastrowid
    for rid in (1, 2, 3):
        conn.execute(
            "INSERT INTO expense_shares (expense_id, roommate_id, item_label, share_amount) VALUES (?, ?, ?, ?)",
            (exp3, rid, "Groceries", 160.0),
        )

    # Lost & Found sample posts
    lost_found = [
        (
            "Lost",
            "University Student ID Card (CSE 3rd Yr)",
            "ID Card",
            "Main Library 2nd Floor / Reading Hall",
            "Aarav • +91 98765-43210 (Room B-204)",
            "Aarav Sharma",
            "Blue lanyard with silver clip. Dropped near printing desk around 4 PM.",
            "/static/sample_id.svg",
            0,
            "",
        ),
        (
            "Found",
            "MacBook 65W Type-C Charger + White Cable",
            "Charger / Electronics",
            "Lecture Hall Complex - Room LH-302",
            "Meera • meera.k@campus.edu (G-112)",
            "Meera Krishnan",
            "Found plugged into the back row socket after DBMS lecture. Describe sticker on brick to claim.",
            "/static/sample_charger.svg",
            0,
            "",
        ),
        (
            "Found",
            "Operating Systems (Silberschatz) Textbook",
            "Books & Notes",
            "Central Canteen Table #5",
            "Kabir • @kabir_b204 (Telegram)",
            "Kabir Verma",
            "Has yellow sticky notes on Chapters 4 and 5 and a pencil inside.",
            "/static/sample_book.svg",
            0,
            "",
        ),
        (
            "Lost",
            "Black Milton Thermosteel Bottle (1L)",
            "Bottle / Accessories",
            "Basketball Court Bench",
            "Rohan • +91 91234-56789",
            "Rohan Das",
            "Has a small dent near the base and a matte black cap.",
            "",
            1,
            "Returned by Sports Sec",
        ),
    ]
    conn.executemany(
        """
        INSERT INTO lost_found_items
        (post_type, title, category, location, contact_info, poster_name, description, photo_url, is_claimed, claimed_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        lost_found,
    )
