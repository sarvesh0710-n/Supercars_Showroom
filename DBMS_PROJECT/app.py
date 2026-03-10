from flask import Flask, render_template, request, jsonify, send_file, session, redirect, url_for
import sqlite3, io, os
from functools import wraps
from werkzeug.security import check_password_hash, generate_password_hash
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from init_db import init_db

app = Flask(__name__)
app.secret_key = "apex_showroom_secret_2024"
DB_PATH = "instance/showroom.db"

# ── DB HELPERS ────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def query(sql, args=(), one=False):
    conn = get_db()
    rv = conn.execute(sql, args).fetchall()
    conn.close()
    return (rv[0] if rv else None) if one else rv

def execute(sql, args=()):
    conn = get_db()
    cur = conn.execute(sql, args)
    conn.commit()
    lid = cur.lastrowid
    conn.close()
    return lid

# ── AUTH DECORATORS ───────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if session.get("role") not in roles:
                return jsonify({"error": "Unauthorized"}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

# ── AUTH ROUTES ───────────────────────────────────────────────────────────────
@app.route("/")
def root():
    if "user_id" in session:
        role = session.get("role")
        if role == "customer":
            return redirect(url_for("showroom"))
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        data  = request.json
        email = data.get("email","").strip().lower()
        pwd   = data.get("password","")
        user  = query("SELECT * FROM users WHERE email=?", (email,), one=True)
        if user and check_password_hash(user["password"], pwd):
            session["user_id"] = user["id"]
            session["name"]    = user["name"]
            session["role"]    = user["role"]
            session["email"]   = user["email"]
            redirect_map = {
                "admin":"dashboard","manager":"dashboard",
                "employee":"dashboard","customer":"showroom"
            }
            return jsonify({"ok": True, "redirect": url_for(redirect_map[user["role"]])})
        return jsonify({"ok": False, "error": "Invalid credentials"}), 401
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    role = session.get("role")
    if role == "customer":
        return redirect(url_for("showroom"))
    return render_template("dashboard.html", user=dict(session))

@app.route("/showroom")
def showroom():
    return render_template("showroom.html", user=dict(session) if "user_id" in session else None)

# ── API: STATS ────────────────────────────────────────────────────────────────
@app.route("/api/stats")
@login_required
def api_stats():
    total     = query("SELECT COUNT(*) as c FROM cars", one=True)["c"]
    available = query("SELECT COUNT(*) as c FROM cars WHERE status='Available'", one=True)["c"]
    sold      = query("SELECT COUNT(*) as c FROM cars WHERE status='Sold'", one=True)["c"]
    reserved  = query("SELECT COUNT(*) as c FROM cars WHERE status='Reserved'", one=True)["c"]
    avg_price = query("SELECT ROUND(AVG(price),0) as c FROM cars", one=True)["c"] or 0
    total_val = query("SELECT ROUND(SUM(price),0) as c FROM cars WHERE status='Available'", one=True)["c"] or 0
    revenue   = query("SELECT ROUND(SUM(sale_price),0) as c FROM sales", one=True)["c"] or 0
    bookings  = query("SELECT COUNT(*) as c FROM bookings WHERE status='Pending'", one=True)["c"]
    by_make   = [dict(r) for r in query("SELECT make, COUNT(*) as count FROM cars GROUP BY make ORDER BY count DESC")]
    by_status = [dict(r) for r in query("SELECT status, COUNT(*) as count FROM cars GROUP BY status")]
    by_cat    = [dict(r) for r in query("SELECT category, COUNT(*) as count FROM cars GROUP BY category ORDER BY count DESC")]
    top_hp    = [dict(r) for r in query("SELECT make||' '||model as name, horsepower FROM cars ORDER BY horsepower DESC LIMIT 6")]
    price_range = [dict(r) for r in query("""
        SELECT CASE
            WHEN price < 300000 THEN 'Under $300K'
            WHEN price < 600000 THEN '$300K–$600K'
            WHEN price < 1000000 THEN '$600K–$1M'
            WHEN price < 2000000 THEN '$1M–$2M'
            ELSE 'Over $2M'
        END as range, COUNT(*) as count FROM cars GROUP BY range ORDER BY MIN(price)
    """)]
    recent_sales = [dict(r) for r in query("""
        SELECT s.invoice_no, s.buyer_name, s.sale_price, s.sale_date, s.sales_rep,
               c.make||' '||c.model as car_name
        FROM sales s JOIN cars c ON s.car_id=c.id
        ORDER BY s.sale_date DESC LIMIT 5
    """)]
    return jsonify({
        "total":total,"available":available,"sold":sold,"reserved":reserved,
        "avg_price":avg_price,"total_value":total_val,"revenue":revenue,"pending_bookings":bookings,
        "by_make":by_make,"by_status":by_status,"by_cat":by_cat,
        "top_hp":top_hp,"price_range":price_range,"recent_sales":recent_sales
    })

# ── API: CARS ─────────────────────────────────────────────────────────────────
@app.route("/api/cars")
def api_cars():
    search = request.args.get("search","")
    make   = request.args.get("make","")
    status = request.args.get("status","")
    cat    = request.args.get("category","")
    sort   = request.args.get("sort","id")
    order  = request.args.get("order","asc")

    allowed = {"id","make","model","year","price","horsepower","top_speed","status","acceleration"}
    if sort not in allowed: sort = "id"
    if order not in ("asc","desc"): order = "asc"

    where, params = [], []
    if search:
        where.append("(make LIKE ? OR model LIKE ? OR color LIKE ? OR category LIKE ?)")
        params += [f"%{search}%"]*4
    if make:   where.append("make=?");     params.append(make)
    if status: where.append("status=?");   params.append(status)
    if cat:    where.append("category=?"); params.append(cat)

    clause = "WHERE "+" AND ".join(where) if where else ""
    rows = query(f"SELECT * FROM cars {clause} ORDER BY {sort} {order}", params)
    return jsonify([dict(r) for r in rows])

@app.route("/api/cars/<int:cid>", methods=["GET"])
def api_car(cid):
    r = query("SELECT * FROM cars WHERE id=?", (cid,), one=True)
    return jsonify(dict(r)) if r else ("Not found",404)

@app.route("/api/cars", methods=["POST"])
@login_required
@role_required("admin","manager")
def api_add_car():
    d = request.json
    lid = execute("""INSERT INTO cars (make,model,year,engine_size,horsepower,torque,
        acceleration,top_speed,price,category,origin,color,mileage,status,added_date)
        VALUES (:make,:model,:year,:engine_size,:horsepower,:torque,
        :acceleration,:top_speed,:price,:category,:origin,:color,:mileage,:status,:added_date)""", d)
    execute("INSERT INTO alerts (type,message) VALUES (?,?)",
            ("info", f"New vehicle added: {d['make']} {d['model']} ({d['year']})"))
    return jsonify({"id": lid}), 201

@app.route("/api/cars/<int:cid>", methods=["PUT"])
@login_required
@role_required("admin","manager","employee")
def api_update_car(cid):
    d = request.json; d["id"] = cid
    # Employees can only update status
    if session.get("role") == "employee":
        execute("UPDATE cars SET status=:status WHERE id=:id", {"status":d.get("status"), "id":cid})
    else:
        execute("""UPDATE cars SET make=:make,model=:model,year=:year,engine_size=:engine_size,
            horsepower=:horsepower,torque=:torque,acceleration=:acceleration,top_speed=:top_speed,
            price=:price,category=:category,origin=:origin,color=:color,
            mileage=:mileage,status=:status WHERE id=:id""", d)
    return jsonify({"ok":True})

@app.route("/api/cars/<int:cid>", methods=["DELETE"])
@login_required
@role_required("admin")
def api_delete_car(cid):
    execute("DELETE FROM cars WHERE id=?", (cid,))
    return jsonify({"ok":True})

# ── API: SALES ────────────────────────────────────────────────────────────────
@app.route("/api/sales")
@login_required
@role_required("admin","manager")
def api_sales():
    rows = query("""SELECT s.*, c.make||' '||c.model as car_name, c.year, c.category
                    FROM sales s JOIN cars c ON s.car_id=c.id ORDER BY s.sale_date DESC""")
    return jsonify([dict(r) for r in rows])

@app.route("/api/sales/<int:sid>/invoice")
@login_required
def api_invoice(sid):
    sale = query("""SELECT s.*, c.make, c.model, c.year, c.color, c.category, c.origin,
                    c.horsepower, c.top_speed, c.engine_size
                    FROM sales s JOIN cars c ON s.car_id=c.id WHERE s.id=?""", (sid,), one=True)
    if not sale: return "Not found", 404
    return jsonify(dict(sale))

# ── API: BOOKINGS ─────────────────────────────────────────────────────────────
@app.route("/api/bookings", methods=["GET"])
@login_required
@role_required("admin","manager")
def api_bookings():
    rows = query("""SELECT b.*, c.make||' '||c.model as car_name
                    FROM bookings b LEFT JOIN cars c ON b.car_id=c.id ORDER BY b.booking_date DESC""")
    return jsonify([dict(r) for r in rows])

@app.route("/api/bookings", methods=["POST"])
def api_add_booking():
    d = request.json
    lid = execute("""INSERT INTO bookings (customer_name,customer_email,customer_phone,car_id,message)
                     VALUES (:name,:email,:phone,:car_id,:message)""", d)
    execute("INSERT INTO alerts (type,message) VALUES (?,?)",
            ("info", f"New booking from {d['name']} for car #{d['car_id']}"))
    return jsonify({"id":lid}), 201

@app.route("/api/bookings/<int:bid>", methods=["PUT"])
@login_required
@role_required("admin","manager")
def api_update_booking(bid):
    d = request.json; d["id"] = bid
    execute("UPDATE bookings SET status=:status WHERE id=:id", d)
    return jsonify({"ok":True})

# ── API: ALERTS ───────────────────────────────────────────────────────────────
@app.route("/api/alerts")
@login_required
def api_alerts():
    rows = query("SELECT * FROM alerts ORDER BY created_at DESC LIMIT 20")
    return jsonify([dict(r) for r in rows])

@app.route("/api/alerts/<int:aid>/read", methods=["PUT"])
@login_required
def api_read_alert(aid):
    execute("UPDATE alerts SET is_read=1 WHERE id=?", (aid,))
    return jsonify({"ok":True})

# ── API: USERS (admin only) ───────────────────────────────────────────────────
@app.route("/api/users")
@login_required
@role_required("admin")
def api_users():
    rows = query("SELECT id,name,email,role,created_at FROM users ORDER BY id")
    return jsonify([dict(r) for r in rows])

# ── API: FILTERS ──────────────────────────────────────────────────────────────
@app.route("/api/makes")
def api_makes():
    return jsonify([r["make"] for r in query("SELECT DISTINCT make FROM cars ORDER BY make")])

@app.route("/api/categories")
def api_categories():
    return jsonify([r["category"] for r in query("SELECT DISTINCT category FROM cars ORDER BY category")])

# ── API: EXPORT ───────────────────────────────────────────────────────────────
@app.route("/api/export")
@login_required
def api_export():
    search = request.args.get("search","")
    make   = request.args.get("make","")
    status = request.args.get("status","")
    where, params = [], []
    if search:
        where.append("(make LIKE ? OR model LIKE ? OR color LIKE ?)")
        params += [f"%{search}%"]*3
    if make:   where.append("make=?");   params.append(make)
    if status: where.append("status=?"); params.append(status)
    clause = "WHERE "+" AND ".join(where) if where else ""
    rows = query(f"SELECT * FROM cars {clause} ORDER BY make,model", params)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "APEX Inventory"

    # Header styling
    hfill = PatternFill("solid", fgColor="0D0D1A")
    hfont = Font(color="FFD700", bold=True, size=11, name="Calibri")
    thin  = Side(style="thin", color="2A2A3A")
    brd   = Border(left=thin, right=thin, top=thin, bottom=thin)

    headers = ["ID","Make","Model","Year","Engine","HP","Torque","0-60s","Top Speed","Price (USD)","Category","Origin","Color","Mileage","Status","Added Date"]
    for ci, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=ci, value=h)
        cell.fill = hfill; cell.font = hfont
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = brd
    ws.row_dimensions[1].height = 22

    sc = {"Available":"C8F7C5","Sold":"F7C5C5","Reserved":"C5D9F7","On Display":"FFF3C5"}
    for ri, r in enumerate(rows, 2):
        vals = [r["id"],r["make"],r["model"],r["year"],r["engine_size"],r["horsepower"],
                r["torque"],r["acceleration"],r["top_speed"],r["price"],
                r["category"],r["origin"],r["color"],r["mileage"],r["status"],r["added_date"]]
        for ci, v in enumerate(vals, 1):
            cell = ws.cell(row=ri, column=ci, value=v)
            if r["status"] in sc:
                cell.fill = PatternFill("solid", fgColor=sc[r["status"]])
            cell.border = brd
            if ci in (10,): cell.number_format = '"$"#,##0.00'

    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = max(
            max(len(str(c.value or "")) for c in col) + 3, 12)

    # Add a summary sheet
    ws2 = wb.create_sheet("Summary")
    ws2.append(["APEX Supercar Showroom — Inventory Summary"])
    ws2.append([f"Exported: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}"])
    ws2.append([])
    ws2.append(["Status","Count"])
    for row in query("SELECT status, COUNT(*) as c FROM cars GROUP BY status"):
        ws2.append([row["status"], row["c"]])
    ws2["A1"].font = Font(bold=True, size=14, color="CC9900")

    buf = io.BytesIO()
    wb.save(buf); buf.seek(0)
    return send_file(buf, download_name="APEX_Inventory.xlsx",
                     as_attachment=True,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

if __name__ == "__main__":
    os.makedirs("instance", exist_ok=True)
    if not os.path.exists(DB_PATH):
        init_db()
    app.run(debug=True)
