import os
import sqlite3
from datetime import date, datetime
from calendar import monthrange
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-before-deploy")
DB_PATH = os.path.join(os.path.dirname(__file__), "budget.db")
CATEGORIES = ["Food", "Transport", "Shopping", "Bills", "Education", "Health", "Entertainment", "Other"]

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL CHECK(kind IN ('income','expense')),
                amount REAL NOT NULL CHECK(amount > 0),
                category TEXT NOT NULL,
                note TEXT,
                txn_date TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                month TEXT NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                UNIQUE(month, category)
            )
        """)

def month_bounds(month_str):
    year, month = map(int, month_str.split("-"))
    start = date(year, month, 1)
    end = date(year, month, monthrange(year, month)[1])
    return start.isoformat(), end.isoformat()

def money(value):
    return round(float(value or 0), 2)

def get_dashboard(month_str):
    start, end = month_bounds(month_str)
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM transactions WHERE txn_date BETWEEN ? AND ? ORDER BY txn_date DESC, id DESC",
            (start, end)
        ).fetchall()
        income = money(sum(r["amount"] for r in rows if r["kind"] == "income"))
        expenses = money(sum(r["amount"] for r in rows if r["kind"] == "expense"))
        budgets = conn.execute("SELECT * FROM budgets WHERE month = ? ORDER BY category", (month_str,)).fetchall()

        category_rows = conn.execute("""
            SELECT category, SUM(amount) AS total
            FROM transactions
            WHERE kind='expense' AND txn_date BETWEEN ? AND ?
            GROUP BY category ORDER BY total DESC
        """, (start, end)).fetchall()

        history = conn.execute("""
            SELECT substr(txn_date,1,7) AS month,
                   SUM(CASE WHEN kind='income' THEN amount ELSE 0 END) AS income,
                   SUM(CASE WHEN kind='expense' THEN amount ELSE 0 END) AS expenses
            FROM transactions
            WHERE txn_date >= date(?, '-5 months') AND txn_date <= ?
            GROUP BY substr(txn_date,1,7)
            ORDER BY month
        """, (start, end)).fetchall()

    spent_by_category = {r["category"]: money(r["total"]) for r in category_rows}
    budget_items = []
    total_budget = 0
    for b in budgets:
        spent = spent_by_category.get(b["category"], 0)
        amount = money(b["amount"])
        total_budget += amount
        budget_items.append({
            "category": b["category"], "budget": amount, "spent": spent,
            "remaining": money(amount - spent),
            "percent": min(100, round(spent / amount * 100)) if amount else 0,
            "over": spent > amount
        })

    # Simple forecast: average daily expense so far, projected to month end.
    today = date.today()
    selected_year, selected_month = map(int, month_str.split("-"))
    days_in_month = monthrange(selected_year, selected_month)[1]
    if (selected_year, selected_month) == (today.year, today.month):
        elapsed_days = max(1, today.day)
        forecast = money(expenses / elapsed_days * days_in_month)
        forecast_note = f"Based on {elapsed_days} elapsed day(s) this month."
    else:
        forecast = expenses
        forecast_note = "This is the recorded total; forecasting is most useful for the current month."
    forecast_status = "Within budget" if total_budget == 0 or forecast <= total_budget else "May exceed budget"

    # Previous-month comparison
    prev_month_date = date(selected_year, selected_month, 1)
    prev_month = (date(selected_year - 1, 12, 1) if selected_month == 1 else date(selected_year, selected_month - 1, 1)).strftime("%Y-%m")
    prev_start, prev_end = month_bounds(prev_month)
    with db() as conn:
        prev_expenses = money(conn.execute(
            "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE kind='expense' AND txn_date BETWEEN ? AND ?",
            (prev_start, prev_end)
        ).fetchone()[0])

    change = None if prev_expenses == 0 else round((expenses - prev_expenses) / prev_expenses * 100, 1)
    return {
        "month": month_str, "transactions": rows, "income": income, "expenses": expenses,
        "balance": money(income - expenses), "total_budget": money(total_budget),
        "budget_items": budget_items, "categories": [dict(r) for r in category_rows],
        "history": [dict(r) for r in history], "forecast": forecast,
        "forecast_note": forecast_note, "forecast_status": forecast_status,
        "prev_expenses": prev_expenses, "change": change
    }

@app.route("/")
def index():
    selected_month = request.args.get("month", date.today().strftime("%Y-%m"))
    try:
        month_bounds(selected_month)
    except Exception:
        selected_month = date.today().strftime("%Y-%m")
    data = get_dashboard(selected_month)
    return render_template("index.html", data=data, categories=CATEGORIES, today=date.today().isoformat())

@app.route("/transaction", methods=["POST"])
def add_transaction():
    kind = request.form.get("kind", "")
    amount_text = request.form.get("amount", "")
    category = request.form.get("category", "Other")
    note = request.form.get("note", "").strip()[:120]
    txn_date = request.form.get("txn_date", "")
    try:
        amount = float(amount_text)
        parsed_date = datetime.strptime(txn_date, "%Y-%m-%d").date()
        if amount <= 0 or kind not in ("income", "expense") or category not in CATEGORIES:
            raise ValueError()
    except (ValueError, TypeError):
        flash("Please enter a valid transaction, amount, category, and date.", "error")
        return redirect(url_for("index"))
    with db() as conn:
        conn.execute(
            "INSERT INTO transactions(kind, amount, category, note, txn_date) VALUES(?,?,?,?,?)",
            (kind, amount, category, note, parsed_date.isoformat())
        )
    flash("Transaction added successfully.", "success")
    return redirect(url_for("index", month=txn_date[:7]))

@app.route("/transaction/<int:transaction_id>/delete", methods=["POST"])
def delete_transaction(transaction_id):
    with db() as conn:
        conn.execute("DELETE FROM transactions WHERE id=?", (transaction_id,))
    flash("Transaction deleted.", "success")
    return redirect(request.referrer or url_for("index"))

@app.route("/budget", methods=["POST"])
def set_budget():
    month = request.form.get("month", date.today().strftime("%Y-%m"))
    category = request.form.get("category", "")
    try:
        month_bounds(month)
        amount = float(request.form.get("amount", ""))
        if amount <= 0 or category not in CATEGORIES:
            raise ValueError()
    except (ValueError, TypeError):
        flash("Enter a valid monthly budget.", "error")
        return redirect(url_for("index"))
    with db() as conn:
        conn.execute("""
            INSERT INTO budgets(month, category, amount) VALUES(?,?,?)
            ON CONFLICT(month, category) DO UPDATE SET amount=excluded.amount
        """, (month, category, amount))
    flash("Monthly budget saved.", "success")
    return redirect(url_for("index", month=month))

@app.route("/api/summary")
def api_summary():
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    try:
        data = get_dashboard(month)
    except Exception:
        return jsonify({"error": "Invalid month"}), 400
    return jsonify({
        "income": data["income"], "expenses": data["expenses"], "balance": data["balance"],
        "forecast": data["forecast"], "categories": data["categories"], "history": data["history"]
    })

init_db()

if __name__ == "__main__":
    app.run(debug=True)
