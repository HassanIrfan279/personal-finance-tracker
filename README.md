# 💎 Personal Finance Tracker

A lightweight, fully offline personal finance tracker built with Python, Tkinter, and SQLite. Track income and expenses, set monthly budgets, and visualize your spending — all from a clean dark-themed desktop app.

---

## ✨ Features

- **Dashboard** — Live stat cards (balance, income, expenses, savings rate), quick-add form, and recent transaction feed
- **Transactions** — Full CRUD (add, edit, delete), search, filter by type & month, and CSV export
- **Analytics** — 4 matplotlib charts: expense donut, income vs expense bar trend, top spending categories, savings rate gauge
- **Budgets** — Set monthly limits per category with color-coded progress bars (green → yellow → red)
- **Persistent storage** — All data saved to a local `finance.db` SQLite file
- **13 expense + 8 income categories** with emoji labels

---

## 🖥️ Requirements

| Requirement | Version |
|---|---|
| Python | 3.8+ |
| tkinter | Bundled with Python (see notes) |
| matplotlib | `pip install matplotlib` |

> **Note:** `tkinter` is included with most Python installers on Windows and macOS. On Linux, install it with:
> ```bash
> sudo apt install python3-tk      # Debian / Ubuntu
> sudo dnf install python3-tkinter # Fedora
> ```

---

## 🚀 Installation & Running

**1. Clone or download the file**
```bash
# Download just the script
curl -O finance_tracker.py
```

**2. Install the only external dependency**
```bash
pip install matplotlib
```

**3. Run the app**
```bash
python finance_tracker.py
```

A `finance.db` file will be created automatically in the same directory on first launch.

---

## 📁 File Structure

```
finance_tracker.py   ← entire app (single file)
finance.db           ← auto-created SQLite database
```

---

## 🗂️ Database Schema

The app manages three tables internally — no setup required.

### `transactions`
| Column | Type | Description |
|---|---|---|
| id | INTEGER | Auto-incremented primary key |
| date | TEXT | ISO format: `YYYY-MM-DD` |
| type | TEXT | `income` or `expense` |
| amount | REAL | Positive value |
| category | TEXT | Selected from predefined list |
| note | TEXT | Optional free-text note |
| created | TEXT | Auto timestamp |

### `budgets`
| Column | Type | Description |
|---|---|---|
| id | INTEGER | Auto-incremented primary key |
| category | TEXT | Unique category name |
| amount | REAL | Monthly budget limit |

### `settings`
| Column | Type | Description |
|---|---|---|
| key | TEXT | Setting name |
| value | TEXT | Setting value |

---

## 📊 Charts (Analytics Panel)

Requires `matplotlib`. Install with `pip install matplotlib` if charts don't appear.

| Chart | Description |
|---|---|
| Expense Donut | Spending breakdown by category for selected month |
| Income vs Expense | 6-month bar trend comparison |
| Top Spending | Horizontal bar chart of top 7 expense categories |
| Savings Rate | Gauge showing `(income - expenses) / income` as a percentage |

---

## 💸 Categories

**Expense categories**
🍔 Food & Dining · 🚗 Transport · 🏠 Housing · 💡 Utilities · 🛒 Shopping · 🎬 Entertainment · 💊 Healthcare · 📚 Education · ✈️ Travel · 💼 Business · 🎁 Gifts · 💰 Savings · ❓ Other

**Income categories**
💼 Salary · 💻 Freelance · 📈 Investment · 🏦 Interest · 🎁 Gift Received · 🔄 Refund · 📦 Rental · ❓ Other Income

---

## 📤 Exporting Data

Go to the **Transactions** panel and click **📤 Export CSV**. A save dialog will appear. The exported file contains:

```
ID, Date, Type, Amount, Category, Note
```

---

## 🎨 UI Theme

The app uses a custom dark theme with the following palette:

| Role | Color |
|---|---|
| Background | `#0F1117` |
| Card | `#1E2235` |
| Accent (purple) | `#6C63FF` |
| Income (teal) | `#2DD4BF` |
| Expense (red) | `#F87171` |
| Warning (yellow) | `#FBBF24` |

---

## 🛠️ Troubleshooting

**App won't open / `ModuleNotFoundError: No module named 'tkinter'`**
Install tkinter for your OS (see Requirements above).

**Charts are blank / `No module named 'matplotlib'`**
```bash
pip install matplotlib
```

**Database errors on startup**
Delete `finance.db` in the same folder — the app will recreate it fresh.

**Window appears off-screen on multi-monitor setups**
Resize and reposition the window; position is not currently saved between sessions.

---

## 📝 License

Free to use and modify for personal projects.
