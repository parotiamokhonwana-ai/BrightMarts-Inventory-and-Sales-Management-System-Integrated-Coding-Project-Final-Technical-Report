from flask import Flask, render_template, request, redirect, session
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'brightmarts-secret'

# - PRODUCTS - 
products = [
    {"id": 1, "name": "Bread", "price": 18.99, "qty": 20, "reorder": 10},
    {"id": 2, "name": "Maize Meal 5kg", "price": 55.00, "qty": 3, "reorder": 10},
    {"id": 3, "name": "Cooking Oil 2L", "price": 77.99, "qty": 15, "reorder": 10},
    {"id": 4, "name": "Milk 2L", "price": 32.00, "qty": 10, "reorder": 10},
    {"id": 5, "name": "Potatoes 3kg", "price": 69.99, "qty": 8, "reorder": 10},
]
sales = [] 
suppliers = [
    {"name": "Fruit and Vege Wholesalers", "phone": "012 345 7879"},
    {"name": "Bulk Suppliers SA", "phone": "012 432 6545"},
]

def get_db():
    conn = sqlite3.connect('brightmarts.db')
    conn.row_factory = sqlite3.Row
    return conn

# --- DATABASE TABLES ---
conn = get_db()
conn.execute('''CREATE TABLE IF NOT EXISTS sales
    (id INTEGER PRIMARY KEY, product_name TEXT, quantity INTEGER, total REAL, sold_by TEXT, date TEXT)''')
conn.execute('''CREATE TABLE IF NOT EXISTS users
    (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT)''')

# Default logins - created only first time
users = {
    'sales1': {'password': 'Sales10@', 'role': 'sales'},
    'manager1': {'password': 'Manager10@', 'role': 'manager'},
    'owner1': {'password': 'Owner10@', 'role': 'owner'}
} 
for u, info in users.items():
    try:
        conn.execute("INSERT INTO users (username, password, role) VALUES (?,?,?)",
                     (u, generate_password_hash(info['password']), info['role']))
    except:
        pass
conn.commit()
conn.close()


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# --- HOME ---
@app.route('/')
def index():
    if 'user' not in session:
        return redirect('/login')
    low = [p for p in products if p['qty'] <= 10]
    return render_template('index.html', 
products=products, suppliers=suppliers, low=low, 
role=session.get('role'), user=session.get('user'))

# --- LOGIN / LOGOUT ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=?", (request.form['username'],)).fetchone()
        conn.close()
        if user and check_password_hash(user['password'], request.form['password']):
            session['user'] = user['username']
            session['role'] = user['role']
            return redirect('/')
        return "Wrong username or password. <a href='/login'>Try again</a>"
    return render_template('login.html')

# --- PRODUCTS - ONLY Owner + Manager ---
@app.route('/add', methods=['GET', 'POST'])
def add():
    if session.get('role') not in ['owner', 'manager']:
        return "Sorry, only Owner and Manager can add products. <a href='/'>Back</a>"
    if request.method == 'POST':
        new_id = max([p['id'] for p in products]) + 1 if products else 1
        products.append({
            "id": new_id,
            "name": request.form['name'],
            "price": float(request.form['price']),
            "qty": int(request.form['qty'
            '']),
            "reorder": 10
        })
        return redirect('/')
    return render_template('add.html')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit(id):
    if session.get('role') not in ['owner', 'manager']:
        return "Sorry, only Owner and Manager can edit products. <a href='/'>Back</a>"
    product = next((p for p in products if p['id'] == id), None)
    if request.method == 'POST':
        product['name'] = request.form['name']
        product['price'] = float(request.form['price'])
        product['qty'] = int(request.form['qty'])
        return redirect('/')
    return render_template('edit.html', product=product)

@app.route('/delete_product/<int:product_id>', methods=['POST'])
def delete_product(product_id):
    global products
    if session.get('role') not in ('manager', 'owner'):
        return redirect('/')
    products = [p for p in products if p['id'] != product_id]
    return redirect('/')

# --- SALES - Sales Staff CAN create + edit sales ---
@app.route('/sales')
def view_sales():
    if 'user' not in session:
        return redirect('/login')
    conn = get_db()
    sales = conn.execute("SELECT * FROM sales").fetchall()
    conn.close()
    return render_template('sales.html', sales=sales, role=session.get('role'))

@app.route('/add_sale', methods=['GET', 'POST'])
def add_sale():
    if session.get('role') not in ['owner', 'manager', 'sales']:
        return redirect('/login')
    if request.method == 'POST':
        pid = int(request.form['product_id'])
        qty = int(request.form['qty'])
        product = next((p for p in products if p['id'] == pid), None)
        total = product['price'] * qty
        conn = get_db()
        conn.execute("INSERT INTO sales (product_name, quantity, total, sold_by, date) VALUES (?,?,?,?, date('now'))",
                     (product['name'], qty, total, session.get('user')))
        conn.commit()
        conn.close()
        product['qty'] = product['qty'] - qty
        return redirect('/sales')
    return render_template('add_sale.html', products=products)

@app.route('/edit_sale/<int:id>', methods=['GET', 'POST'])
def edit_sale(id):
    if session.get('role') not in ['owner', 'manager', 'sales']:
        return redirect('/login')
    conn = get_db()
    sale = conn.execute("SELECT * FROM sales WHERE id=?", (id,)).fetchone()
    if request.method == 'POST':
        conn.execute("UPDATE sales SET quantity=?, total=? WHERE id=?",
                     (request.form['qty'], request.form['total'], id))
        conn.commit()
        conn.close()
        return redirect('/sales')
    conn.close()
    return render_template('edit_sale.html', sale=sale)

