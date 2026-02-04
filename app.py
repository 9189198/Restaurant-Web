from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "replace-this-with-a-secure-random-secret"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///restaurant.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

db = SQLAlchemy(app)

# -------------------- MODELS --------------------
class MenuItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(200), nullable=True)
    image = db.Column(db.String(300), nullable=True)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    table = db.Column(db.String(50), nullable=True)
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending | paid | completed

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    menu_item_id = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

class Table(db.Model):
    number = db.Column(db.String(10), primary_key=True)
    seats = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='available')  # available | reserved | occupied

with app.app_context():
    db.create_all()
    default_tables = [
        ('T-01', 2), ('T-02', 2), ('T-03', 4), ('T-04', 4),
        ('T-05', 4), ('T-06', 6), ('T-07', 6)
    ]
    for num, seats in default_tables:
        if not Table.query.get(num):
            db.session.add(Table(number=num, seats=seats, status='available'))
    db.session.commit()

# -------------------- SESSION CART --------------------
def _get_session_cart():
    cart = session.get('cart')
    if cart is None:
        cart = []
        session['cart'] = cart
    return cart

def _save_session_cart(cart):
    session['cart'] = cart
    session.modified = True

# -------------------- ROUTES --------------------
@app.route('/')
def home():
    return render_template('index.html')

# ---------------- MANAGER ----------------
@app.route('/manager', methods=['GET', 'POST'])
def manager():
    if request.method == 'POST':
        name = request.form['name']
        price = float(request.form['price'])
        category = request.form['category']
        description = request.form.get('description', '')

        file = request.files.get('image')
        if file and file.filename != '':
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            image_path = f'uploads/{filename}'
        else:
            image_path = None

        new_item = MenuItem(name=name, price=price, category=category, description=description, image=image_path)
        db.session.add(new_item)
        db.session.commit()
        return redirect(url_for('manager'))

    items = MenuItem.query.all()
    return render_template('manager.html', items=items)

@app.route('/edit/<int:item_id>', methods=['GET', 'POST'])
def edit_item(item_id):
    item = MenuItem.query.get_or_404(item_id)
    if request.method == 'POST':
        item.name = request.form['name']
        item.price = float(request.form['price'])
        item.category = request.form['category']
        item.description = request.form.get('description', '')
        file = request.files.get('image')
        if file and file.filename != '':
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            item.image = f'uploads/{filename}'
        db.session.commit()
        return redirect(url_for('manager'))
    return render_template('edit_item.html', item=item)

@app.route('/delete/<int:item_id>', methods=['POST'])
def delete_item(item_id):
    item = MenuItem.query.get_or_404(item_id)
    db.session.delete(item)
    db.session.commit()
    return redirect(url_for('manager'))

# ---------------- CUSTOMER ----------------
@app.route('/customer')
def customer():
    items = MenuItem.query.all()
    return render_template('customer.html', items=items)

# ---------------- WAITER ----------------
@app.route('/waiter')
def waiter():
    items = MenuItem.query.all()
    return render_template('waiter.html', items=items)

# ---------------- ORDERS PAGE ----------------
@app.route('/orders')
def orders():
    items = MenuItem.query.all()
    add = request.args.get("add")
    qty = int(request.args.get("qty", 1))

    cart = _get_session_cart()
    if add:
        item = MenuItem.query.get(int(add))
        if item:
            for c in cart:
                if c['id'] == item.id:
                    c['quantity'] += qty
                    break
            else:
                cart.append({
                    'id': item.id,
                    'name': item.name,
                    'price': item.price,
                    'quantity': qty,
                    'image': item.image
                })
        _save_session_cart(cart)

    return render_template('orders.html', items=items)

# ---------------- TABLE ----------------
@app.route('/table')
def table():
    return render_template('table.html')

# ---------------- CASHIER ----------------
@app.route('/cashier')
def cashier():
    return render_template('cashier.html')

# ---------------- CHEF ----------------
@app.route('/chef')
def chef():
    return render_template('chef.html')

# -------------------- API ENDPOINTS --------------------
@app.route('/api/cart', methods=['GET'])
def api_get_cart():
    cart = _get_session_cart()
    return jsonify(cart=cart)

