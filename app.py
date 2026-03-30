from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sqlite3, hashlib, json, os, time, threading
from datetime import datetime, timedelta
import urllib.request

app = Flask(__name__, static_folder='static')
CORS(app, origins="*")

DB_PATH = 'tradepro.db'

# ════════════════════════════════════════════
#  DATABASE SETUP
# ════════════════════════════════════════════
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    # Accounts table
    c.execute('''CREATE TABLE IF NOT EXISTS accounts (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL,
        parent TEXT,
        capital REAL DEFAULT 1000000,
        m2m_limit REAL DEFAULT 20000,
        brokerage REAL DEFAULT 0.05,
        office TEXT DEFAULT '',
        active INTEGER DEFAULT 1,
        created_at REAL DEFAULT 0
    )''')

    # Trades table
    c.execute('''CREATE TABLE IF NOT EXISTS trades (
        id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL,
        script_id TEXT NOT NULL,
        symbol TEXT NOT NULL,
        exch TEXT DEFAULT 'NFO',
        type TEXT NOT NULL,
        qty REAL NOT NULL,
        price REAL NOT NULL,
        value REAL NOT NULL,
        brokerage REAL DEFAULT 0,
        time REAL NOT NULL,
        flagged INTEGER DEFAULT 0,
        placed_by TEXT,
        FOREIGN KEY (account_id) REFERENCES accounts(id)
    )''')

    # Watchlist table
    c.execute('''CREATE TABLE IF NOT EXISTS watchlist (
        account_id TEXT NOT NULL,
        script_id TEXT NOT NULL,
        PRIMARY KEY (account_id, script_id)
    )''')

    # Sessions table
    c.execute('''CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        account_id TEXT NOT NULL,
        created_at REAL NOT NULL,
        expires_at REAL NOT NULL
    )''')

    conn.commit()

    # Seed default accounts if empty
    existing = c.execute('SELECT COUNT(*) FROM accounts').fetchone()[0]
    if existing == 0:
        seed_accounts(c)
        conn.commit()

    conn.close()

def hash_pass(p):
    return hashlib.sha256(p.encode()).hexdigest()

