# Classic Models Python Website (Flask + MySQL)

A simple website using Python Flask and MySQL based on the `classicmodels` database.

## Features

- Dashboard with totals for customers, orders, products, and total payments
- Top 5 customers by total payments
- Recent orders list
- Customer search page (`/customers`)
- Order detail page (`/orders/<orderNumber>`)
- Advanced order search by customer, product, status, and date range (`/search`)
- Analytics by customer, time, and product (`/analytics`)
- Pivot revenue table by month + order status
- Charts (bar, pie, line) using Chart.js

## Requirements

- Python 3.10+
- MySQL server with `classicmodels` schema loaded

## Setup

1. Create and activate virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create environment file:

```bash
cp .env.example .env
```

4. Edit `.env` with your MySQL credentials.

## Run

```bash
python app.py
```

Optional custom port:

```bash
PORT=5001 python app.py
```

Then open: `http://127.0.0.1:5000`

## Project Structure

- `app.py` - Flask routes and pages
- `db.py` - MySQL pool and query helpers
- `templates/` - Jinja2 templates
- `static/styles.css` - Basic styling