@app.route('/api/add_to_cart', methods=['POST'])
def api_add_to_cart():
    data = request.get_json()
    item_id = data.get('id')
    qty = int(data.get('qty', 1))
    item = MenuItem.query.get(item_id)
    if not item:
        return jsonify(success=False), 404
    cart = _get_session_cart()
    for c in cart:
        if c['id'] == item.id:
            c['quantity'] += qty
            break
    else:
        cart.append({
            'id': item.id,
            'name': item.name,
            'price': item.price,
            'quantity': qty,
            'image': item.image
        })
    _save_session_cart(cart)
    return jsonify(success=True)

@app.route('/api/clear_cart', methods=['POST'])
def api_clear_cart():
    session['cart'] = []
    session.modified = True
    return jsonify(success=True)

# ---------------- PLACE ORDER ----------------
@app.route('/place_order', methods=['POST'])
def place_order():
    data = request.get_json()
    table_number = data.get('table')
    cart = session.get('cart', [])

    if not cart:
        return jsonify(success=False, message='Cart is empty'), 400

    total = sum(item['price'] * item['quantity'] for item in cart)

    order = Order(table=table_number, total=total)
    db.session.add(order)
    db.session.commit()

    for item in cart:
        db.session.add(OrderItem(
            order_id=order.id,
            menu_item_id=item['id'],
            name=item['name'],
            price=item['price'],
            quantity=item['quantity']
        ))

    # Automatically mark the selected table as reserved
    table = Table.query.get(table_number)
    if table and table.status == 'available':
        table.status = 'reserved'

    db.session.commit()

    # Clear cart
    session['cart'] = []
    session.modified = True

    return jsonify(success=True, message='Order sent to cashier', order_id=order.id)

@app.route('/api/orders', methods=['GET'])
def api_orders():
    orders = Order.query.order_by(Order.created_at.desc()).limit(50).all()
    out = []
    for o in orders:
        items = OrderItem.query.filter_by(order_id=o.id).all()
        out.append({
            'id': o.id,
            'created_at': o.created_at.isoformat(),
            'table': o.table,
            'total': o.total,
            'status': o.status,
            'items': [{'name': i.name, 'price': i.price, 'qty': i.quantity} for i in items]
        })
    return jsonify(out)

@app.route('/api/tables', methods=['GET'])
def api_tables():
    all_tables = Table.query.order_by(Table.number).all()
    tables = [{'number': t.number, 'seats': t.seats, 'status': t.status} for t in all_tables]
    return jsonify(tables)

@app.route('/api/update_table_status', methods=['POST'])
def api_update_table_status():
    data = request.get_json()
    table_number = data.get('table')
    new_status = data.get('status')
    table = Table.query.get(table_number)
    if not table:
        return jsonify(success=False, message="Table not found"), 404
    table.status = new_status
    db.session.commit()
    return jsonify(success=True)

# ---------------- PAY ORDER (Cashier) ----------------
@app.route('/api/pay_order', methods=['POST'])
def api_pay_order():
    data = request.get_json()
    order = Order.query.get(data['order_id'])
    if not order:
        return jsonify(success=False), 404

    # Change status to 'paid' (chef will process next)
    order.status = 'paid'

    # Automatically mark table as occupied if previously reserved
    table = Table.query.get(order.table)
    if table and table.status == 'reserved':
        table.status = 'occupied'

    db.session.commit()
    return jsonify(success=True)

# ---------------- CHEF COMPLETE ORDER ----------------
@app.route('/api/chef_complete_order', methods=['POST'])
def api_chef_complete_order():
    data = request.get_json()
    order = Order.query.get(data['order_id'])
    if not order:
        return jsonify(success=False, message="Order not found"), 404

    # 🔒 BLOCK CHEF IF NOT PAID
    if order.status != 'paid':
        return jsonify(
            success=False,
            message="Order has not been paid yet"
        ), 403

    order.status = 'completed'
    db.session.commit()
    return jsonify(success=True)

if __name__ == "__main__":
    app.run(debug=True)