def seed_accounts(c):
    accounts = [
        ('SA', 'Super Admin', 'ADMIN', 'admin123', 'superadmin', None, 50000000, 500000, 0, 'HQ'),
        ('M1', 'Mumbai Master', 'MASTER1', 'm123', 'master', 'SA', 5000000, 100000, 0.05, 'Mumbai'),
        ('M2', 'Delhi Master', 'MASTER2', 'm456', 'master', 'SA', 3000000, 60000, 0.04, 'Delhi'),
        ('SA1', 'Andheri Sub Admin', 'SUBADMIN1', 'sa123', 'subadmin', 'M1', 2000000, 30000, 0.05, 'Andheri'),
        ('SA2', 'Bandra Sub Admin', 'SUBADMIN2', 'sa456', 'subadmin', 'M1', 1500000, 25000, 0.05, 'Bandra'),
        ('SA3', 'CP Sub Admin', 'SUBADMIN3', 'sa789', 'subadmin', 'M2', 1000000, 20000, 0.04, 'CP Delhi'),
        ('T1', 'Rahul Sharma', 'TRADER1', 't123', 'sub', 'SA1', 500000, 10000, 0.05, 'Andheri'),
        ('T2', 'Priya Patel', 'TRADER2', 't456', 'sub', 'SA1', 300000, 8000, 0.05, 'Andheri'),
        ('T3', 'Amit Singh', 'TRADER3', 't789', 'sub', 'SA2', 400000, 9000, 0.05, 'Bandra'),
        ('T4', 'Sneha Gupta', 'TRADER4', 't000', 'sub', 'SA3', 250000, 6000, 0.04, 'CP Delhi'),
    ]
    for acc in accounts:
        c.execute('''INSERT OR IGNORE INTO accounts 
            (id, name, username, password, role, parent, capital, m2m_limit, brokerage, office, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
            (acc[0], acc[1], acc[2], hash_pass(acc[3]), acc[4], acc[5],
             acc[6], acc[7], acc[8], acc[9], time.time()))

# ════════════════════════════════════════════
#  AUTH HELPERS
# ════════════════════════════════════════════
def generate_token():
    import secrets
    return secrets.token_hex(32)

def get_current_user(req):
    token = req.headers.get('Authorization','').replace('Bearer ','')
    if not token:
        return None
    conn = get_db()
    session = conn.execute(
        'SELECT * FROM sessions WHERE token=? AND expires_at>?',
        (token, time.time())
    ).fetchone()
    if not session:
        conn.close()
        return None
    user = conn.execute(
        'SELECT * FROM accounts WHERE id=?',
        (session['account_id'],)
    ).fetchone()
    conn.close()
    return dict(user) if user else None

def get_descendants(conn, account_id):
    children = conn.execute(
        'SELECT * FROM accounts WHERE parent=?', (account_id,)
    ).fetchall()
    result = [dict(c) for c in children]
    for child in children:
        result += get_descendants(conn, child['id'])
    return result

def get_visible_ids(conn, user):
    if user['role'] == 'superadmin':
        all_accs = conn.execute('SELECT id FROM accounts').fetchall()
        return [a['id'] for a in all_accs]
    desc = get_descendants(conn, user['id'])
    return [user['id']] + [d['id'] for d in desc]

# ════════════════════════════════════════════
#  LIVE PRICE CACHE
# ════════════════════════════════════════════
SCRIPTS = [
    {'id':'n1','sym':'NIFTY','name':'NIFTY26MARFUT','exch':'NFO','exp':'30MAR','lot':50,'base':22512,'yahoo':'%5ENSEI'},
    {'id':'n2','sym':'BANKNIFTY','name':'BANKNIFTY26MARFUT','exch':'NFO','exp':'26MAR','lot':15,'base':48150,'yahoo':'%5ENSEBANK'},
    {'id':'n3','sym':'FINNIFTY','name':'FINNIFTY26MARFUT','exch':'NFO','exp':'25MAR','lot':40,'base':23050,'yahoo':None},
    {'id':'s1','sym':'RELIANCE','name':'RELIANCE26MARFUT','exch':'NFO','exp':'27MAR','lot':250,'base':2940,'yahoo':'RELIANCE.NS'},
    {'id':'s2','sym':'TCS','name':'TCS26MARFUT','exch':'NFO','exp':'27MAR','lot':150,'base':3808,'yahoo':'TCS.NS'},
    {'id':'s3','sym':'HDFCBANK','name':'HDFCBANK26MARFUT','exch':'NFO','exp':'27MAR','lot':550,'base':1618,'yahoo':'HDFCBANK.NS'},
    {'id':'s4','sym':'INFY','name':'INFY26MARFUT','exch':'NFO','exp':'27MAR','lot':300,'base':1541,'yahoo':'INFY.NS'},
    {'id':'s5','sym':'ICICIBANK','name':'ICICIBANK26MARFUT','exch':'NFO','exp':'27MAR','lot':700,'base':1087,'yahoo':'ICICIBANK.NS'},
    {'id':'s6','sym':'SBIN','name':'SBIN26MARFUT','exch':'NFO','exp':'27MAR','lot':1500,'base':809,'yahoo':'SBIN.NS'},
    {'id':'s7','sym':'WIPRO','name':'WIPRO26MARFUT','exch':'NFO','exp':'27MAR','lot':1500,'base':450,'yahoo':'WIPRO.NS'},
    {'id':'s8','sym':'TATAMOTORS','name':'TATAMOTORS26MARFUT','exch':'NFO','exp':'27MAR','lot':900,'base':965,'yahoo':'TATAMOTORS.NS'},
    {'id':'s9','sym':'BAJFINANCE','name':'BAJFINANCE26MARFUT','exch':'NFO','exp':'27MAR','lot':125,'base':7140,'yahoo':'BAJFINANCE.NS'},
    {'id':'s10','sym':'MARUTI','name':'MARUTI26MARFUT','exch':'NFO','exp':'27MAR','lot':25,'base':11540,'yahoo':'MARUTI.NS'},
    {'id':'s11','sym':'AXISBANK','name':'AXISBANK26MARFUT','exch':'NFO','exp':'27MAR','lot':625,'base':1130,'yahoo':'AXISBANK.NS'},
    {'id':'s12','sym':'LT','name':'LT26MARFUT','exch':'NFO','exp':'27MAR','lot':175,'base':3240,'yahoo':'LT.NS'},
]

price_cache = {s['id']: s['base'] for s in SCRIPTS}
price_cache['NIFTY'] = 22512
price_cache['SENSEX'] = 73200
last_price_update = 0

def fetch_yahoo_price(symbol):
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1m&range=1d"
        req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
            price = data['chart']['result'][0]['meta']['regularMarketPrice']
            return float(price)
    except:
        return None

def update_prices():
    global last_price_update
    while True:
        try:
            # Fetch Nifty
            p = fetch_yahoo_price('%5ENSEI')
            if p: price_cache['NIFTY'] = p

            # Fetch Sensex
            p = fetch_yahoo_price('%5EBSESN')
            if p: price_cache['SENSEX'] = p

            # Fetch stocks
            for sc in SCRIPTS:
                if sc.get('yahoo'):
                    p = fetch_yahoo_price(sc['yahoo'])
                    if p:
                        price_cache[sc['id']] = p
                    else:
                        # Simulate small movement if fetch fails
                        price_cache[sc['id']] *= (1 + (0.0005 if time.time() % 2 > 1 else -0.0003))
                else:
                    price_cache[sc['id']] *= (1 + (0.0005 if time.time() % 2 > 1 else -0.0003))

            last_price_update = time.time()
        except Exception as e:
            print(f"Price update error: {e}")

        time.sleep(60)  # Update every 60 seconds

# Start price updater thread
price_thread = threading.Thread(target=update_prices, daemon=True)
price_thread.start()

# ════════════════════════════════════════════
#  API ROUTES
# ════════════════════════════════════════════

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username','').upper()
    password = data.get('password','')
    role = data.get('role','')

    conn = get_db()
    user = conn.execute(
        'SELECT * FROM accounts WHERE username=? AND password=? AND role=? AND active=1',
        (username, hash_pass(password), role)
    ).fetchone()

    if not user:
        conn.close()
        return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

    token = generate_token()
    expires = time.time() + (24 * 3600)  # 24 hours
    conn.execute(
        'INSERT INTO sessions (token, account_id, created_at, expires_at) VALUES (?,?,?,?)',
        (token, user['id'], time.time(), expires)
    )
    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'token': token,
        'user': {
            'id': user['id'],
            'name': user['name'],
            'username': user['username'],
            'role': user['role'],
            'parent': user['parent'],
            'capital': user['capital'],
            'm2m': user['m2m_limit'],
            'brokerage': user['brokerage'],
            'office': user['office']
        }
    })

@app.route('/api/logout', methods=['POST'])
def logout():
    token = request.headers.get('Authorization','').replace('Bearer ','')
    conn = get_db()
    conn.execute('DELETE FROM sessions WHERE token=?', (token,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/prices', methods=['GET'])
def get_prices():
    return jsonify({
        'success': True,
        'prices': price_cache,
        'scripts': SCRIPTS,
        'nifty': price_cache.get('NIFTY', 22512),
        'sensex': price_cache.get('SENSEX', 73200),
        'updated_at': last_price_update
    })

@app.route('/api/accounts', methods=['GET'])
def get_accounts():
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    conn = get_db()
    visible_ids = get_visible_ids(conn, user)
    accounts = conn.execute(
        f'SELECT * FROM accounts WHERE id IN ({",".join("?"*len(visible_ids))})',
        visible_ids
    ).fetchall()
    conn.close()

    accs = []
    for a in accounts:
        d = dict(a)
        d.pop('password', None)  # Never send password
        accs.append(d)

    return jsonify({'success': True, 'accounts': accs})

@app.route('/api/accounts', methods=['POST'])
def create_account():
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 401

    role_map = {'superadmin':'master','master':'subadmin','subadmin':'sub'}
    allowed_role = role_map.get(user['role'])
    if not allowed_role:
        return jsonify({'success': False, 'message': 'Cannot create accounts'}), 403

    data = request.json
    name = data.get('name','').strip()
    username = data.get('username','').strip().upper()
    password = data.get('password','')
    role = data.get('role', allowed_role)
    capital = float(data.get('capital', 1000000))
    m2m = float(data.get('m2m', 20000))
    brokerage = float(data.get('brokerage', 0.05))
    office = data.get('office', user['office'])

    if not name or not username or not password:
        return jsonify({'success': False, 'message': 'Missing fields'}), 400

    conn = get_db()
    existing = conn.execute('SELECT id FROM accounts WHERE username=?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'success': False, 'message': 'Username already exists'}), 400

    acc_id = 'ACC_' + str(int(time.time()))
    conn.execute('''INSERT INTO accounts 
        (id, name, username, password, role, parent, capital, m2m_limit, brokerage, office, created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
        (acc_id, name, username, hash_pass(password), role, user['id'],
         capital, m2m, brokerage, office, time.time()))
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': f'Account {username} created!', 'id': acc_id})

@app.route('/api/accounts/<acc_id>/brokerage', methods=['PUT'])
def update_brokerage(acc_id):
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401

    conn = get_db()
    target = conn.execute('SELECT * FROM accounts WHERE id=?', (acc_id,)).fetchone()
    if not target:
        conn.close()
        return jsonify({'success': False, 'message': 'Account not found'}), 404

    visible = get_visible_ids(conn, user)
    if acc_id not in visible:
        conn.close()
        return jsonify({'success': False, 'message': 'Access denied'}), 403

    brokerage = float(request.json.get('brokerage', 0.05))
    conn.execute('UPDATE accounts SET brokerage=? WHERE id=?', (brokerage, acc_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/accounts/<acc_id>/toggle', methods=['PUT'])
def toggle_account(acc_id):
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401

    conn = get_db()
    visible = get_visible_ids(conn, user)
    if acc_id not in visible:
        conn.close()
        return jsonify({'success': False, 'message': 'Access denied'}), 403

    target = conn.execute('SELECT * FROM accounts WHERE id=?', (acc_id,)).fetchone()
    new_active = 0 if target['active'] else 1
    conn.execute('UPDATE accounts SET active=? WHERE id=?', (new_active, acc_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'active': new_active})

@app.route('/api/accounts/<acc_id>/change-password', methods=['PUT'])
def change_password(acc_id):
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401
    if user['id'] != acc_id:
        return jsonify({'success': False, 'message': 'Can only change own password'}), 403

    data = request.json
    old_pass = data.get('old_password','')
    new_pass = data.get('new_password','')

    conn = get_db()
    acc = conn.execute('SELECT * FROM accounts WHERE id=? AND password=?',
                       (acc_id, hash_pass(old_pass))).fetchone()
    if not acc:
        conn.close()
        return jsonify({'success': False, 'message': 'Wrong current password'}), 400

    conn.execute('UPDATE accounts SET password=? WHERE id=?', (hash_pass(new_pass), acc_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/trades', methods=['GET'])
def get_trades():
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401

    conn = get_db()
    visible_ids = get_visible_ids(conn, user)

    # Filters
    account_id = request.args.get('account_id')
    week = request.args.get('week')
    flagged_only = request.args.get('flagged') == 'true'

    query = f'SELECT * FROM trades WHERE account_id IN ({",".join("?"*len(visible_ids))})'
    params = list(visible_ids)

    if account_id and account_id != 'all':
        query += ' AND account_id=?'
        params.append(account_id)

    if week == 'this':
        week_start = datetime.now()
        week_start = week_start - timedelta(days=week_start.weekday())
        week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)
        query += ' AND time>=?'
        params.append(week_start.timestamp())
    elif week == 'last':
        now = datetime.now()
        this_week = now - timedelta(days=now.weekday())
        this_week = this_week.replace(hour=0, minute=0, second=0, microsecond=0)
        last_week = this_week - timedelta(days=7)
        query += ' AND time>=? AND time<?'
        params += [last_week.timestamp(), this_week.timestamp()]

    if flagged_only:
        query += ' AND flagged=1'

    query += ' ORDER BY time DESC LIMIT 500'
    trades = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify({'success': True, 'trades': [dict(t) for t in trades]})

@app.route('/api/trades', methods=['POST'])
def place_trade():
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401

    data = request.json
    script_id = data.get('script_id')
    order_type = data.get('type','BUY')
    lots = int(data.get('lots', 1))
    account_id = data.get('account_id', user['id'])

    # Verify access
    conn = get_db()
    visible = get_visible_ids(conn, user)
    if account_id not in visible:
        conn.close()
        return jsonify({'success': False, 'message': 'Access denied'}), 403

    target_acc = conn.execute('SELECT * FROM accounts WHERE id=?', (account_id,)).fetchone()
    if not target_acc or not target_acc['active']:
        conn.close()
        return jsonify({'success': False, 'message': 'Account not active'}), 400

    # Get script
    script = next((s for s in SCRIPTS if s['id'] == script_id), None)
    if not script:
        conn.close()
        return jsonify({'success': False, 'message': 'Invalid script'}), 400

    price = price_cache.get(script_id, script['base'])
    qty = lots * script['lot']
    value = price * qty
    brokerage = round(value * target_acc['brokerage'] / 100, 2)

    # 15-minute flag check
    prev_trades = conn.execute(
        'SELECT * FROM trades WHERE account_id=? AND script_id=? AND type!=? ORDER BY time DESC LIMIT 1',
        (account_id, script_id, order_type)
    ).fetchone()

    flagged = 0
    if prev_trades and (time.time() - prev_trades['time']) < 900:
        flagged = 1

    trade_id = f"TR_{int(time.time()*1000)}_{account_id[:4]}"
    conn.execute('''INSERT INTO trades 
        (id, account_id, script_id, symbol, exch, type, qty, price, value, brokerage, time, flagged, placed_by)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
        (trade_id, account_id, script_id, script['name'], script['exch'],
         order_type, qty, round(price, 2), round(value, 2), brokerage,
         time.time(), flagged, user['id']))
    conn.commit()
    conn.close()

    return jsonify({
        'success': True,
        'trade_id': trade_id,
        'flagged': bool(flagged),
        'price': round(price, 2),
        'qty': qty,
        'value': round(value, 2),
        'brokerage': brokerage
    })

@app.route('/api/watchlist', methods=['GET'])
def get_watchlist():
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401
    conn = get_db()
    wl = conn.execute('SELECT script_id FROM watchlist WHERE account_id=?', (user['id'],)).fetchall()
    conn.close()
    return jsonify({'success': True, 'watchlist': [w['script_id'] for w in wl]})

@app.route('/api/watchlist/<script_id>', methods=['POST', 'DELETE'])
def toggle_watchlist(script_id):
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401
    conn = get_db()
    if request.method == 'POST':
        conn.execute('INSERT OR IGNORE INTO watchlist (account_id, script_id) VALUES (?,?)',
                     (user['id'], script_id))
    else:
        conn.execute('DELETE FROM watchlist WHERE account_id=? AND script_id=?',
                     (user['id'], script_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/bills', methods=['GET'])
def get_bills():
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401

    conn = get_db()
    visible_ids = get_visible_ids(conn, user)
    account_id = request.args.get('account_id', 'all')

    if account_id != 'all':
        query_ids = [account_id] if account_id in visible_ids else []
    else:
        query_ids = visible_ids

    if not query_ids:
        conn.close()
        return jsonify({'success': True, 'bills': []})

    trades = conn.execute(
        f'SELECT * FROM trades WHERE account_id IN ({",".join("?"*len(query_ids))}) ORDER BY time DESC',
        query_ids
    ).fetchall()
    conn.close()

    # Group by week
    week_map = {}
    for t in trades:
        t = dict(t)
        dt = datetime.fromtimestamp(t['time'])
        week_start = dt - timedelta(days=dt.weekday())
        week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)
        key = str(week_start.timestamp())
        if key not in week_map:
            week_map[key] = {'week_start': week_start.strftime('%d %b %Y'), 'ts': week_start.timestamp(), 'trades': []}
        week_map[key]['trades'].append(t)

    bills = []
    for week in sorted(week_map.values(), key=lambda x: -x['ts']):
        by_script = {}
        for t in week['trades']:
            sym = t['symbol']
            if sym not in by_script:
                by_script[sym] = {'symbol': sym, 'buys': [], 'sells': [], 'brokerage': 0}
            by_script[sym]['brokerage'] += t['brokerage']
            if t['type'] == 'BUY':
                by_script[sym]['buys'].append(t)
            else:
                by_script[sym]['sells'].append(t)

        total_pl = 0
        total_brok = 0
        scripts_data = []
        for sc in by_script.values():
            pl = 0
            for s in sc['sells']:
                b = sc['buys'][0] if sc['buys'] else None
                if b:
                    pl += (s['price'] - b['price']) * s['qty']
            total_pl += pl
            total_brok += sc['brokerage']
            scripts_data.append({'symbol': sc['symbol'], 'pl': round(pl,2), 'brokerage': round(sc['brokerage'],2)})

        bills.append({
            'week_start': week['week_start'],
            'ts': week['ts'],
            'scripts': scripts_data,
            'total_pl': round(total_pl, 2),
            'total_brokerage': round(total_brok, 2),
            'net': round(total_pl - total_brok, 2),
            'trade_count': len(week['trades'])
        })

    return jsonify({'success': True, 'bills': bills})

@app.route('/api/settlement', methods=['GET'])
def get_settlement():
    user = get_current_user(request)
    if not user:
        return jsonify({'success': False}), 401

    conn = get_db()
    visible_ids = get_visible_ids(conn, user)

    # Get this week's trades
    now = datetime.now()
    week_start = now - timedelta(days=now.weekday())
    week_start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)

    trades = conn.execute(
        f'''SELECT t.*, a.username, a.name, a.brokerage as acc_brok 
            FROM trades t JOIN accounts a ON t.account_id=a.id
            WHERE t.account_id IN ({",".join("?"*len(visible_ids))}) AND t.time>=?
            ORDER BY t.time DESC''',
        visible_ids + [week_start.timestamp()]
    ).fetchall()
    conn.close()

    # Group by account
    by_acc = {}
    for t in trades:
        t = dict(t)
        aid = t['account_id']
        if aid not in by_acc:
            by_acc[aid] = {'account_id': aid, 'username': t['username'],
                           'name': t['name'], 'trades': [], 'gross_pl': 0, 'brokerage': 0}
        by_acc[aid]['trades'].append(t)
        by_acc[aid]['brokerage'] += t['brokerage']

    result = []
    total_gross = 0
    total_brok = 0
    for acc in by_acc.values():
        buys = [t for t in acc['trades'] if t['type'] == 'BUY']
        sells = [t for t in acc['trades'] if t['type'] == 'SELL']
        pl = sum((s['price'] - b['price']) * s['qty']
                 for s, b in zip(sells, buys) if buys)
        acc['gross_pl'] = round(pl, 2)
        acc['net'] = round(pl - acc['brokerage'], 2)
        total_gross += pl
        total_brok += acc['brokerage']
        result.append(acc)

    return jsonify({
        'success': True,
        'settlement': result,
        'total_gross': round(total_gross, 2),
        'total_brokerage': round(total_brok, 2),
        'total_net': round(total_gross - total_brok, 2),
        'week': week_start.strftime('Week %W, %Y')
    })

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'time': datetime.now().isoformat()})

@app.route('/')
def index():
    return jsonify({'message': 'TradePro API Running!', 'version': '1.0'})

if __name__ == '__main__':
    init_db()
    print("TradePro Backend Starting...")
    print("Database initialized!")
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
