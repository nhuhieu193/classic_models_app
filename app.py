import os
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, abort, render_template, request

load_dotenv(Path(__file__).resolve().parent / ".env")

from db import fetch_all, fetch_one

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-secret")


def _build_common_filters() -> tuple[str, list[str], dict[str, str]]:
    customer = request.args.get("customer", "").strip()
    product = request.args.get("product", "").strip()
    status = request.args.get("status", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    conditions: list[str] = []
    params: list[str] = []

    if customer:
        conditions.append("c.customerName LIKE %s")
        params.append(f"%{customer}%")

    if product:
        conditions.append("p.productName LIKE %s")
        params.append(f"%{product}%")

    if status:
        conditions.append("o.status = %s")
        params.append(status)

    if start_date:
        conditions.append("o.orderDate >= %s")
        params.append(start_date)

    if end_date:
        conditions.append("o.orderDate <= %s")
        params.append(end_date)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    filters = {
        "customer": customer,
        "product": product,
        "status": status,
        "start_date": start_date,
        "end_date": end_date,
    }
    return where_clause, params, filters


@app.route("/")
def index():
    stats = {
        "customers": fetch_one("SELECT COUNT(*) AS total FROM customers"),
        "orders": fetch_one("SELECT COUNT(*) AS total FROM orders"),
        "products": fetch_one("SELECT COUNT(*) AS total FROM products"),
        "payments": fetch_one("SELECT ROUND(SUM(amount), 2) AS total FROM payments"),
    }

    top_customers = fetch_all(
        """
        SELECT
            c.customerNumber,
            c.customerName,
            c.country,
            ROUND(SUM(p.amount), 2) AS totalPaid
        FROM customers c
        JOIN payments p ON p.customerNumber = c.customerNumber
        GROUP BY c.customerNumber, c.customerName, c.country
        ORDER BY totalPaid DESC
        LIMIT 5
        """
    )

    recent_orders = fetch_all(
        """
        SELECT
            o.orderNumber,
            o.orderDate,
            o.status,
            c.customerName
        FROM orders o
        JOIN customers c ON c.customerNumber = o.customerNumber
        ORDER BY o.orderDate DESC
        LIMIT 10
        """
    )

    return render_template(
        "index.html",
        stats=stats,
        top_customers=top_customers,
        recent_orders=recent_orders,
    )


@app.route("/customers")
def customers():
    search = request.args.get("q", "").strip()

    base_query = """
        SELECT
            customerNumber,
            customerName,
            contactLastName,
            contactFirstName,
            country,
            creditLimit
        FROM customers
    """

    params: tuple[str, ...] = ()
    if search:
        base_query += """
            WHERE customerName LIKE %s
            OR contactFirstName LIKE %s
            OR contactLastName LIKE %s
            OR country LIKE %s
        """
        term = f"%{search}%"
        params = (term, term, term, term)

    base_query += " ORDER BY customerName LIMIT 100"

    rows = fetch_all(base_query, params)
    return render_template("customers.html", customers=rows, search=search)


@app.route("/search")
def search_orders():
    where_clause, params, filters = _build_common_filters()

    rows = fetch_all(
        f"""
        SELECT
            o.orderNumber,
            o.orderDate,
            o.status,
            c.customerName,
            COUNT(DISTINCT od.productCode) AS itemCount,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS orderValue
        FROM orders o
        JOIN customers c ON c.customerNumber = o.customerNumber
        JOIN orderdetails od ON od.orderNumber = o.orderNumber
        JOIN products p ON p.productCode = od.productCode
        {where_clause}
        GROUP BY o.orderNumber, o.orderDate, o.status, c.customerName
        ORDER BY o.orderDate DESC
        LIMIT 200
        """,
        tuple(params),
    )

    statuses = fetch_all("SELECT DISTINCT status FROM orders ORDER BY status")
    return render_template(
        "search.html",
        rows=rows,
        filters=filters,
        statuses=[item["status"] for item in statuses],
    )


@app.route("/analytics")
def analytics():
    where_clause, params, filters = _build_common_filters()

    customer_stats = fetch_all(
        f"""
        SELECT
            c.customerName,
            COUNT(DISTINCT o.orderNumber) AS totalOrders,
            SUM(od.quantityOrdered) AS totalUnits,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS revenue
        FROM orders o
        JOIN customers c ON c.customerNumber = o.customerNumber
        JOIN orderdetails od ON od.orderNumber = o.orderNumber
        JOIN products p ON p.productCode = od.productCode
        {where_clause}
        GROUP BY c.customerNumber, c.customerName
        ORDER BY revenue DESC
        LIMIT 10
        """,
        tuple(params),
    )

    time_pivot = fetch_all(
        f"""
        SELECT
            DATE_FORMAT(o.orderDate, '%Y-%m') AS period,
            ROUND(SUM(CASE WHEN o.status = 'Shipped' THEN od.quantityOrdered * od.priceEach ELSE 0 END), 2) AS shippedRevenue,
            ROUND(SUM(CASE WHEN o.status = 'Resolved' THEN od.quantityOrdered * od.priceEach ELSE 0 END), 2) AS resolvedRevenue,
            ROUND(SUM(CASE WHEN o.status = 'Cancelled' THEN od.quantityOrdered * od.priceEach ELSE 0 END), 2) AS cancelledRevenue,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS totalRevenue
        FROM orders o
        JOIN customers c ON c.customerNumber = o.customerNumber
        JOIN orderdetails od ON od.orderNumber = o.orderNumber
        JOIN products p ON p.productCode = od.productCode
        {where_clause}
        GROUP BY DATE_FORMAT(o.orderDate, '%Y-%m')
        ORDER BY period
        """,
        tuple(params),
    )

    product_stats = fetch_all(
        f"""
        SELECT
            p.productName,
            SUM(od.quantityOrdered) AS totalUnits,
            ROUND(SUM(od.quantityOrdered * od.priceEach), 2) AS revenue
        FROM orders o
        JOIN customers c ON c.customerNumber = o.customerNumber
        JOIN orderdetails od ON od.orderNumber = o.orderNumber
        JOIN products p ON p.productCode = od.productCode
        {where_clause}
        GROUP BY p.productCode, p.productName
        ORDER BY revenue DESC
        LIMIT 10
        """,
        tuple(params),
    )

    statuses = fetch_all("SELECT DISTINCT status FROM orders ORDER BY status")

    chart_data = {
        "customer_labels": [row["customerName"] for row in customer_stats],
        "customer_revenue": [float(row["revenue"] or 0) for row in customer_stats],
        "time_labels": [row["period"] for row in time_pivot],
        "time_total": [float(row["totalRevenue"] or 0) for row in time_pivot],
        "product_labels": [row["productName"] for row in product_stats],
        "product_units": [int(row["totalUnits"] or 0) for row in product_stats],
    }

    return render_template(
        "analytics.html",
        filters=filters,
        statuses=[item["status"] for item in statuses],
        customer_stats=customer_stats,
        time_pivot=time_pivot,
        product_stats=product_stats,
        chart_data=chart_data,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )


@app.route("/orders/<int:order_number>")
def order_detail(order_number: int):
    order = fetch_one(
        """
        SELECT
            o.orderNumber,
            o.orderDate,
            o.requiredDate,
            o.shippedDate,
            o.status,
            o.comments,
            c.customerName
        FROM orders o
        JOIN customers c ON c.customerNumber = o.customerNumber
        WHERE o.orderNumber = %s
        """,
        (order_number,),
    )

    if order is None:
        abort(404)

    line_items = fetch_all(
        """
        SELECT
            od.productCode,
            p.productName,
            od.quantityOrdered,
            od.priceEach,
            ROUND(od.quantityOrdered * od.priceEach, 2) AS lineTotal
        FROM orderdetails od
        JOIN products p ON p.productCode = od.productCode
        WHERE od.orderNumber = %s
        ORDER BY p.productName
        """,
        (order_number,),
    )

    order_total = round(sum(item["lineTotal"] for item in line_items), 2)

    return render_template(
        "order_detail.html",
        order=order,
        line_items=line_items,
        order_total=order_total,
    )


@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(
        debug=os.getenv("FLASK_DEBUG", "true").lower() == "true",
        port=int(os.getenv("PORT", "5000")),
    )
