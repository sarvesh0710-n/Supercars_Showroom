import sqlite3, csv, os, random
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

DB_PATH = "instance/showroom.db"
CSV_PATH = "data/supercars.csv"

BUYERS = ["Oliver Stone","Natasha Ivanova","Ahmed Al-Farsi","Yuki Tanaka","Elena Marchetti",
          "Robert King","Priya Sharma","Felix Wagner","Isabella Cruz","Liam O'Brien",
          "Sofia Reyes","Mohammed Al-Rashid","Charlotte Dubois","Arjun Patel","Mei Lin"]

SALES_REPS = ["Marco Rossi","Sophia Chen","James Blackwood","Aisha Patel","Carlos Reyes"]

CUSTOMER_NAMES = ["Lucas Bennett","Emma Clarke","Noah Williams","Olivia Johnson","Liam Davis",
                  "Ava Martinez","Ethan Wilson","Isabella Anderson","Mason Thomas","Sophia Jackson"]

def init_db():
    os.makedirs("instance", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # ── TABLES ────────────────────────────────────────────────────
    c.executescript("""
    DROP TABLE IF EXISTS users;
    DROP TABLE IF EXISTS cars;
    DROP TABLE IF EXISTS sales;
    DROP TABLE IF EXISTS bookings;
    DROP TABLE IF EXISTS alerts;

    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin','manager','employee','customer')),
        created_at TEXT DEFAULT (datetime('now'))
    );

    CREATE TABLE cars (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        make TEXT NOT NULL,
        model TEXT NOT NULL,
        year INTEGER,
        engine_size TEXT,
        horsepower INTEGER,
        torque INTEGER,
        acceleration REAL,
        top_speed INTEGER,
        price REAL,
        category TEXT,
        origin TEXT,
        color TEXT,
        mileage INTEGER DEFAULT 0,
        status TEXT DEFAULT 'Available',
        added_date TEXT
    );

    CREATE TABLE sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        car_id INTEGER,
        buyer_name TEXT,
        buyer_email TEXT,
        sale_price REAL,
        sale_date TEXT,
        sales_rep TEXT,
        invoice_no TEXT,
        notes TEXT,
        FOREIGN KEY(car_id) REFERENCES cars(id)
    );

    CREATE TABLE bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_name TEXT NOT NULL,
        customer_email TEXT NOT NULL,
        customer_phone TEXT,
        car_id INTEGER,
        message TEXT,
        booking_date TEXT DEFAULT (datetime('now')),
        status TEXT DEFAULT 'Pending',
        FOREIGN KEY(car_id) REFERENCES cars(id)
    );

    CREATE TABLE alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT,
        message TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now'))
    );
    """)

    # ── USERS ─────────────────────────────────────────────────────
    users = [
        ("Admin User",    "admin@apex.com",    generate_password_hash("admin123"),    "admin"),
        ("Sarah Manager", "manager@apex.com",  generate_password_hash("manager123"),  "manager"),
        ("Tom Employee",  "employee@apex.com", generate_password_hash("employee123"), "employee"),
        ("Guest Customer","customer@apex.com", generate_password_hash("customer123"), "customer"),
    ]
    c.executemany("INSERT INTO users (name,email,password,role) VALUES (?,?,?,?)", users)

    # ── CARS FROM CSV ─────────────────────────────────────────────
    base = datetime(2022, 1, 1)
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            added = (base + timedelta(days=random.randint(0,730))).strftime("%Y-%m-%d")
            c.execute("""INSERT INTO cars
                (make,model,year,engine_size,horsepower,torque,acceleration,top_speed,
                 price,category,origin,color,mileage,status,added_date)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                row["make"], row["model"], int(row["year"]),
                row["engine_size"], int(row["horsepower"]) if row["horsepower"].isdigit() else 0,
                int(row["torque"]) if row["torque"].isdigit() else 0,
                float(row["acceleration"]), int(row["top_speed"]),
                float(row["price"]), row["category"], row["origin"],
                row["color"], int(row["mileage"]), row["status"], added
            ))

    # ── SALES RECORDS ─────────────────────────────────────────────
    c.execute("SELECT id, price FROM cars WHERE status='Sold'")
    sold = c.fetchall()
    for i, (car_id, price) in enumerate(sold):
        sale_price = price * random.uniform(0.96, 1.03)
        sale_date  = (base + timedelta(days=random.randint(200,800))).strftime("%Y-%m-%d")
        inv = f"INV-{2022 + i % 2}-{1000 + i:04d}"
        c.execute("""INSERT INTO sales (car_id,buyer_name,buyer_email,sale_price,sale_date,sales_rep,invoice_no)
                     VALUES (?,?,?,?,?,?,?)""", (
            car_id, random.choice(BUYERS),
            f"buyer{i}@email.com", round(sale_price,2),
            sale_date, random.choice(SALES_REPS), inv
        ))

    # ── BOOKINGS ──────────────────────────────────────────────────
    c.execute("SELECT id FROM cars WHERE status='Available' LIMIT 10")
    avail = [r[0] for r in c.fetchall()]
    statuses = ["Pending","Confirmed","Pending","Cancelled","Confirmed"]
    for i in range(8):
        c.execute("""INSERT INTO bookings (customer_name,customer_email,customer_phone,car_id,message,status)
                     VALUES (?,?,?,?,?,?)""", (
            random.choice(CUSTOMER_NAMES),
            f"client{i}@email.com",
            f"+1-555-{random.randint(1000,9999)}",
            random.choice(avail),
            "Interested in a test drive and full specifications.",
            random.choice(statuses)
        ))

    # ── ALERTS ────────────────────────────────────────────────────
    alerts = [
        ("warning",  "5 vehicles have been listed for over 12 months without sale"),
        ("info",     "New booking request received from Lucas Bennett"),
        ("success",  "Invoice INV-2022-1003 has been marked as paid"),
        ("warning",  "Bugatti Chiron Super Sport — price not updated in 6 months"),
        ("info",     "Monthly inventory report is ready for download"),
    ]
    c.executemany("INSERT INTO alerts (type,message) VALUES (?,?)", alerts)

    conn.commit()
    conn.close()
    print("✅ APEX database initialized successfully!")
    print(f"   • Users:    4 (admin/manager/employee/customer)")
    c2 = sqlite3.connect(DB_PATH).cursor()
    print(f"   • Cars:     {c2.execute('SELECT COUNT(*) FROM cars').fetchone()[0]}")
    print(f"   • Sales:    {c2.execute('SELECT COUNT(*) FROM sales').fetchone()[0]}")
    print(f"   • Bookings: {c2.execute('SELECT COUNT(*) FROM bookings').fetchone()[0]}")

if __name__ == "__main__":
    init_db()
