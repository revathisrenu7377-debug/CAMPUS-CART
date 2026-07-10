from flask import Flask, render_template, request, redirect, session, url_for, send_from_directory
import sqlite3
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'campuscartv2'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def get_db():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        department TEXT,
        year TEXT,
        bio TEXT,
        profile_pic TEXT,
        college_id TEXT,
        is_verified INTEGER DEFAULT 0,
        university TEXT DEFAULT 'Garden City University',
        karma INTEGER DEFAULT 0,
        rating REAL DEFAULT 0,
        rating_count INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS listings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        type TEXT NOT NULL,
        category TEXT,
        condition TEXT,
        image TEXT,
        urgent INTEGER DEFAULT 0,
        is_free INTEGER DEFAULT 0,
        status TEXT DEFAULT 'active',
        user_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        expires_at TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        budget REAL,
        location TEXT,
        type TEXT,
        urgent INTEGER DEFAULT 0,
        status TEXT DEFAULT 'open',
        user_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender_id INTEGER NOT NULL,
        receiver_id INTEGER NOT NULL,
        listing_id INTEGER,
        message TEXT NOT NULL,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sender_id) REFERENCES users(id),
        FOREIGN KEY (receiver_id) REFERENCES users(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS wishlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        listing_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (listing_id) REFERENCES listings(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS ratings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rater_id INTEGER NOT NULL,
        rated_id INTEGER NOT NULL,
        listing_id INTEGER NOT NULL,
        stars INTEGER NOT NULL,
        review TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (rater_id) REFERENCES users(id),
        FOREIGN KEY (rated_id) REFERENCES users(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS offers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        listing_id INTEGER NOT NULL,
        buyer_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (listing_id) REFERENCES listings(id),
        FOREIGN KEY (buyer_id) REFERENCES users(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS notify_me (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        listing_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (listing_id) REFERENCES listings(id)
    )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS shoutouts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        from_user_id INTEGER NOT NULL,
        to_user_id INTEGER NOT NULL,
        message TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (from_user_id) REFERENCES users(id),
        FOREIGN KEY (to_user_id) REFERENCES users(id)
    )''')
    conn.commit()
    conn.close()

init_db()

# ── HOME ──
@app.route('/')
def landing():
    return render_template('landing.html')
@app.route('/home')
def home():
    conn = get_db()
    featured = conn.execute('''
        SELECT l.*, u.name, u.rating FROM listings l
        JOIN users u ON l.user_id = u.id
        WHERE l.status = "active"
        ORDER BY l.urgent DESC, l.created_at DESC
        LIMIT 1
    ''').fetchone()
    listings = conn.execute('''
        SELECT l.*, u.name, u.rating FROM listings l
        JOIN users u ON l.user_id = u.id
        WHERE l.status = "active"
        ORDER BY l.created_at DESC
        LIMIT 8
    ''').fetchall()
    conn.close()
    return render_template('home.html', featured=featured, listings=listings)

# ── REGISTER ──
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        bio = request.form.get('bio', '')
        department = request.form['department']
        year = request.form['year']

        conn = get_db()
        try:
            college_id = None
            if 'college_id' in request.files:
                file = request.files['college_id']
                if file and allowed_file(file.filename):
                    filename = 'id_' + secure_filename(file.filename)
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    college_id = filename

            conn.execute('''INSERT INTO users
                (name, email, password, department, year, bio, college_id)
                VALUES (?,?,?,?,?,?,?)''',
                (name, email, password, department, year, bio, college_id))
            conn.commit()
            conn.close()
            return redirect('/login')
        except Exception as e:
            conn.close()
            print(f"Registration error: {e}")
            return render_template('register.html', error=f'Error: {str(e)}')
    return render_template('register.html')

# ── LOGIN ──
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db()
        user = conn.execute(
            'SELECT * FROM users WHERE email=? AND password=?',
            (email, password)).fetchone()
        conn.close()
        if user:
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_karma'] = user['karma']
            return redirect('/home')
        return render_template('login.html', error='Invalid email or password!')
    return render_template('login.html')

# ── LOGOUT ──
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ── ADD LISTING ──
@app.route('/add', methods=['GET', 'POST'])
def add():
    if 'user_id' not in session:
        return redirect('/login')
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        price = request.form['price']
        type_ = request.form['type']
        category = request.form['category']
        condition = request.form['condition']
        urgent = 1 if 'urgent' in request.form else 0
        is_free = 1 if type_ == 'free' else 0
        image = None
        if 'image' in request.files:
            file = request.files['image']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image = filename
        conn = get_db()
        conn.execute('''INSERT INTO listings
            (title, description, price, type, category, condition, urgent, is_free, image, user_id)
            VALUES (?,?,?,?,?,?,?,?,?,?)''',
            (title, description, price, type_, category, condition, urgent, is_free, image, session['user_id']))
        conn.execute('UPDATE users SET karma = karma + 10 WHERE id = ?', (session['user_id'],))
        conn.commit()
        conn.close()
        return redirect('/')
    return render_template('add.html')

# ── REQUESTS ──
@app.route('/requests')
def requests_page():
    conn = get_db()
    reqs = conn.execute('''
        SELECT r.*, u.name, u.department FROM requests r
        JOIN users u ON r.user_id = u.id
        WHERE r.status = "open"
        ORDER BY r.urgent DESC, r.created_at DESC
    ''').fetchall()
    conn.close()
    return render_template('requests.html', requests=reqs)

@app.route('/requests/add', methods=['POST'])
def add_request():
    if 'user_id' not in session:
        return redirect('/login')
    title = request.form['title']
    description = request.form['description']
    budget = request.form['budget']
    location = request.form.get('location', 'Anywhere on campus')
    type_ = request.form['type']
    urgent = 1 if 'urgent' in request.form else 0
    conn = get_db()
    conn.execute('''INSERT INTO requests
        (title, description, budget, location, type, urgent, user_id)
        VALUES (?,?,?,?,?,?,?)''',
        (title, description, budget, location, type_, urgent, session['user_id']))
    conn.commit()
    conn.close()
    return redirect('/requests')

# ── CHAT ──
@app.route('/chat/<int:user_id>')
def chat(user_id):
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_db()
    other_user = conn.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
    messages = conn.execute('''
        SELECT m.*, u.name FROM messages m
        JOIN users u ON m.sender_id = u.id
        WHERE (m.sender_id=? AND m.receiver_id=?)
        OR (m.sender_id=? AND m.receiver_id=?)
        ORDER BY m.created_at ASC
    ''', (session['user_id'], user_id, user_id, session['user_id'])).fetchall()
    conn.execute('UPDATE messages SET is_read=1 WHERE receiver_id=? AND sender_id=?',
                 (session['user_id'], user_id))
    conn.commit()
    conn.close()
    return render_template('chat.html', other_user=other_user, messages=messages)

@app.route('/chat/<int:user_id>/send', methods=['POST'])
def send_message(user_id):
    if 'user_id' not in session:
        return redirect('/login')
    message = request.form['message']
    conn = get_db()
    conn.execute('INSERT INTO messages (sender_id, receiver_id, message) VALUES (?,?,?)',
                 (session['user_id'], user_id, message))
    conn.commit()
    conn.close()
    return redirect(f'/chat/{user_id}')

# ── WISHLIST ──
@app.route('/wishlist/add/<int:listing_id>')
def add_wishlist(listing_id):
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_db()
    existing = conn.execute('SELECT * FROM wishlist WHERE user_id=? AND listing_id=?',
                            (session['user_id'], listing_id)).fetchone()
    if not existing:
        conn.execute('INSERT INTO wishlist (user_id, listing_id) VALUES (?,?)',
                     (session['user_id'], listing_id))
        conn.commit()
    conn.close()
    return redirect('/')

@app.route('/wishlist')
def wishlist():
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_db()
    items = conn.execute('''
        SELECT l.*, u.name FROM wishlist w
        JOIN listings l ON w.listing_id = l.id
        JOIN users u ON l.user_id = u.id
        WHERE w.user_id=?
    ''', (session['user_id'],)).fetchall()
    conn.close()
    return render_template('wishlist.html', items=items)

# ── PROFILE ──
@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id=?', (session['user_id'],)).fetchone()
    listings = conn.execute('SELECT * FROM listings WHERE user_id=?',
                            (session['user_id'],)).fetchall()
    shoutouts = conn.execute('''
        SELECT s.*, u.name FROM shoutouts s
        JOIN users u ON s.from_user_id = u.id
        WHERE s.to_user_id=? ORDER BY s.created_at DESC LIMIT 5
    ''', (session['user_id'],)).fetchall()
    conn.close()
    return render_template('profile.html', user=user, listings=listings, shoutouts=shoutouts)

@app.route('/profile/edit', methods=['GET', 'POST'])
def edit_profile():
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id=?', (session['user_id'],)).fetchone()
    if request.method == 'POST':
        bio = request.form.get('bio', '')
        profile_pic = user['profile_pic']
        if 'profile_pic' in request.files:
            file = request.files['profile_pic']
            if file and allowed_file(file.filename):
                filename = 'pic_' + str(session['user_id']) + '_' + secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                profile_pic = filename
        conn.execute('UPDATE users SET bio=?, profile_pic=? WHERE id=?',
                     (bio, profile_pic, session['user_id']))
        conn.commit()
        conn.close()
        return redirect('/profile')
    conn.close()
    return render_template('edit_profile.html', user=user)

# ── LEADERBOARD ──
@app.route('/leaderboard')
def leaderboard():
    conn = get_db()
    users = conn.execute('''
        SELECT u.*, COUNT(l.id) as trade_count FROM users u
        LEFT JOIN listings l ON u.id = l.user_id
        GROUP BY u.id
        ORDER BY u.karma DESC LIMIT 20
    ''').fetchall()
    conn.close()
    return render_template('leaderboard.html', users=users)

# ── MAKE AN OFFER ──
@app.route('/offer/<int:listing_id>', methods=['POST'])
def make_offer(listing_id):
    if 'user_id' not in session:
        return redirect('/login')
    amount = request.form['amount']
    conn = get_db()
    conn.execute('INSERT INTO offers (listing_id, buyer_id, amount) VALUES (?,?,?)',
                 (listing_id, session['user_id'], amount))
    conn.commit()
    conn.close()
    return redirect('/')

# ── SHOUTOUT ──
@app.route('/shoutout/<int:user_id>', methods=['POST'])
def shoutout(user_id):
    if 'user_id' not in session:
        return redirect('/login')
    message = request.form['message']
    conn = get_db()
    conn.execute('INSERT INTO shoutouts (from_user_id, to_user_id, message) VALUES (?,?,?)',
                 (session['user_id'], user_id, message))
    conn.commit()
    conn.close()
    return redirect(f'/profile/{user_id}')

# ── SEARCH ──
@app.route('/search')
def search():
    query = request.args.get('q', '')
    category = request.args.get('category', '')
    type_ = request.args.get('type', '')
    conn = get_db()
    sql = '''SELECT l.*, u.name FROM listings l
             JOIN users u ON l.user_id = u.id
             WHERE l.status = "active"'''
    params = []
    if query:
        sql += ' AND l.title LIKE ?'
        params.append(f'%{query}%')
    if category:
        sql += ' AND l.category = ?'
        params.append(category)
    if type_:
        sql += ' AND l.type = ?'
        params.append(type_)
    sql += ' ORDER BY l.created_at DESC'
    results = conn.execute(sql, params).fetchall()
    conn.close()
    return render_template('search.html', results=results, query=query)

# ── DASHBOARD ──
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id=?', (session['user_id'],)).fetchone()
    listings = conn.execute('SELECT * FROM listings WHERE user_id=? AND status="active"',
                            (session['user_id'],)).fetchall()
    wishlist_count = conn.execute('SELECT COUNT(*) as c FROM wishlist WHERE user_id=?',
                                  (session['user_id'],)).fetchone()['c']
    messages_count = conn.execute('SELECT COUNT(*) as c FROM messages WHERE receiver_id=? AND is_read=0',
                                  (session['user_id'],)).fetchone()['c']
    conn.close()
    return render_template('dashboard.html', user=user, listings=listings,
                           wishlist_count=wishlist_count, messages_count=messages_count)

# ── SERVE UPLOADS ──
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
# ── INBOX ──
@app.route('/inbox')
def inbox():
    if 'user_id' not in session:
        return redirect('/login')
    conn = get_db()
    conversations = conn.execute('''
        SELECT
            CASE WHEN m.sender_id = ? THEN m.receiver_id ELSE m.sender_id END as other_id,
            u.name as other_name,
            m.message as last_message,
            m.created_at as last_time,
            SUM(CASE WHEN m.receiver_id = ? AND m.is_read = 0 THEN 1 ELSE 0 END) as unread
        FROM messages m
        JOIN users u ON u.id = CASE WHEN m.sender_id = ? THEN m.receiver_id ELSE m.sender_id END
        WHERE m.sender_id = ? OR m.receiver_id = ?
        GROUP BY other_id
        ORDER BY m.created_at DESC
    ''', (session['user_id'], session['user_id'], session['user_id'],
          session['user_id'], session['user_id'])).fetchall()
    conn.close()
    return render_template('inbox.html', conversations=conversations)
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')