@app.route('/reports')
def reports():
    if 'user' not in session:
        return redirect('/login')
    
    total_value = sum(p['price'] * p['qty'] for p in products)
    total_items = sum(p['qty'] for p in products)
    low_stock = [p for p in products if p['qty'] <= 10]
    
    return render_template('reports.html', 
                           total_value=total_value, 
                           total_items=total_items, 
                           low_stock=low_stock, 
                           products=products)

@app.route('/sell/<int:id>')
def sell(id):
    for p in products:
        if p['id'] == id:
            if p['qty'] > 0:
                p['qty'] -= 1
                sales.append({'name': p['name'], 'price': p['price']})
            break
    return redirect('/')

@app.route('/sell_selected', methods=['POST'])
def sell_selected():
    if session.get('role') not in ['sales', 'owner']:
        return "Only Sales Staff and Owner can sell!"

    selected_ids = request.form.getlist('selected')
    receipt_items = []
    total_to_pay = 0

    for id_str in selected_ids:
        id = int(id_str)
        qty_wanted = int(request.form.get(f'qty_{id}', 1))
        for p in products:
            if p['id'] == id:
                if p['qty'] >= qty_wanted:
                    p['qty'] -= qty_wanted
                    # Add each one to sales history
                    for i in range(qty_wanted):
                        sales.append({'name': p['name'], 'price': p['price']})
                    # Add to receipt
                    line_total = p['price'] * qty_wanted
                    total_to_pay += line_total
                    receipt_items.append({
                        'name': p['name'],
                        'price': p['price'],
                        'qty': qty_wanted,
                        'line_total': line_total
                    })
                else:
                    receipt_items.append({
                        'name': p['name'],
                        'price': p['price'],
                        'qty': 0,
                        'line_total': 0,
                        'error': f"Not enough stock! Only {p['qty']} left"
                    })
                break

    # Build the receipt page
    html = "<h1>BrightMarts - Customer Receipt</h1>"
    html += "<h2 style='color:white; background-color:green; padding:10px;'>✅ SALE CONFIRMED! Sale completed successfully!</h2>"
    html += "<hr><h3>Customer is purchasing:</h3>"
    html += "<table border='1' width='100%'>"
    html += "<tr><th>Product</th><th>Price Each</th><th>Qty</th><th>Line Total</th></tr>"
    for item in receipt_items:
        if 'error' in item:
            html += f"<tr><td>{item['name']}</td><td colspan='3' style='color:red;'>{item['error']}</td></tr>"
        else:
            html += f"<tr><td>{item['name']}</td><td>R{item['price']:.2f}</td><td>{item['qty']}</td><td>R{item['line_total']:.2f}</td></tr>"
    html += "</table>"
    html += f"<hr><h2 style='color:green;'>TOTAL AMOUNT TO BE PAID: R{total_to_pay:.2f}</h2>"
    html += "<p>Thank you for shopping at BrightMarts!</p>"
    html += "<br><a href='/'><button>Back to Dashboard - New Customer</button></a>"
    return html

@app.route('/sales_report')
def sales_report():
    if session.get('role') not in ['owner', 'manager']:
        return "Only Owner and Manager can see Sales Report!"

    total_money = sum(s['price'] for s in sales)
    total_items = len(sales)

    # Count how many of each product sold
    breakdown = {}
    for s in sales:
        name = s['name']
        if name not in breakdown:
            breakdown[name] = {'count': 0, 'money': 0}
        breakdown[name]['count'] += 1
        breakdown[name]['money'] += s['price']

    html = "<h1>BrightMarts - Sales Report</h1>"
    html += f"<h2>Total Items Sold: {total_items}</h2>"
    html += f"<h2>Total Money Made: R{total_money:.2f}</h2>"
    html += "<hr><h3>Breakdown Per Product:</h3><table border='1' width='100%'>"
    html += "<tr><th>Product</th><th>Qty Sold</th><th>Money</th></tr>"
    for name, data in breakdown.items():
        html += f"<tr><td>{name}</td><td>{data['count']}</td><td>R{data['money']:.2f}</td></tr>"
    html += "</table>"
    html += "<hr><h3>All Sales (newest last):</h3><ul>"
    for s in sales:
        html += f"<li>{s['name']} - R{s['price']:.2f}</li>"
    html += "</ul><br><a href='/'>Back to Dashboard</a>"
    return html

@app.route('/low_stock_report')
def low_stock_report():
    if session.get('role') not in ['owner', 'manager', 'inventory', 'sales']:
        return "You cannot see this report!"

    low = [p for p in products if p['qty'] <= 10]

    html = "<h1>BrightMarts - Low Stock Report</h1>"
    html += f"<h2>{len(low)} products are LOW (10 or less left)</h2>"
    html += "<table border='1' width='100%'>"
    html += "<tr><th>Product</th><th>Qty Left</th><th>Status</th></tr>"
    for p in low:
        if p['qty'] == 0:
            status = "OUT OF STOCK! Order NOW!"
        elif p['qty'] <= 2:
            status = "CRITICAL!"
        else:
            status = "Low - Reorder soon"
        html += f"<tr><td>{p['name']}</td><td>{p['qty']}</td><td>{status}</td></tr>"
    html += "</table>"
    html += "<br><a href='/'>Back to Dashboard</a>"
    return html
if __name__ == '__main__':
    app.run(debug=True)