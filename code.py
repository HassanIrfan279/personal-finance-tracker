"""
╔══════════════════════════════════════════════╗
║        PERSONAL FINANCE TRACKER              ║
║   Run: python finance_tracker.py             ║
║   Requires: pip install matplotlib           ║
╚══════════════════════════════════════════════╝
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import os
import csv
import json
from datetime import datetime, date, timedelta
from collections import defaultdict

try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    import matplotlib.patches as mpatches
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

# ─── Color Palette ─────────────────────────────────────────────────────────────
BG        = "#0F1117"
BG2       = "#1A1D27"
BG3       = "#22263A"
CARD      = "#1E2235"
ACCENT    = "#6C63FF"
ACCENT2   = "#FF6584"
GREEN     = "#2DD4BF"
RED       = "#F87171"
YELLOW    = "#FBBF24"
TEXT      = "#E8EAF6"
TEXT2     = "#8B92B3"
BORDER    = "#2E3350"
WHITE     = "#FFFFFF"

FONT_H1   = ("Segoe UI", 22, "bold")
FONT_H2   = ("Segoe UI", 16, "bold")
FONT_H3   = ("Segoe UI", 13, "bold")
FONT_BODY = ("Segoe UI", 11)
FONT_SM   = ("Segoe UI", 9)
FONT_MONO = ("Consolas", 11)

CATEGORIES_EXPENSE = [
    "🍔 Food & Dining", "🚗 Transport", "🏠 Housing", "💡 Utilities",
    "🛒 Shopping", "🎬 Entertainment", "💊 Healthcare", "📚 Education",
    "✈️ Travel", "💼 Business", "🎁 Gifts", "💰 Savings", "❓ Other"
]
CATEGORIES_INCOME = [
    "💼 Salary", "💻 Freelance", "📈 Investment", "🏦 Interest",
    "🎁 Gift Received", "🔄 Refund", "📦 Rental", "❓ Other Income"
]


# ─── Database ──────────────────────────────────────────────────────────────────
class Database:
    def __init__(self, path="finance.db"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()
        self._seed_budgets()

    def _create_tables(self):
        c = self.conn.cursor()
        c.executescript("""
        CREATE TABLE IF NOT EXISTS transactions (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            date      TEXT    NOT NULL,
            type      TEXT    NOT NULL,
            amount    REAL    NOT NULL,
            category  TEXT    NOT NULL,
            note      TEXT,
            created   TEXT    DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS budgets (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            category  TEXT    NOT NULL UNIQUE,
            amount    REAL    NOT NULL
        );
        CREATE TABLE IF NOT EXISTS settings (
            key       TEXT PRIMARY KEY,
            value     TEXT
        );
        """)
        self.conn.commit()

    def _seed_budgets(self):
        c = self.conn.cursor()
        for cat in CATEGORIES_EXPENSE[:6]:
            c.execute("INSERT OR IGNORE INTO budgets(category,amount) VALUES(?,?)", (cat, 500))
        self.conn.commit()

    # transactions
    def add_transaction(self, date, type_, amount, category, note=""):
        c = self.conn.cursor()
        c.execute("INSERT INTO transactions(date,type,amount,category,note) VALUES(?,?,?,?,?)",
                  (date, type_, amount, category, note))
        self.conn.commit()
        return c.lastrowid

    def update_transaction(self, id_, date, type_, amount, category, note):
        c = self.conn.cursor()
        c.execute("UPDATE transactions SET date=?,type=?,amount=?,category=?,note=? WHERE id=?",
                  (date, type_, amount, category, note, id_))
        self.conn.commit()

    def delete_transaction(self, id_):
        c = self.conn.cursor()
        c.execute("DELETE FROM transactions WHERE id=?", (id_,))
        self.conn.commit()

    def get_transactions(self, limit=None, type_=None, month=None, search=None):
        q = "SELECT * FROM transactions WHERE 1=1"
        p = []
        if type_:
            q += " AND type=?"; p.append(type_)
        if month:
            q += " AND strftime('%Y-%m', date)=?"; p.append(month)
        if search:
            q += " AND (note LIKE ? OR category LIKE ?)"; p += [f"%{search}%", f"%{search}%"]
        q += " ORDER BY date DESC, id DESC"
        if limit:
            q += f" LIMIT {limit}"
        return self.conn.execute(q, p).fetchall()

    def get_summary(self, month=None):
        where = ""
        p = []
        if month:
            where = "WHERE strftime('%Y-%m', date)=?"
            p.append(month)
        row = self.conn.execute(f"""
            SELECT
              COALESCE(SUM(CASE WHEN type='income'  THEN amount ELSE 0 END), 0) AS income,
              COALESCE(SUM(CASE WHEN type='expense' THEN amount ELSE 0 END), 0) AS expense
            FROM transactions {where}""", p).fetchone()
        return dict(row)

    def get_by_category(self, month=None, type_="expense"):
        where = "WHERE type=?"
        p = [type_]
        if month:
            where += " AND strftime('%Y-%m', date)=?"; p.append(month)
        rows = self.conn.execute(
            f"SELECT category, SUM(amount) as total FROM transactions {where} GROUP BY category ORDER BY total DESC",
            p).fetchall()
        return [dict(r) for r in rows]

    def get_monthly_trend(self, months=6):
        rows = self.conn.execute("""
            SELECT strftime('%Y-%m', date) as month,
                   SUM(CASE WHEN type='income' THEN amount ELSE 0 END) as income,
                   SUM(CASE WHEN type='expense' THEN amount ELSE 0 END) as expense
            FROM transactions
            GROUP BY month ORDER BY month DESC LIMIT ?""", (months,)).fetchall()
        return [dict(r) for r in reversed(rows)]

    # budgets
    def get_budgets(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM budgets ORDER BY category").fetchall()]

    def set_budget(self, category, amount):
        self.conn.execute("INSERT OR REPLACE INTO budgets(category,amount) VALUES(?,?)", (category, amount))
        self.conn.commit()

    def delete_budget(self, id_):
        self.conn.execute("DELETE FROM budgets WHERE id=?", (id_,))
        self.conn.commit()

    # settings
    def get_setting(self, key, default=""):
        r = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r[0] if r else default

    def set_setting(self, key, value):
        self.conn.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, value))
        self.conn.commit()


# ─── Styled Widgets ────────────────────────────────────────────────────────────
def styled_button(parent, text, command, color=ACCENT, width=14, **kw):
    btn = tk.Button(parent, text=text, command=command,
                    bg=color, fg=WHITE, relief="flat", bd=0,
                    font=FONT_BODY, cursor="hand2", width=width,
                    activebackground=color, activeforeground=WHITE,
                    padx=12, pady=6, **kw)
    btn.bind("<Enter>", lambda e: btn.config(bg=_lighten(color)))
    btn.bind("<Leave>", lambda e: btn.config(bg=color))
    return btn

def _lighten(hex_color, factor=0.15):
    h = hex_color.lstrip("#")
    r,g,b = int(h[0:2],16), int(h[2:4],16), int(h[4:6],16)
    r = min(255, int(r + (255-r)*factor))
    g = min(255, int(g + (255-g)*factor))
    b = min(255, int(b + (255-b)*factor))
    return f"#{r:02x}{g:02x}{b:02x}"

def label(parent, text, font=FONT_BODY, fg=TEXT, bg=None, **kw):
    return tk.Label(parent, text=text, font=font, fg=fg,
                    bg=bg or parent.cget("bg"), **kw)

def entry(parent, textvariable=None, width=22, **kw):
    e = tk.Entry(parent, textvariable=textvariable, width=width,
                 bg=BG3, fg=TEXT, insertbackground=TEXT,
                 relief="flat", bd=0, font=FONT_BODY,
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER, **kw)
    return e

def combo(parent, values, textvariable=None, width=20, **kw):
    style = ttk.Style()
    style.configure("Dark.TCombobox",
                     fieldbackground=BG3, background=BG3,
                     foreground=TEXT, arrowcolor=TEXT2,
                     selectbackground=ACCENT, selectforeground=WHITE)
    c = ttk.Combobox(parent, values=values, textvariable=textvariable,
                     width=width, style="Dark.TCombobox", font=FONT_BODY,
                     state="readonly", **kw)
    return c

def card(parent, **kw):
    f = tk.Frame(parent, bg=CARD, bd=0, relief="flat",
                 highlightthickness=1, highlightbackground=BORDER, **kw)
    return f

def separator(parent):
    return tk.Frame(parent, bg=BORDER, height=1)


# ─── Stat Card ─────────────────────────────────────────────────────────────────
class StatCard(tk.Frame):
    def __init__(self, parent, title, value, icon, color, **kw):
        super().__init__(parent, bg=CARD, bd=0,
                         highlightthickness=1, highlightbackground=BORDER, **kw)
        self.color = color
        # colored left bar
        tk.Frame(self, bg=color, width=4).pack(side="left", fill="y")
        inner = tk.Frame(self, bg=CARD, padx=16, pady=14)
        inner.pack(side="left", fill="both", expand=True)
        row1 = tk.Frame(inner, bg=CARD)
        row1.pack(fill="x")
        label(row1, icon, font=("Segoe UI", 20), fg=color, bg=CARD).pack(side="left")
        label(row1, title, font=FONT_SM, fg=TEXT2, bg=CARD).pack(side="right")
        self.val_lbl = label(inner, value, font=("Segoe UI", 20, "bold"), fg=WHITE, bg=CARD)
        self.val_lbl.pack(anchor="w", pady=(4,0))

    def update(self, value):
        self.val_lbl.config(text=value)


# ─── Transaction Dialog ────────────────────────────────────────────────────────
class TransactionDialog(tk.Toplevel):
    def __init__(self, parent, db, callback, tx=None):
        super().__init__(parent)
        self.db = db
        self.callback = callback
        self.tx = tx
        self.title("Edit Transaction" if tx else "Add Transaction")
        self.configure(bg=BG2)
        self.resizable(False, False)
        self.grab_set()
        self._build()
        if tx:
            self._populate(tx)
        self._center()

    def _center(self):
        self.update_idletasks()
        x = self.master.winfo_x() + (self.master.winfo_width()  - self.winfo_width())  // 2
        y = self.master.winfo_y() + (self.master.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

    def _build(self):
        pad = dict(padx=24, pady=8)
        hdr = tk.Frame(self, bg=ACCENT, pady=14)
        hdr.pack(fill="x")
        label(hdr, "✏️  Transaction", font=FONT_H2, fg=WHITE, bg=ACCENT).pack()

        body = tk.Frame(self, bg=BG2, padx=24, pady=16)
        body.pack(fill="both")

        # Type
        self.type_var = tk.StringVar(value="expense")
        row = tk.Frame(body, bg=BG2); row.pack(fill="x", pady=6)
        label(row, "Type", fg=TEXT2, bg=BG2).pack(anchor="w")
        btn_row = tk.Frame(row, bg=BG2); btn_row.pack(anchor="w", pady=4)
        self.btn_exp = self._type_btn(btn_row, "💸 Expense", "expense")
        self.btn_inc = self._type_btn(btn_row, "💰 Income",  "income")
        self.btn_exp.pack(side="left", padx=(0,8))
        self.btn_inc.pack(side="left")

        # Amount
        self.amount_var = tk.StringVar()
        self._field(body, "Amount ($)", self.amount_var)

        # Date
        self.date_var = tk.StringVar(value=date.today().isoformat())
        self._field(body, "Date (YYYY-MM-DD)", self.date_var)

        # Category
        label(body, "Category", fg=TEXT2, bg=BG2).pack(anchor="w", pady=(8,2))
        self.cat_var = tk.StringVar()
        self.cat_combo = combo(body, CATEGORIES_EXPENSE, self.cat_var, width=30)
        self.cat_combo.pack(anchor="w")

        # Note
        label(body, "Note (optional)", fg=TEXT2, bg=BG2).pack(anchor="w", pady=(10,2))
        self.note = tk.Text(body, bg=BG3, fg=TEXT, insertbackground=TEXT,
                            relief="flat", bd=0, height=3, width=34,
                            font=FONT_BODY, highlightthickness=1,
                            highlightbackground=BORDER, highlightcolor=ACCENT)
        self.note.pack()

        # Buttons
        btn_row2 = tk.Frame(body, bg=BG2, pady=16); btn_row2.pack()
        styled_button(btn_row2, "💾 Save", self._save, color=GREEN, width=12).pack(side="left", padx=6)
        styled_button(btn_row2, "✖ Cancel", self.destroy, color=BG3, width=10).pack(side="left")

        self.type_var.trace_add("write", self._on_type_change)
        self._on_type_change()

    def _type_btn(self, parent, text, value):
        btn = tk.Button(parent, text=text, font=FONT_BODY, relief="flat",
                        bd=0, cursor="hand2", padx=12, pady=6,
                        command=lambda v=value: self.type_var.set(v))
        return btn

    def _on_type_change(self, *_):
        t = self.type_var.get()
        exp_active = t == "expense"
        self.btn_exp.config(bg=RED   if exp_active else BG3,
                            fg=WHITE if exp_active else TEXT2)
        self.btn_inc.config(bg=GREEN if not exp_active else BG3,
                            fg=WHITE if not exp_active else TEXT2)
        cats = CATEGORIES_EXPENSE if exp_active else CATEGORIES_INCOME
        self.cat_combo.config(values=cats)
        if self.cat_var.get() not in cats:
            self.cat_var.set(cats[0])

    def _field(self, parent, lbl_text, var):
        label(parent, lbl_text, fg=TEXT2, bg=BG2).pack(anchor="w", pady=(8,2))
        entry(parent, textvariable=var, width=34).pack(anchor="w")

    def _populate(self, tx):
        self.type_var.set(tx["type"])
        self.amount_var.set(str(tx["amount"]))
        self.date_var.set(tx["date"])
        self.cat_var.set(tx["category"])
        self.note.insert("1.0", tx["note"] or "")

    def _save(self):
        try:
            amount = float(self.amount_var.get())
            assert amount > 0
        except:
            messagebox.showerror("Error", "Enter a valid positive amount.", parent=self)
            return
        d = self.date_var.get().strip()
        try:
            datetime.strptime(d, "%Y-%m-%d")
        except:
            messagebox.showerror("Error", "Date must be YYYY-MM-DD.", parent=self)
            return
        note = self.note.get("1.0", "end-1c").strip()
        cat  = self.cat_var.get()
        typ  = self.type_var.get()
        if self.tx:
            self.db.update_transaction(self.tx["id"], d, typ, amount, cat, note)
        else:
            self.db.add_transaction(d, typ, amount, cat, note)
        self.callback()
        self.destroy()


# ─── Budget Dialog ─────────────────────────────────────────────────────────────
class BudgetDialog(tk.Toplevel):
    def __init__(self, parent, db, callback):
        super().__init__(parent)
        self.db = db
        self.callback = callback
        self.title("Manage Budgets")
        self.configure(bg=BG2)
        self.geometry("520x500")
        self.grab_set()
        self._build()
        self._refresh()
        self._center()

    def _center(self):
        self.update_idletasks()
        x = self.master.winfo_x() + (self.master.winfo_width()  - self.winfo_width())  // 2
        y = self.master.winfo_y() + (self.master.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

    def _build(self):
        hdr = tk.Frame(self, bg=YELLOW, pady=14); hdr.pack(fill="x")
        label(hdr, "📊 Budget Manager", font=FONT_H2, fg=BG, bg=YELLOW).pack()

        body = tk.Frame(self, bg=BG2, padx=20, pady=12); body.pack(fill="both", expand=True)

        # Add row
        add_row = tk.Frame(body, bg=BG2); add_row.pack(fill="x", pady=8)
        self.cat_var = tk.StringVar()
        self.amt_var = tk.StringVar()
        combo(add_row, CATEGORIES_EXPENSE, self.cat_var, width=22).pack(side="left", padx=(0,8))
        entry(add_row, self.amt_var, width=10).pack(side="left", padx=(0,8))
        styled_button(add_row, "➕ Add", self._add, color=ACCENT, width=8).pack(side="left")

        separator(body).pack(fill="x", pady=8)

        # List
        cols = ("Category", "Monthly Budget ($)")
        self.tree = ttk.Treeview(body, columns=cols, show="headings", height=10)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, anchor="w" if c=="Category" else "e", width=220 if c=="Category" else 150)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background=BG3, foreground=TEXT,
                        fieldbackground=BG3, rowheight=28, font=FONT_BODY)
        style.configure("Treeview.Heading", background=BG2, foreground=TEXT2,
                        font=FONT_SM, relief="flat")
        style.map("Treeview", background=[("selected", ACCENT)])
        self.tree.pack(fill="both", expand=True)
        self.tree.tag_configure("odd", background=CARD)

        btn_row = tk.Frame(body, bg=BG2, pady=10); btn_row.pack()
        styled_button(btn_row, "🗑 Delete", self._delete, color=RED, width=10).pack(side="left", padx=4)
        styled_button(btn_row, "✖ Close",  self.destroy, color=BG3, width=10).pack(side="left")

    def _refresh(self):
        self.tree.delete(*self.tree.get_children())
        for i, b in enumerate(self.db.get_budgets()):
            tag = "odd" if i % 2 else ""
            self.tree.insert("", "end", iid=b["id"],
                             values=(b["category"], f"${b['amount']:,.2f}"), tags=(tag,))

    def _add(self):
        cat = self.cat_var.get()
        try:
            amt = float(self.amt_var.get())
            assert amt > 0
        except:
            messagebox.showerror("Error", "Enter a valid amount.", parent=self)
            return
        self.db.set_budget(cat, amt)
        self.amt_var.set("")
        self._refresh()
        self.callback()

    def _delete(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Info", "Select a budget to delete.", parent=self)
            return
        self.db.delete_budget(sel[0])
        self._refresh()
        self.callback()


# ─── Charts Panel ──────────────────────────────────────────────────────────────
class ChartsPanel(tk.Frame):
    def __init__(self, parent, db):
        super().__init__(parent, bg=BG)
        self.db = db
        self._build()

    def _build(self):
        header = tk.Frame(self, bg=BG, padx=20, pady=16)
        header.pack(fill="x")
        label(header, "📈  Analytics", font=FONT_H2, fg=WHITE, bg=BG).pack(side="left")

        # Month selector
        self.month_var = tk.StringVar(value=date.today().strftime("%Y-%m"))
        months = []
        for i in range(12):
            d = date.today().replace(day=1) - timedelta(days=i*28)
            months.append(d.strftime("%Y-%m"))
        combo(header, months, self.month_var, width=12).pack(side="right")
        styled_button(header, "🔄 Refresh", self.refresh, color=ACCENT, width=10).pack(side="right", padx=8)

        self.chart_frame = tk.Frame(self, bg=BG)
        self.chart_frame.pack(fill="both", expand=True, padx=16, pady=8)
        self.refresh()

    def refresh(self):
        for w in self.chart_frame.winfo_children():
            w.destroy()

        if not HAS_MPL:
            label(self.chart_frame, "⚠ Install matplotlib:\npip install matplotlib",
                  font=FONT_H3, fg=YELLOW, bg=BG).pack(expand=True)
            return

        month = self.month_var.get()
        by_cat   = self.db.get_by_category(month, "expense")
        trend    = self.db.get_monthly_trend(6)
        summary  = self.db.get_summary(month)

        fig = Figure(figsize=(11, 7), facecolor=BG)
        fig.subplots_adjust(hspace=0.45, wspace=0.35)

        # 1. Donut – expense by category
        ax1 = fig.add_subplot(2, 2, 1)
        ax1.set_facecolor(BG)
        if by_cat:
            labels = [r["category"] for r in by_cat]
            sizes  = [r["total"]    for r in by_cat]
            colors = [ACCENT, ACCENT2, GREEN, YELLOW, "#A78BFA", "#34D399",
                      "#F472B6", "#60A5FA", "#FB923C", "#A3E635", "#38BDF8", "#E879F9", TEXT2]
            wedges, _ = ax1.pie(sizes, colors=colors[:len(sizes)],
                                startangle=90, wedgeprops=dict(width=0.55))
            ax1.legend(wedges, [l[:18] for l in labels], loc="center left",
                       bbox_to_anchor=(1, 0, 0.5, 1), fontsize=7,
                       facecolor=BG2, edgecolor=BORDER, labelcolor=TEXT)
        else:
            ax1.text(0, 0, "No data", color=TEXT2, ha="center", fontsize=10)
        ax1.set_title("Expenses by Category", color=TEXT, fontsize=10, pad=10)

        # 2. Bar – income vs expense trend
        ax2 = fig.add_subplot(2, 2, 2)
        ax2.set_facecolor(BG)
        if trend:
            months_lbl = [t["month"][5:] for t in trend]
            inc = [t["income"]  for t in trend]
            exp = [t["expense"] for t in trend]
            x = range(len(months_lbl))
            w = 0.35
            ax2.bar([i-w/2 for i in x], inc, width=w, color=GREEN,  label="Income",  alpha=0.85)
            ax2.bar([i+w/2 for i in x], exp, width=w, color=RED,    label="Expense", alpha=0.85)
            ax2.set_xticks(list(x)); ax2.set_xticklabels(months_lbl, color=TEXT2, fontsize=8)
            ax2.tick_params(axis="y", colors=TEXT2, labelsize=8)
            ax2.legend(facecolor=BG2, edgecolor=BORDER, labelcolor=TEXT, fontsize=8)
            ax2.spines[:].set_visible(False)
            ax2.set_facecolor(BG); ax2.tick_params(colors=TEXT2)
            ax2.yaxis.label.set_color(TEXT2)
        else:
            ax2.text(0.5, 0.5, "No data", color=TEXT2, ha="center", transform=ax2.transAxes)
        ax2.set_title("Income vs Expense Trend", color=TEXT, fontsize=10, pad=10)

        # 3. Horizontal bar – top expense categories
        ax3 = fig.add_subplot(2, 2, 3)
        ax3.set_facecolor(BG)
        if by_cat:
            top = by_cat[:7]
            cats = [r["category"][:20] for r in top]
            vals = [r["total"] for r in top]
            bars = ax3.barh(cats, vals, color=ACCENT, alpha=0.85, height=0.55)
            for bar, v in zip(bars, vals):
                ax3.text(bar.get_width()+2, bar.get_y()+bar.get_height()/2,
                         f"${v:,.0f}", va="center", color=TEXT2, fontsize=7)
            ax3.invert_yaxis()
            ax3.set_yticks(range(len(cats))); ax3.set_yticklabels(cats, color=TEXT2, fontsize=8)
            ax3.tick_params(axis="x", colors=TEXT2, labelsize=7)
            ax3.spines[:].set_visible(False)
        else:
            ax3.text(0.5, 0.5, "No data", color=TEXT2, ha="center", transform=ax3.transAxes)
        ax3.set_title("Top Spending Categories", color=TEXT, fontsize=10, pad=10)

        # 4. Net savings gauge
        ax4 = fig.add_subplot(2, 2, 4)
        ax4.set_facecolor(BG)
        inc_s = summary.get("income", 0)
        exp_s = summary.get("expense", 0)
        net   = inc_s - exp_s
        if inc_s > 0:
            pct = min(max(net / inc_s, -1), 1)
            color = GREEN if pct >= 0 else RED
            ax4.barh(["Savings Rate"], [abs(pct)*100], color=color, alpha=0.85, height=0.4)
            ax4.barh(["Savings Rate"], [100], color=BG3, alpha=0.3, height=0.4)
            ax4.set_xlim(0, 100)
            ax4.text(50, 0, f"{pct*100:.1f}%", ha="center", va="center",
                     color=WHITE, fontsize=16, fontweight="bold")
            ax4.tick_params(axis="x", colors=TEXT2, labelsize=7)
            ax4.set_yticks([]); ax4.spines[:].set_visible(False)
        else:
            ax4.text(0.5, 0.5, "No income data", color=TEXT2, ha="center", transform=ax4.transAxes)
        ax4.set_title("Monthly Savings Rate", color=TEXT, fontsize=10, pad=10)

        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)


# ─── Transactions Panel ────────────────────────────────────────────────────────
class TransactionsPanel(tk.Frame):
    def __init__(self, parent, db):
        super().__init__(parent, bg=BG)
        self.db = db
        self._build()
        self.refresh()

    def _build(self):
        # Toolbar
        tb = tk.Frame(self, bg=BG, padx=20, pady=14); tb.pack(fill="x")
        label(tb, "💳  Transactions", font=FONT_H2, fg=WHITE, bg=BG).pack(side="left")
        styled_button(tb, "📤 Export CSV", self._export, color=BG3, width=12).pack(side="right", padx=4)
        styled_button(tb, "➕ Add", self._add, color=ACCENT, width=8).pack(side="right", padx=4)

        # Filter row
        fr = tk.Frame(self, bg=BG2, padx=20, pady=10); fr.pack(fill="x")
        label(fr, "Filter:", fg=TEXT2, bg=BG2).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        entry(fr, self.search_var, width=20).pack(side="left", padx=8)
        self.type_filter = tk.StringVar(value="all")
        for val, txt in [("all","All"), ("income","Income"), ("expense","Expense")]:
            rb = tk.Radiobutton(fr, text=txt, variable=self.type_filter,
                                value=val, bg=BG2, fg=TEXT2, selectcolor=BG2,
                                activebackground=BG2, activeforeground=WHITE,
                                font=FONT_SM, cursor="hand2",
                                command=self.refresh)
            rb.pack(side="left", padx=6)
        self.month_var2 = tk.StringVar(value="")
        months = [""] + [
            (date.today().replace(day=1) - timedelta(days=i*28)).strftime("%Y-%m")
            for i in range(12)
        ]
        combo(fr, months, self.month_var2, width=10).pack(side="left", padx=8)
        styled_button(fr, "🔄", self.refresh, color=BG3, width=3).pack(side="left")

        # Treeview
        cols = ("Date", "Type", "Category", "Amount", "Note")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        widths = {"Date":100,"Type":80,"Category":200,"Amount":100,"Note":280}
        for c in cols:
            self.tree.heading(c, text=c, command=lambda _c=c: None)
            self.tree.column(c, width=widths[c], anchor="w" if c!="Amount" else "e")
        style = ttk.Style()
        style.configure("Treeview", background=BG2, foreground=TEXT,
                        fieldbackground=BG2, rowheight=30, font=FONT_BODY)
        style.configure("Treeview.Heading", background=BG3, foreground=TEXT2,
                        font=("Segoe UI", 10, "bold"), relief="flat")
        style.map("Treeview", background=[("selected", ACCENT)])

        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(20,0), pady=8)
        sb.pack(side="left", fill="y", pady=8)

        self.tree.tag_configure("income",  foreground=GREEN)
        self.tree.tag_configure("expense", foreground=RED)
        self.tree.tag_configure("alt",     background=CARD)

        # Bottom buttons
        bb = tk.Frame(self, bg=BG, padx=20, pady=8); bb.pack(fill="x")
        styled_button(bb, "✏️ Edit",   self._edit,   color=YELLOW, width=8).pack(side="left", padx=4)
        styled_button(bb, "🗑 Delete", self._delete, color=RED,    width=8).pack(side="left", padx=4)
        self.status = label(bb, "", fg=TEXT2, bg=BG, font=FONT_SM)
        self.status.pack(side="right")

    def refresh(self, *_):
        self.tree.delete(*self.tree.get_children())
        t = self.type_filter.get() if self.type_filter.get() != "all" else None
        m = self.month_var2.get() or None
        s = self.search_var.get().strip() or None
        txs = self.db.get_transactions(type_=t, month=m, search=s)
        for i, tx in enumerate(txs):
            sign = "+" if tx["type"]=="income" else "-"
            tags = [tx["type"]]
            if i % 2: tags.append("alt")
            self.tree.insert("", "end", iid=tx["id"],
                             values=(tx["date"], tx["type"].title(),
                                     tx["category"],
                                     f"{sign}${tx['amount']:,.2f}",
                                     tx["note"] or ""),
                             tags=tuple(tags))
        self.status.config(text=f"{len(txs)} transaction(s)")

    def _selected_id(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def _add(self):
        TransactionDialog(self, self.db, self.refresh)

    def _edit(self):
        id_ = self._selected_id()
        if not id_:
            messagebox.showinfo("Info", "Select a transaction to edit.")
            return
        txs = self.db.get_transactions()
        tx  = next((t for t in txs if t["id"]==id_), None)
        if tx:
            TransactionDialog(self, self.db, self.refresh, tx)

    def _delete(self):
        id_ = self._selected_id()
        if not id_:
            messagebox.showinfo("Info", "Select a transaction to delete.")
            return
        if messagebox.askyesno("Confirm", "Delete this transaction?"):
            self.db.delete_transaction(id_)
            self.refresh()

    def _export(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV","*.csv")],
                                            title="Export Transactions")
        if not path: return
        txs = self.db.get_transactions()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ID","Date","Type","Amount","Category","Note"])
            for tx in txs:
                w.writerow([tx["id"],tx["date"],tx["type"],tx["amount"],tx["category"],tx["note"]])
        messagebox.showinfo("Exported", f"Saved {len(txs)} rows to:\n{path}")


# ─── Budget Panel ──────────────────────────────────────────────────────────────
class BudgetPanel(tk.Frame):
    def __init__(self, parent, db):
        super().__init__(parent, bg=BG)
        self.db = db
        self._build()
        self.refresh()

    def _build(self):
        hdr = tk.Frame(self, bg=BG, padx=20, pady=16); hdr.pack(fill="x")
        label(hdr, "🎯  Budget Tracker", font=FONT_H2, fg=WHITE, bg=BG).pack(side="left")
        self.month_var = tk.StringVar(value=date.today().strftime("%Y-%m"))
        months = [(date.today().replace(day=1)-timedelta(days=i*28)).strftime("%Y-%m") for i in range(12)]
        combo(hdr, months, self.month_var, width=12).pack(side="right")
        styled_button(hdr, "⚙ Manage", self._manage, color=ACCENT, width=10).pack(side="right", padx=8)
        styled_button(hdr, "🔄", self.refresh, color=BG3, width=3).pack(side="right")

        self.scroll_frame = tk.Frame(self, bg=BG)
        self.scroll_frame.pack(fill="both", expand=True, padx=20)

    def refresh(self, *_):
        for w in self.scroll_frame.winfo_children():
            w.destroy()
        month = self.month_var.get()
        budgets  = self.db.get_budgets()
        by_cat   = {r["category"]: r["total"] for r in self.db.get_by_category(month, "expense")}

        if not budgets:
            label(self.scroll_frame, "No budgets set.\nClick ⚙ Manage to add budgets.",
                  font=FONT_H3, fg=TEXT2, bg=BG).pack(expand=True, pady=80)
            return

        canvas = tk.Canvas(self.scroll_frame, bg=BG, highlightthickness=0)
        vsb = ttk.Scrollbar(self.scroll_frame, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        for b in budgets:
            cat    = b["category"]
            budget = b["amount"]
            spent  = by_cat.get(cat, 0)
            pct    = min(spent / budget, 1.0) if budget else 0
            over   = spent > budget

            row = tk.Frame(inner, bg=CARD, padx=16, pady=12,
                           highlightthickness=1, highlightbackground=BORDER)
            row.pack(fill="x", pady=5, padx=2)

            top = tk.Frame(row, bg=CARD); top.pack(fill="x")
            label(top, cat, font=FONT_BODY, fg=WHITE, bg=CARD).pack(side="left")
            color = RED if over else (YELLOW if pct > 0.8 else GREEN)
            label(top, f"${spent:,.0f} / ${budget:,.0f}", font=FONT_BODY, fg=color, bg=CARD).pack(side="right")

            # progress bar
            bar_bg = tk.Frame(row, bg=BG3, height=8); bar_bg.pack(fill="x", pady=(8,4))
            bar_bg.update_idletasks()
            w = bar_bg.winfo_reqwidth()
            tk.Frame(bar_bg, bg=color, height=8, width=int(pct*w)).place(x=0, y=0)

            status = "🔴 OVER BUDGET" if over else (f"🟡 {pct*100:.0f}% used" if pct>0.8 else f"🟢 {pct*100:.0f}% used")
            label(row, status, font=FONT_SM, fg=TEXT2, bg=CARD).pack(anchor="w")

    def _manage(self):
        BudgetDialog(self, self.db, self.refresh)


# ─── Dashboard Panel ───────────────────────────────────────────────────────────
class DashboardPanel(tk.Frame):
    def __init__(self, parent, db):
        super().__init__(parent, bg=BG)
        self.db = db
        self._build()
        self.refresh()

    def _build(self):
        # Header
        hdr = tk.Frame(self, bg=BG, padx=20, pady=20); hdr.pack(fill="x")
        label(hdr, "💎  Finance Dashboard", font=FONT_H1, fg=WHITE, bg=BG).pack(side="left")
        today_str = date.today().strftime("%B %Y")
        label(hdr, today_str, font=FONT_BODY, fg=TEXT2, bg=BG).pack(side="right")

        # Stat cards row
        self.stat_row = tk.Frame(self, bg=BG, padx=20); self.stat_row.pack(fill="x")
        self.card_bal  = StatCard(self.stat_row, "Net Balance", "$0.00", "💰", ACCENT)
        self.card_inc  = StatCard(self.stat_row, "Income",      "$0.00", "📈", GREEN)
        self.card_exp  = StatCard(self.stat_row, "Expenses",    "$0.00", "📉", RED)
        self.card_save = StatCard(self.stat_row, "Savings Rate","0.0%",  "🎯", YELLOW)
        for c in [self.card_bal, self.card_inc, self.card_exp, self.card_save]:
            c.pack(side="left", fill="x", expand=True, padx=6, pady=4)

        separator(self).pack(fill="x", padx=20, pady=12)

        # Mini-chart + recent
        mid = tk.Frame(self, bg=BG, padx=20); mid.pack(fill="both", expand=True)

        # Recent transactions
        recent_frame = card(mid); recent_frame.pack(side="left", fill="both", expand=True, padx=(0,10))
        label(recent_frame, "🕐 Recent Transactions", font=FONT_H3, fg=WHITE, bg=CARD,
              padx=14, pady=10).pack(fill="x")
        separator(recent_frame).pack(fill="x")
        self.recent_list = tk.Frame(recent_frame, bg=CARD); self.recent_list.pack(fill="both", expand=True, padx=14, pady=8)

        # Quick add
        qa = card(mid); qa.pack(side="right", fill="y", padx=(10,0))
        label(qa, "⚡ Quick Add", font=FONT_H3, fg=WHITE, bg=CARD, padx=14, pady=10).pack(fill="x")
        separator(qa).pack(fill="x")
        body = tk.Frame(qa, bg=CARD, padx=14, pady=12); body.pack(fill="both")

        self.qa_type = tk.StringVar(value="expense")
        for v, txt, c in [("expense","💸 Expense",RED),("income","💰 Income",GREEN)]:
            rb = tk.Radiobutton(body, text=txt, variable=self.qa_type,
                                value=v, bg=CARD, fg=c, selectcolor=CARD,
                                activebackground=CARD, activeforeground=WHITE,
                                font=FONT_BODY, cursor="hand2")
            rb.pack(anchor="w")

        label(body, "Amount ($)", fg=TEXT2, bg=CARD).pack(anchor="w", pady=(10,2))
        self.qa_amt = tk.StringVar()
        entry(body, self.qa_amt, width=18).pack(anchor="w")

        label(body, "Category", fg=TEXT2, bg=CARD).pack(anchor="w", pady=(8,2))
        self.qa_cat = tk.StringVar()
        self.qa_combo = combo(body, CATEGORIES_EXPENSE, self.qa_cat, width=18)
        self.qa_combo.pack(anchor="w")

        label(body, "Note", fg=TEXT2, bg=CARD).pack(anchor="w", pady=(8,2))
        self.qa_note = tk.StringVar()
        entry(body, self.qa_note, width=18).pack(anchor="w")

        styled_button(body, "➕ Add Transaction", self._quick_add, color=ACCENT, width=18).pack(pady=14)

    def _quick_add(self):
        try:
            amt = float(self.qa_amt.get())
            assert amt > 0
        except:
            messagebox.showerror("Error", "Enter a valid amount.")
            return
        cat = self.qa_cat.get() or (CATEGORIES_EXPENSE[0])
        self.db.add_transaction(date.today().isoformat(),
                                self.qa_type.get(), amt, cat,
                                self.qa_note.get())
        self.qa_amt.set("")
        self.qa_note.set("")
        self.refresh()

    def refresh(self):
        month = date.today().strftime("%Y-%m")
        s = self.db.get_summary(month)
        inc, exp = s["income"], s["expense"]
        net  = inc - exp
        rate = (net/inc*100) if inc else 0

        c = GREEN if net >= 0 else RED
        self.card_bal.val_lbl.config(fg=c)
        self.card_bal.update(f"${net:,.2f}")
        self.card_inc.update(f"${inc:,.2f}")
        self.card_exp.update(f"${exp:,.2f}")
        self.card_save.update(f"{rate:.1f}%")

        # Recent
        for w in self.recent_list.winfo_children(): w.destroy()
        txs = self.db.get_transactions(limit=8)
        if not txs:
            label(self.recent_list, "No transactions yet.", fg=TEXT2, bg=CARD).pack(pady=20)
        for tx in txs:
            row = tk.Frame(self.recent_list, bg=CARD); row.pack(fill="x", pady=3)
            sign  = "+" if tx["type"]=="income" else "-"
            color = GREEN if tx["type"]=="income" else RED
            label(row, tx["date"], fg=TEXT2, bg=CARD, font=FONT_SM).pack(side="left")
            label(row, tx["category"][:22], fg=TEXT, bg=CARD, font=FONT_SM).pack(side="left", padx=12)
            label(row, f"{sign}${tx['amount']:,.2f}", fg=color, bg=CARD,
                  font=("Segoe UI",10,"bold")).pack(side="right")


# ─── Main App ──────────────────────────────────────────────────────────────────
class FinanceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("💎 Personal Finance Tracker")
        self.geometry("1200x750")
        self.minsize(900, 600)
        self.configure(bg=BG)
        self.db = Database()
        self._apply_styles()
        self._build_layout()
        self._show_panel("dashboard")

    def _apply_styles(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TEXT)

    def _build_layout(self):
        # Sidebar
        self.sidebar = tk.Frame(self, bg=BG2, width=200)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # Logo
        logo_frame = tk.Frame(self.sidebar, bg=ACCENT, pady=20)
        logo_frame.pack(fill="x")
        label(logo_frame, "💎", font=("Segoe UI",28), fg=WHITE, bg=ACCENT).pack()
        label(logo_frame, "Finance Tracker", font=("Segoe UI",10,"bold"), fg=WHITE, bg=ACCENT).pack()

        # Nav
        self.nav_btns = {}
        nav_items = [
            ("dashboard",     "🏠  Dashboard"),
            ("transactions",  "💳  Transactions"),
            ("charts",        "📈  Analytics"),
            ("budgets",       "🎯  Budgets"),
        ]
        nav_frame = tk.Frame(self.sidebar, bg=BG2, pady=12)
        nav_frame.pack(fill="x")
        for key, text in nav_items:
            btn = tk.Button(nav_frame, text=text, font=FONT_BODY,
                            bg=BG2, fg=TEXT2, relief="flat", bd=0,
                            anchor="w", padx=20, pady=10, cursor="hand2",
                            activebackground=BG3, activeforeground=WHITE,
                            command=lambda k=key: self._show_panel(k))
            btn.pack(fill="x")
            self.nav_btns[key] = btn

        # Bottom info
        info = tk.Frame(self.sidebar, bg=BG2)
        info.pack(side="bottom", fill="x", pady=12, padx=12)
        separator(info).pack(fill="x", pady=8)
        label(info, "v1.0  |  SQLite", fg=TEXT2, bg=BG2, font=FONT_SM).pack()

        # Main content
        self.content = tk.Frame(self, bg=BG)
        self.content.pack(side="right", fill="both", expand=True)

        # Pre-build panels
        self.panels = {
            "dashboard":    DashboardPanel(self.content, self.db),
            "transactions": TransactionsPanel(self.content, self.db),
            "charts":       ChartsPanel(self.content, self.db),
            "budgets":      BudgetPanel(self.content, self.db),
        }

    def _show_panel(self, key):
        for k, p in self.panels.items():
            p.pack_forget()
        for k, b in self.nav_btns.items():
            b.config(bg=BG2, fg=TEXT2)
        self.panels[key].pack(fill="both", expand=True)
        self.nav_btns[key].config(bg=ACCENT, fg=WHITE)
        # Refresh on show
        if hasattr(self.panels[key], "refresh"):
            self.panels[key].refresh()


if __name__ == "__main__":
    app = FinanceApp()
    app.mainloop()