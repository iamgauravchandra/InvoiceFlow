import os
from flask import Flask, render_template, redirect, url_for, flash, request
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, Client, Invoice, InvoiceItem

app = Flask(__name__)
app.config['SECRET_KEY'] = 'invoicce_flow_super_secret_key_123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///invoiceflow.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Login failed. Check your email and password.', 'error')
            
    return render_template('auth.html')

@app.route('/register', methods=['POST'])
def register():
    name = request.form.get('name')
    email = request.form.get('email')
    password = request.form.get('password')
    
    user = User.query.filter_by(email=email).first()
    if user:
        flash('Email address already exists', 'error')
        return redirect(url_for('login'))
        
    new_user = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password, method='pbkdf2:sha256')
    )
    db.session.add(new_user)
    db.session.commit()
    
    login_user(new_user)
    return redirect(url_for('dashboard'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    invoices = Invoice.query.filter_by(user_id=current_user.id).order_by(Invoice.issue_date.desc()).limit(5).all()
    client_count = Client.query.filter_by(user_id=current_user.id).count()
    
    all_invoices = Invoice.query.filter_by(user_id=current_user.id).all()
    total_outstanding = sum(inv.total_amount for inv in all_invoices if inv.status in ['pending', 'overdue'])
    paid_this_month = sum(inv.total_amount for inv in all_invoices if inv.status == 'paid')
    
    return render_template('dashboard.html', invoices=invoices, client_count=client_count, 
                           total_outstanding=total_outstanding, paid_this_month=paid_this_month)

@app.route('/invoice/new', methods=['GET', 'POST'])
@login_required
def create_invoice():
    if request.method == 'POST':
        client_name = request.form.get('client_name')
        client_email = request.form.get('client_email')
        invoice_number = request.form.get('invoice_number')
        due_date_str = request.form.get('due_date')
        
        item_desc = request.form.get('item_desc')
        item_price = float(request.form.get('item_price', 0))
        item_qty = float(request.form.get('item_qty', 1))
        
        from datetime import datetime
        due_date = datetime.strptime(due_date_str, '%Y-%m-%d')
        
        client = Client.query.filter_by(user_id=current_user.id, name=client_name).first()
        if not client:
            client = Client(user_id=current_user.id, name=client_name, email=client_email)
            db.session.add(client)
            db.session.commit()
            
        invoice = Invoice(user_id=current_user.id, client_id=client.id, 
                          invoice_number=invoice_number, due_date=due_date, status='pending')
        db.session.add(invoice)
        db.session.commit()
        
        item = InvoiceItem(invoice_id=invoice.id, description=item_desc, quantity=item_qty, price=item_price)
        db.session.add(item)
        db.session.commit()
        
        flash('Invoice created successfully!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('create_invoice.html')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
