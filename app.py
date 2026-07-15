import os
from flask import Flask, render_template, redirect, url_for, request, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, MenuItem, Order, OrderItem

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-super-secret-key-12345'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///food_ordering.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

with app.app_context():
    db.create_all()
    # Create default admin if not exists
    admin_exists = User.query.filter_by(role='admin').first()
    if not admin_exists:
        hashed_pw = generate_password_hash('admin123', method='pbkdf2:sha256')
        admin = User(username='admin', email='admin@food.com', password=hashed_pw, role='admin')
        db.session.add(admin)
        db.session.commit()

@app.route('/')
def index():
    items = MenuItem.query.filter_by(is_available=True).all()
    return render_template('index.html', items=items)

@app.route('/add_to_cart/<int:item_id>', methods=['POST'])
def add_to_cart(item_id):
    if 'cart' not in session:
        session['cart'] = {}
    cart = session['cart']
    item_id_str = str(item_id)
    if item_id_str in cart:
        cart[item_id_str] += 1
    else:
        cart[item_id_str] = 1
    session['cart'] = cart
    flash('Item added to cart!', 'success')
    return redirect(url_for('index'))

@app.route('/cart')
def view_cart():
    cart = session.get('cart', {})
    cart_items = []
    total_price = 0
    for item_id, quantity in cart.items():
        item = MenuItem.query.get(int(item_id))
        if item:
            subtotal = item.price * quantity
            total_price += subtotal
            cart_items.append({
                'item': item,
                'quantity': quantity,
                'subtotal': subtotal
            })
    return render_template('cart.html', cart_items=cart_items, total_price=total_price)

@app.route('/checkout', methods=['POST'])
@login_required
def checkout():
    cart = session.get('cart', {})
    if not cart:
        flash('Your cart is empty!', 'warning')
        return redirect(url_for('index'))
    
    total_price = 0
    order_details = []
    for item_id, quantity in cart.items():
        item = MenuItem.query.get(int(item_id))
        if item:
            total_price += item.price * quantity
            order_details.append((item, quantity))
            
    new_order = Order(user_id=current_user.id, total_price=total_price, status='Pending')
    db.session.add(new_order)
    db.session.flush()
    
    for item, quantity in order_details:
        order_item = OrderItem(
            order_id=new_order.id,
            menu_item_id=item.id,
            quantity=quantity,
            price_at_purchase=item.price
        )
        db.session.add(order_item)
        
    db.session.commit()
    session.pop('cart', None)
    flash('Order placed successfully!', 'success')
    return redirect(url_for('order_history'))

@app.route('/orders')
@login_required
def order_history():
    user_orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('orders.html', orders=user_orders)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('Logged in successfully!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid credentials!', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out.', 'info')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)