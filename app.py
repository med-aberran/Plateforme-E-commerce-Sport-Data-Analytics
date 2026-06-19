"""
ABR_STORE — Plateforme E-commerce Sport + Data Analytics
Backend Flask avec sqlite3 natif (prod: remplacer par psycopg2)
"""

from flask import (Flask, render_template, request, redirect,
                   url_for, session, jsonify, flash, g)
import sqlite3, hashlib, os, re
from datetime import datetime, timedelta
from functools import wraps

app = Flask(__name__)
app.secret_key = 'abr_store_secret_2026'
DB_PATH = os.path.join(os.path.dirname(__file__), 'abr_store.db')

# ─────────────────────────────────────────────
# DB HELPERS
# ─────────────────────────────────────────────

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db: db.close()

def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rv = cur.fetchall()
    return (rv[0] if rv else None) if one else rv

def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

# ─────────────────────────────────────────────
# DECORATORS
# ─────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*a, **kw)
    return dec

def admin_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if not session.get('is_admin'):
            flash('Accès réservé aux administrateurs.', 'danger')
            return redirect(url_for('index'))
        return f(*a, **kw)
    return dec

def cart_count():
    return sum(session.get('cart', {}).values())

# ─────────────────────────────────────────────
# PUBLIC ROUTES
# ─────────────────────────────────────────────

@app.route('/')
def index():
    products   = query("SELECT p.*,c.name cat_name,c.icon cat_icon FROM products p LEFT JOIN categories c ON c.id=p.category_id WHERE p.is_active=1 ORDER BY p.created_at DESC LIMIT 8")
    categories = query("SELECT * FROM categories")
    return render_template('index.html', products=products, categories=categories, cart_count=cart_count())

@app.route('/products')
def products():
    q          = request.args.get('q','')
    cat_id     = request.args.get('category', type=int)
    sort       = request.args.get('sort','newest')
    min_p      = request.args.get('min_price', type=float)
    max_p      = request.args.get('max_price', type=float)

    sql  = "SELECT p.*,c.name cat_name,c.icon cat_icon FROM products p LEFT JOIN categories c ON c.id=p.category_id WHERE p.is_active=1"
    args = []
    if q:     sql += " AND p.name LIKE ?";     args.append(f'%{q}%')
    if cat_id: sql += " AND p.category_id=?";  args.append(cat_id)
    if min_p:  sql += " AND p.price>=?";        args.append(min_p)
    if max_p:  sql += " AND p.price<=?";        args.append(max_p)
    sql += {"price_asc":" ORDER BY p.price ASC","price_desc":" ORDER BY p.price DESC"}.get(sort," ORDER BY p.created_at DESC")

    prods      = query(sql, args)
    categories = query("SELECT * FROM categories")
    return render_template('products.html', products=prods, categories=categories,
                           cart_count=cart_count(), query=q, selected_cat=cat_id)

@app.route('/product/<int:pid>')
def product_detail(pid):
    p = query("SELECT p.*,c.name cat_name,c.icon cat_icon,c.id cat_id FROM products p LEFT JOIN categories c ON c.id=p.category_id WHERE p.id=?", [pid], one=True)
    if not p: return redirect(url_for('products'))
    related = query("SELECT p.*,c.name cat_name,c.icon cat_icon FROM products p LEFT JOIN categories c ON c.id=p.category_id WHERE p.category_id=? AND p.id!=? AND p.is_active=1 LIMIT 4", [p['category_id'], pid])
    return render_template('product_detail.html', product=p, related=related, cart_count=cart_count())

# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        user = query("SELECT * FROM users WHERE email=?", [request.form['email']], one=True)
        if user and user['password_hash'] == hash_pw(request.form['password']):
            session.update(user_id=user['id'], username=user['username'], is_admin=bool(user['is_admin']))
            flash(f"Bienvenue, {user['username']} !", 'success')
            return redirect(url_for('admin_dashboard') if user['is_admin'] else url_for('index'))
        flash('Email ou mot de passe incorrect.', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        if query("SELECT id FROM users WHERE email=?", [request.form['email']], one=True):
            flash('Cet email est déjà utilisé.', 'danger')
            return render_template('register.html')
        execute("INSERT INTO users(username,email,password_hash) VALUES(?,?,?)",
                [request.form['username'], request.form['email'], hash_pw(request.form['password'])])
        flash('Compte créé ! Connectez-vous.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Déconnexion réussie.', 'info')
    return redirect(url_for('index'))

# ─────────────────────────────────────────────
# CART
# ─────────────────────────────────────────────

@app.route('/cart')
def cart():
    items, total = [], 0
    for pid, qty in session.get('cart', {}).items():
        p = query("SELECT * FROM products WHERE id=?", [int(pid)], one=True)
        if p:
            sub = p['price'] * qty
            items.append({'product': p, 'quantity': qty, 'subtotal': sub})
            total += sub
    return render_template('cart.html', items=items, total=total, cart_count=cart_count())

@app.route('/cart/add/<int:pid>', methods=['POST'])
def add_to_cart(pid):
    qty  = int(request.form.get('quantity', 1))
    cart = session.get('cart', {})
    cart[str(pid)] = cart.get(str(pid), 0) + qty
    session['cart'] = cart
    flash('Produit ajouté au panier !', 'success')
    return redirect(request.referrer or url_for('products'))

@app.route('/cart/remove/<int:pid>')
def remove_from_cart(pid):
    cart = session.get('cart', {})
    cart.pop(str(pid), None)
    session['cart'] = cart
    return redirect(url_for('cart'))

@app.route('/cart/update', methods=['POST'])
def update_cart():
    pid  = request.form.get('product_id')
    qty  = int(request.form.get('quantity', 1))
    cart = session.get('cart', {})
    if qty <= 0: cart.pop(str(pid), None)
    else:        cart[str(pid)] = qty
    session['cart'] = cart
    return redirect(url_for('cart'))

# ─────────────────────────────────────────────
# ORDERS
# ─────────────────────────────────────────────

@app.route('/checkout', methods=['GET','POST'])
@login_required
def checkout():
    cart = session.get('cart', {})
    if not cart: return redirect(url_for('cart'))
    if request.method == 'POST':
        total = 0
        oid   = execute("INSERT INTO orders(user_id,total_amount,status,created_at) VALUES(?,?,?,?)",
                        [session['user_id'], 0, 'confirmed', datetime.utcnow().isoformat()])
        for pid, qty in cart.items():
            p = query("SELECT * FROM products WHERE id=?", [int(pid)], one=True)
            if p:
                execute("INSERT INTO order_items(order_id,product_id,quantity,price) VALUES(?,?,?,?)",
                        [oid, p['id'], qty, p['price']])
                total += p['price'] * qty
                execute("UPDATE products SET stock=MAX(0,stock-?) WHERE id=?", [qty, p['id']])
        execute("UPDATE orders SET total_amount=? WHERE id=?", [total, oid])
        session['cart'] = {}
        flash(f'Commande #{oid} confirmée ! Merci.', 'success')
        return redirect(url_for('order_confirmation', oid=oid))
    items, total = [], 0
    for pid, qty in cart.items():
        p = query("SELECT * FROM products WHERE id=?", [int(pid)], one=True)
        if p:
            items.append({'product': p, 'quantity': qty, 'subtotal': p['price']*qty})
            total += p['price'] * qty
    return render_template('checkout.html', items=items, total=total, cart_count=cart_count())

@app.route('/order/<int:oid>')
@login_required
def order_confirmation(oid):
    order = query("SELECT * FROM orders WHERE id=?", [oid], one=True)
    items = query("SELECT oi.*,p.name p_name,p.image_url FROM order_items oi JOIN products p ON p.id=oi.product_id WHERE oi.order_id=?", [oid])
    return render_template('order_confirmation.html', order=dict(order), items=[dict(i) for i in items], cart_count=0)

@app.route('/my-orders')
@login_required
def my_orders():
    orders = query("SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC", [session['user_id']])
    orders_full = []
    for o in orders:
        itms = query("SELECT oi.*,p.name p_name,p.image_url FROM order_items oi JOIN products p ON p.id=oi.product_id WHERE oi.order_id=?", [o['id']])
        orders_full.append({'order': dict(o), 'order_items': [dict(i) for i in itms]})
    return render_template('my_orders.html', orders_full=orders_full, cart_count=cart_count())

# ─────────────────────────────────────────────
# ADMIN
# ─────────────────────────────────────────────

@app.route('/admin')
@admin_required
def admin_dashboard():
    from analytics.analyzer import generate_dashboard_stats
    stats = generate_dashboard_stats()
    return render_template('admin/dashboard.html', stats=stats)

@app.route('/admin/products')
@admin_required
def admin_products():
    prods = query("SELECT p.*,c.name cat_name,c.icon cat_icon FROM products p LEFT JOIN categories c ON c.id=p.category_id ORDER BY p.created_at DESC")
    return render_template('admin/products.html', products=prods)

@app.route('/admin/products/add', methods=['GET','POST'])
@admin_required
def admin_add_product():
    cats = query("SELECT * FROM categories")
    if request.method == 'POST':
        f  = request.form
        img = f.get('image_url','')
        file = request.files.get('image_file')
        if file and file.filename:
            from werkzeug.utils import secure_filename
            fname = secure_filename(file.filename)
            os.makedirs('static/images/products', exist_ok=True)
            file.save(os.path.join('static/images/products', fname))
            img = f'/static/images/products/{fname}'
        execute("INSERT INTO products(name,description,price,stock,category_id,brand,image_url,rating,is_active,created_at) VALUES(?,?,?,?,?,?,?,4.2,1,?)",
                [f['name'], f.get('description',''), float(f['price']), int(f['stock']),
                 int(f['category_id']), f.get('brand',''), img, datetime.utcnow().isoformat()])
        flash('Produit ajouté !', 'success')
        return redirect(url_for('admin_products'))
    return render_template('admin/product_form.html', categories=cats, product=None)

@app.route('/admin/products/edit/<int:pid>', methods=['GET','POST'])
@admin_required
def admin_edit_product(pid):
    product = query("SELECT * FROM products WHERE id=?", [pid], one=True)
    cats    = query("SELECT * FROM categories")
    if request.method == 'POST':
        f = request.form
        execute("UPDATE products SET name=?,description=?,price=?,stock=?,category_id=?,brand=?,image_url=? WHERE id=?",
                [f['name'], f.get('description',''), float(f['price']), int(f['stock']),
                 int(f['category_id']), f.get('brand',''), f.get('image_url', product['image_url']), pid])
        flash('Produit mis à jour !', 'success')
        return redirect(url_for('admin_products'))
    return render_template('admin/product_form.html', product=product, categories=cats)

@app.route('/admin/products/delete/<int:pid>')
@admin_required
def admin_delete_product(pid):
    execute("UPDATE products SET is_active=0 WHERE id=?", [pid])
    flash('Produit désactivé.', 'info')
    return redirect(url_for('admin_products'))

@app.route('/admin/categories')
@admin_required
def admin_categories():
    cats = query("SELECT c.*, COUNT(p.id) prod_count FROM categories c LEFT JOIN products p ON p.category_id=c.id GROUP BY c.id")
    return render_template('admin/categories.html', categories=cats)

@app.route('/admin/categories/add', methods=['POST'])
@admin_required
def admin_add_category():
    execute("INSERT INTO categories(name,description,icon) VALUES(?,?,?)",
            [request.form['name'], request.form.get('description',''), request.form.get('icon','🏃')])
    flash('Catégorie ajoutée !', 'success')
    return redirect(url_for('admin_categories'))

@app.route('/admin/orders')
@admin_required
def admin_orders():
    orders = query("SELECT o.*,u.username FROM orders o LEFT JOIN users u ON u.id=o.user_id ORDER BY o.created_at DESC")
    orders_full = []
    for o in orders:
        itms = query("SELECT oi.*,p.name p_name,p.image_url FROM order_items oi JOIN products p ON p.id=oi.product_id WHERE oi.order_id=?", [o['id']])
        orders_full.append({'order': dict(o), 'order_items': [dict(i) for i in itms]})
    return render_template('admin/orders.html', orders_full=orders_full)

@app.route('/admin/orders/update/<int:oid>', methods=['POST'])
@admin_required
def admin_update_order(oid):
    execute("UPDATE orders SET status=? WHERE id=?", [request.form['status'], oid])
    flash('Statut mis à jour.', 'success')
    return redirect(url_for('admin_orders'))

@app.route('/admin/customers')
@admin_required
def admin_customers():
    users = query("SELECT u.*, COUNT(o.id) order_count FROM users u LEFT JOIN orders o ON o.user_id=u.id WHERE u.is_admin=0 GROUP BY u.id ORDER BY u.created_at DESC")
    return render_template('admin/customers.html', users=users)

@app.route('/admin/analytics')
@admin_required
def admin_analytics():
    from analytics.analyzer import (get_sales_chart, get_revenue_chart,
        get_category_pie, get_top_products_chart, get_heatmap_chart, get_monthly_stats)
    charts = dict(sales=get_sales_chart(), revenue=get_revenue_chart(),
                  category_pie=get_category_pie(), top_products=get_top_products_chart(),
                  heatmap=get_heatmap_chart())
    monthly_stats = get_monthly_stats()
    return render_template('admin/analytics.html', charts=charts, monthly_stats=monthly_stats)

# ─────────────────────────────────────────────
# API
# ─────────────────────────────────────────────

@app.route('/api/search')
def api_search():
    q = request.args.get('q','')
    rows = query("SELECT id,name,price,image_url FROM products WHERE name LIKE ? AND is_active=1 LIMIT 6", [f'%{q}%'])
    return jsonify([dict(id=r['id'], name=r['name'], price=r['price'], image=r['image_url']) for r in rows])

@app.route('/api/cart/count')
def api_cart_count():
    return jsonify({'count': cart_count()})

# ─────────────────────────────────────────────
# INIT DATABASE
# ─────────────────────────────────────────────

def init_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA foreign_keys = ON;
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        is_admin INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS categories(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        icon TEXT DEFAULT '🏃'
    );
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        stock INTEGER DEFAULT 0,
        category_id INTEGER REFERENCES categories(id),
        image_url TEXT DEFAULT '',
        brand TEXT,
        rating REAL DEFAULT 4.0,
        is_active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id),
        total_amount REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS order_items(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER REFERENCES orders(id),
        product_id INTEGER REFERENCES products(id),
        quantity INTEGER NOT NULL,
        price REAL NOT NULL
    );
    """)
    db.commit()

    # Seed si vide
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
        db.close(); return

    import random, hashlib
    random.seed(42)

    # Admin
    db.execute("INSERT INTO users(username,email,password_hash,is_admin) VALUES(?,?,?,1)",
               ['admin','admin@abrstore.com', hashlib.sha256(b'admin123').hexdigest()])

    # Catégories
    cats = [('Football','Ballons, crampons et équipements','⚽'),
            ('Running','Chaussures et vêtements de course','🏃'),
            ('Basketball','Matériel et accessoires','🏀'),
            ('Tennis','Raquettes et équipements','🎾'),
            ('Fitness','Musculation et cardio','💪'),
            ('Natation','Maillots et accessoires','🏊'),
            ('Cyclisme','Vélos et équipements','🚴'),
            ('Randonnée','Chaussures outdoor','🥾')]
    cat_ids = []
    for name, desc, icon in cats:
        cur = db.execute("INSERT INTO categories(name,description,icon) VALUES(?,?,?)", [name,desc,icon])
        cat_ids.append(cur.lastrowid)
    db.commit()

    # Produits sport
    products = [
        ('Ballon Football Pro', 'Ballon officiel FIFA, cuir synthétique haute qualité pour tous terrains.', 4445.99, 550, cat_ids[0], 'Adidas', 'https://images.unsplash.com/photo-1614632537197-38a17061c2bd?w=400&q=80'),
        ('Crampons Elite FG', 'Semelle carbone, crampon conique, terrain naturel.', 129.99, 30, cat_ids[0], 'Nike', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400&q=80'),
        ('Maillot Football Pro', 'Tissu Dri-Fit, coupe athlétique, personnalisable.', 59.99, 60, cat_ids[0], 'Nike', 'https://images.unsplash.com/photo-1571019613454-1cb2f99b2d8b?w=400&q=80'),
        ('Chaussures Running Boost', 'Semelle Boost, amorti maximal, longues distances.', 159.99, 45, cat_ids[1], 'Adidas', 'https://images.unsplash.com/photo-1491553895911-0055eca6402d?w=400&q=80'),
        ('Short Running Dry-Fit', 'Tissu respirant, coupe ergonomique, poche zippée.', 34.99, 80, cat_ids[1], 'Nike', 'https://images.unsplash.com/photo-1506629082955-511b1aa562c8?w=400&q=80'),
        ('Montre GPS Forerunner', 'GPS intégré, fréquence cardiaque optique, étanche 50m.', 249.99, 20, cat_ids[1], 'Garmin', 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=400&q=80'),
        ('Ballon Basketball NBA', 'Taille 7, cuir composite indoor/outdoor, grip supérieur.', 79.99, 35, cat_ids[2], 'Spalding', 'https://images.unsplash.com/photo-1546519638-68e109498ffc?w=400&q=80'),
        ('Chaussures Basketball Air', 'Tige haute, amorti Air Max, soutien cheville renforcé.', 189.99, 25, cat_ids[2], 'Nike', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400&q=80'),
        ('Raquette Tennis Pro 300', 'Cadre graphite 100%, 300g, cordage Luxilon inclus.', 219.99, 20, cat_ids[3], 'Wilson', 'https://images.unsplash.com/photo-1551698618-1dfe5d97d256?w=400&q=80'),
        ('Balles Tennis x4', 'Pack 4 balles Roland Garros terre battue, homologuées ITF.', 12.99, 200, cat_ids[3], 'Babolat', 'https://images.unsplash.com/photo-1534483509719-3feaee7c30da?w=400&q=80'),
        ('Haltères Caoutchoutés 10kg', 'Paire 10kg, fonte caoutchoutée anti-chocs, grip comfort.', 54.99, 40, cat_ids[4], 'Decathlon', 'https://images.unsplash.com/photo-1571019614242-c5c5dee9f50b?w=400&q=80'),
        ('Tapis Yoga Premium 6mm', 'Épaisseur 6mm, antidérapant TPE, sangle transport.', 39.99, 60, cat_ids[4], 'Gaiam', 'https://images.unsplash.com/photo-1544367567-0f2fcb009e0b?w=400&q=80'),
        ('Corde à Sauter Speed', 'Câble acier 3mm, roulements céramique, poignées alu.', 19.99, 100, cat_ids[4], 'Rogue', 'https://images.unsplash.com/photo-1598289431512-b97b0917afb3?w=400&q=80'),
        ('Maillot Natation Arena', 'Chlororésistant, séchage rapide, coutures plates.', 49.99, 50, cat_ids[5], 'Arena', 'https://images.unsplash.com/photo-1530549387789-4c1017266635?w=400&q=80'),
        ('Lunettes Natation Pro', 'Anti-buée, UV400, joint silicone, taille universelle.', 29.99, 75, cat_ids[5], 'Speedo', 'https://images.unsplash.com/photo-1600965962361-9035dbfd1c50?w=400&q=80'),
        ('Vélo Route Carbon 105', 'Cadre full carbone, groupe Shimano 105 22v, roues alu.', 1299.99, 10, cat_ids[6], 'Trek', 'https://images.unsplash.com/photo-1558618666-fcd25c85cd64?w=400&q=80'),
        ('Casque Cyclisme Aero S3', '12 aérations, EPS+polycarbonate, visière magnétique.', 89.99, 30, cat_ids[6], 'Giro', 'https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=400&q=80'),
        ('Cuissard Cyclisme Pro', 'Peau chamois gel 3D, bretelles réglables, anti-UV.', 74.99, 25, cat_ids[6], 'Castelli', 'https://images.unsplash.com/photo-1571068316344-75bc76f77890?w=400&q=80'),
        ('Chaussures Randonnée Gore-Tex', 'Membrane Gore-Tex, semelle Vibram, tige cuir pleine fleur.', 179.99, 25, cat_ids[7], 'Salomon', 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400&q=80'),
        ('Sac Trekking 40L Airzone', 'Dos aéré Airzone, ceinture ergonomique, housse pluie.', 99.99, 35, cat_ids[7], 'Osprey', 'https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=400&q=80'),
    ]
    for name, desc, price, stock, cat_id, brand, img in products:
        rating = round(3.8 + random.random() * 1.2, 1)
        db.execute("INSERT INTO products(name,description,price,stock,category_id,brand,image_url,rating) VALUES(?,?,?,?,?,?,?,?)",
                   [name, desc, price, stock, cat_id, brand, img, rating])
    db.commit()

    # Clients démo
    user_ids = []
    for i in range(1, 8):
        cur = db.execute("INSERT INTO users(username,email,password_hash) VALUES(?,?,?)",
                         [f'client{i}', f'client{i}@demo.com', hashlib.sha256(b'demo123').hexdigest()])
        user_ids.append(cur.lastrowid)
    db.commit()

    # Commandes démo pour analytics (90 jours)
    all_products = db.execute("SELECT id,price FROM products").fetchall()
    statuses = ['confirmed','shipped','delivered','confirmed','delivered']
    for days_ago in range(90, 0, -1):
        order_date = (datetime.utcnow() - timedelta(days=days_ago)).isoformat()
        for _ in range(random.randint(1, 5)):
            uid = random.choice(user_ids)
            cur = db.execute("INSERT INTO orders(user_id,total_amount,status,created_at) VALUES(?,0,?,?)",
                             [uid, random.choice(statuses), order_date])
            oid = cur.lastrowid
            total = 0.0
            for _ in range(random.randint(1, 3)):
                prod = random.choice(all_products)
                qty  = random.randint(1, 3)
                db.execute("INSERT INTO order_items(order_id,product_id,quantity,price) VALUES(?,?,?,?)",
                           [oid, prod[0], qty, prod[1]])
                total += prod[1] * qty
            db.execute("UPDATE orders SET total_amount=? WHERE id=?", [round(total,2), oid])
    db.commit()
    db.close()
    print("✅ Base de données initialisée avec données de démonstration.")

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
