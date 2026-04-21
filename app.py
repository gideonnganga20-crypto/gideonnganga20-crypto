from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///pos.db'
app.config['SECRET_KEY'] = 'dev-key'
db = SQLAlchemy(app)

# Dashboard Route
@app.route('/dashboard')
def dashboard():
    query = request.args.get('q', '').strip()
    if query:
        products = Product.query.filter(Product.name.ilike(f'%{query}%') | Product.sku.ilike(f'%{query}%')).all()
    else:
        products = Product.query.all()
    return render_template('dashboard.html', products=products, query=query)
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///pos.db'
app.config['SECRET_KEY'] = 'dev-key'
db = SQLAlchemy(app)

# Product Model
class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    sku = db.Column(db.String(50), unique=True, nullable=False)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    expiry = db.Column(db.Date, nullable=True)

# Sale Model
class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    total = db.Column(db.Float, default=0)
    payment_method = db.Column(db.String(20))  # 'cash' or 'mpesa'
    amount_paid = db.Column(db.Float, nullable=True)  # Only for cash
    change = db.Column(db.Float, nullable=True)  # Only for cash
    line_items = db.relationship('LineItem', backref='sale', lazy=True)

# LineItem Model
class LineItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey('sale.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    product = db.relationship('Product')

# Product Management Routes
@app.route('/')
def index():
    products = Product.query.all()
    return render_template('index.html', products=products)

@app.route('/product/add', methods=['GET', 'POST'])
def add_product():
    if request.method == 'POST':
        name = request.form['name']
        sku = request.form['sku']
        price = float(request.form['price'])
        stock = int(request.form['stock'])
        expiry = request.form.get('expiry')
        exp_date = None
        if expiry:
            from datetime import datetime
            exp_date = datetime.strptime(expiry, '%Y-%m-%d').date()
        # Check for duplicate SKU
        if Product.query.filter_by(sku=sku).first():
            flash('SKU already exists. Please use a unique SKU.', 'danger')
            return render_template('add_product.html')
        product = Product(name=name, sku=sku, price=price, stock=stock, expiry=exp_date)
        db.session.add(product)
        db.session.commit()
        flash('Product added successfully', 'success')
        return redirect(url_for('index'))
    return render_template('add_product.html')

@app.route('/product/edit/<int:product_id>', methods=['GET', 'POST'])
def edit_product(product_id):
    product = Product.query.get_or_404(product_id)
    if request.method == 'POST':
        product.name = request.form['name']
        product.sku = request.form['sku']
        product.price = float(request.form['price'])
        product.stock = int(request.form['stock'])
        expiry = request.form.get('expiry')
        if expiry:
            from datetime import datetime
            product.expiry = datetime.strptime(expiry, '%Y-%m-%d').date()
        else:
            product.expiry = None
        db.session.commit()
        flash('Product updated successfully', 'success')
        return redirect(url_for('index'))
    return render_template('edit_product.html', product=product)

@app.route('/stock/adjust/<int:product_id>', methods=['GET', 'POST'])
def adjust_stock(product_id):
    product = Product.query.get_or_404(product_id)
    if request.method == 'POST':
        change = int(request.form['change'])
        product.stock += change
        db.session.commit()
        flash(f'Stock updated by {change} for {product.name}', 'success')
        return redirect(url_for('index'))
    return render_template('adjust_stock.html', product=product)

@app.route('/sales', methods=['GET', 'POST'])
def sales():
    products = Product.query.all()
    if request.method == 'POST':
        cart = []
        total = 0
        for p in products:
            qty_str = request.form.get(f'qty_{p.id}')
            if qty_str:
                qty = int(qty_str)
                if qty > 0:
                    if p.stock < qty:
                        flash(f"Not enough stock for {p.name}", 'danger')
                        return redirect(url_for('sales'))
                    cart.append({'product': p, 'quantity': qty, 'unit_price': p.price})
                    total += qty * p.price
        payment_method = request.form.get('payment_method')
        amount_paid = None
        change = None
        if payment_method == 'cash':
            try:
                amount_paid = float(request.form.get('amount_paid', '0'))
            except (TypeError, ValueError):
                amount_paid = 0
            if amount_paid < total:
                flash('Amount paid is less than total. Please enter a valid amount.', 'danger')
                return redirect(url_for('sales'))
            change = amount_paid - total
        if not cart:
            flash('No items selected.', 'danger')
            return redirect(url_for('sales'))
        sale = Sale(payment_method=payment_method, total=total, amount_paid=amount_paid, change=change)
        db.session.add(sale)
        db.session.flush()  # Get sale.id before adding line items
        for item in cart:
            item['product'].stock -= item['quantity']
            line_item = LineItem(sale_id=sale.id, product_id=item['product'].id, quantity=item['quantity'], unit_price=item['unit_price'])
            db.session.add(line_item)
        db.session.commit()
        flash('Sale completed!', 'success')
        return redirect(url_for('receipt', sale_id=sale.id))
    return render_template('sales.html', products=products)

@app.route('/receipt/<int:sale_id>')
def receipt(sale_id):
    sale = Sale.query.get_or_404(sale_id)
    return render_template('receipt.html', sale=sale)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
