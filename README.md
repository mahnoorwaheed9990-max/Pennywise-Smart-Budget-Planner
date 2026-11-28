# Pennywise — Smart Budget Planner 💰

Pennywise is a personal finance web application built with Python Flask, SQLite, HTML, CSS, and JavaScript. It helps users record income and expenses, set monthly category budgets, visualize spending, and estimate month-end expenses.

## Features
- Add and delete income and expense transactions
- Categorize spending
- Set or update monthly budgets by category
- View current balance, income, and expenses
- Visualize income vs. expenses over recent months
- View expense breakdown by category
- Estimate month-end spending using average daily spending
- Highlight budget categories that are over their limits
- SQLite database persists transactions and budgets

## Tech Stack
- Frontend: HTML5, CSS3, JavaScript, Chart.js
- Backend: Python, Flask
- Database: SQLite

## Run Locally

### 1. Create and activate a virtual environment
Windows:
```bash
py -m venv venv
venv\Scripts\activate
```
macOS/Linux:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Start the application
```bash
python app.py
```

### 4. Open the app
Visit http://127.0.0.1:5000

The SQLite database (`budget.db`) is created automatically on first run.

## How the Forecast Works
For the current month, the app divides recorded expenses by the number of elapsed days and multiplies that daily average by the number of days in the month. This is a simple baseline estimate, not a trained machine-learning model. Forecast quality improves when users enter transactions regularly.

## Project Structure
```text
smart_budget_planner/
├── app.py
├── requirements.txt
├── README.md
├── budget.db          # created automatically
├── templates/
│   └── index.html
└── static/
    └── style.css
```

## Future Enhancements
- Add login and individual user accounts
- Add recurring transactions
- Add savings goals
- Train a forecasting model using historical transaction data
- Export monthly reports to PDF or CSV
- Add automated notifications for budget limits
- Add tests and production deployment configuration

## Disclaimer
Forecasts are estimates based on recorded transactions and are for educational planning purposes only. They are not financial advice.
