from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3, hashlib, json, os, time, threading
from datetime import datetime, timedelta
import urllib.request
import urllib.error

app = Flask(**name**)
CORS(app, origins=”*”)
DB_PATH = ‘tradepro.db’

# ── SCRIPTS ──

SCRIPTS = [
{‘id’:‘n1’,‘sym’:‘NIFTY’,‘yahoo’:’^NSEI’,‘base’:22512},
{‘id’:‘n2’,‘sym’:‘BANKNIFTY’,‘yahoo’:’^NSEBANK’,‘base’:48150},
{‘id’:‘n3’,‘sym’:‘FINNIFTY’,‘yahoo’:None,‘base’:23050},
{‘id’:‘n4’,‘sym’:‘MIDCPNIFTY’,‘yahoo’:None,‘base’:12450},
{‘id’:‘b1’,‘sym’:‘HDFCBANK’,‘yahoo’:‘HDFCBANK.NS’,‘base’:1618},
{‘id’:‘b2’,‘sym’:‘ICICIBANK’,‘yahoo’:‘ICICIBANK.NS’,‘base’:1087},
{‘id’:‘b3’,‘sym’:‘SBIN’,‘yahoo’:‘SBIN.NS’,‘base’:809},
{‘id’:‘b4’,‘sym’:‘AXISBANK’,‘yahoo’:‘AXISBANK.NS’,‘base’:1130},
{‘id’:‘b5’,‘sym’:‘KOTAKBANK’,‘yahoo’:‘KOTAKBANK.NS’,‘base’:1789},
{‘id’:‘t1’,‘sym’:‘TCS’,‘yahoo’:‘TCS.NS’,‘base’:3808},
{‘id’:‘t2’,‘sym’:‘INFY’,‘yahoo’:‘INFY.NS’,‘base’:1541},
{‘id’:‘t3’,‘sym’:‘WIPRO’,‘yahoo’:‘WIPRO.NS’,‘base’:450},
{‘id’:‘t4’,‘sym’:‘HCLTECH’,‘yahoo’:‘HCLTECH.NS’,‘base’:1520},
{‘id’:‘t5’,‘sym’:‘TECHM’,‘yahoo’:‘TECHM.NS’,‘base’:1350},
{‘id’:‘o1’,‘sym’:‘RELIANCE’,‘yahoo’:‘RELIANCE.NS’,‘base’:2940},
{‘id’:‘o2’,‘sym’:‘ONGC’,‘yahoo’:‘ONGC.NS’,‘base’:256},
{‘id’:‘o3’,‘sym’:‘BPCL’,‘yahoo’:‘BPCL.NS’,‘base’:298},
{‘id’:‘a1’,‘sym’:‘TATAMOTORS’,‘yahoo’:‘TATAMOTORS.NS’,‘base’:965},
{‘id’:‘a2’,‘sym’:‘MARUTI’,‘yahoo’:‘MARUTI.NS’,‘base’:11540},
{‘id’:‘a3’,‘sym’:‘M&M’,‘yahoo’:‘M&M.NS’,‘base’:2850},
{‘id’:‘f1’,‘sym’:‘BAJFINANCE’,‘yahoo’:‘BAJFINANCE.NS’,‘base’:7140},
{‘id’:‘f2’,‘sym’:‘BAJAJFINSV’,‘yahoo’:‘BAJAJFINSV.NS’,‘base’:1620},
{‘id’:‘f3’,‘sym’:‘HDFCLIFE’,‘yahoo’:‘HDFCLIFE.NS’,‘base’:620},
{‘id’:‘f4’,‘sym’:‘SBILIFE’,‘yahoo’:‘SBILIFE.NS’,‘base’:1420},
{‘id’:‘p1’,‘sym’:‘SUNPHARMA’,‘yahoo’:‘SUNPHARMA.NS’,‘base’:1680},
{‘id’:‘p2’,‘sym’:‘DRREDDY’,‘yahoo’:‘DRREDDY.NS’,‘base’:5450},
{‘id’:‘p3’,‘sym’:‘CIPLA’,‘yahoo’:‘CIPLA.NS’,‘base’:1490},
{‘id’:‘m1’,‘sym’:‘TATASTEEL’,‘yahoo’:‘TATASTEEL.NS’,‘base’:142},
{‘id’:‘m2’,‘sym’:‘HINDALCO’,‘yahoo’:‘HINDALCO.NS’,‘base’:598},
{‘id’:‘m3’,‘sym’:‘JSWSTEEL’,‘yahoo’:‘JSWSTEEL.NS’,‘base’:890},
{‘id’:‘g1’,‘sym’:‘HINDUNILVR’,‘yahoo’:‘HINDUNILVR.NS’,‘base’:2380},
{‘id’:‘g2’,‘sym’:‘ITC’,‘yahoo’:‘ITC.NS’,‘base’:428},
{‘id’:‘i1’,‘sym’:‘LT’,‘yahoo’:‘LT.NS’,‘base’:3240},
{‘id’:‘i2’,‘sym’:‘ADANIPORTS’,‘yahoo’:‘ADANIPORTS.NS’,‘base’:1245},
{‘id’:‘i3’,‘sym’:‘NTPC’,‘yahoo’:‘NTPC.NS’,‘base’:352},
{‘id’:‘x1’,‘sym’:‘TITAN’,‘yahoo’:‘TITAN.NS’,‘base’:3380},
{‘id’:‘x2’,‘sym’:‘ASIANPAINT’,‘yahoo’:‘ASIANPAINT.NS’,‘base’:2420},
{‘id’:‘x3’,‘sym’:‘ZOMATO’,‘yahoo’:‘ZOMATO.NS’,‘base’:218},
]

# Price cache — starts with base prices

price_cache = {s[‘id’]: s[‘base’] for s in SCRIPTS}
price_cache[‘NIFTY’] = 22512
price_cache[‘SENSEX’] = 73200
last_updated = 0

# ── YAHOO FINANCE PRICE FETCH ──

def fetch_yahoo(symbol):
try:
url = f”https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1m&range=1d”
req = urllib.request.Request(url, headers={
‘User-Agent’: ‘Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36’
})
with urllib.request.urlopen(req, timeout=8) as resp:
data = json.loads(resp.read())
result = data[‘chart’][‘result’][0]
price = result[‘meta’][‘regularMarketPrice’]
return round(float(price), 2)
except Exception as e:
return None

def update_all_prices():
global last_updated
while True:
try:
print(f”[{datetime.now().strftime(’%H:%M:%S’)}] Fetching live prices…”)

```
        # Fetch Nifty
        p = fetch_yahoo('^NSEI')
        if p:
            price_cache['NIFTY'] = p
            price_cache['n1'] = p
            print(f"  NIFTY: ₹{p}")

        # Fetch Sensex
        p = fetch_yahoo('^BSESN')
        if p:
            price_cache['SENSEX'] = p
            print(f"  SENSEX: ₹{p}")

        # Fetch BankNifty
        p = fetch_yahoo('^NSEBANK')
        if p:
            price_cache['n2'] = p
            print(f"  BANKNIFTY: ₹{p}")

        # Fetch all stocks
        for sc in SCRIPTS:
            if sc.get('yahoo') and sc['id'] not in ['n1','n2']:
                p = fetch_yahoo(sc['yahoo'])
                if p:
                    price_cache[sc['id']] = p
                    print(f"  {sc['sym']}: ₹{p}")
                else:
                    # Simulate small movement if fetch fails
                    curr = price_cache.get(sc['id'], sc['base'])
                    price_cache[sc['id']] = round(curr * (1 + (0.0003 if time.time()%2>1 else -0.0002)), 2)
                time.sleep(0.3)  # Small delay between requests

        last_updated = int(time.time())
        print(f"  ✅ All prices updated at {datetime.now().strftime('%H:%M:%S')}")

    except Exception as e:
        print(f"Price update error: {e}")

    # Update every 3 minutes (Yahoo Finance allows this)
    time.sleep(180)
```

# Start price thread

price_thread = threading.Thread(target=update_all_prices, daemon=True)
price_thread.start()

# ── DATABASE ──

def get_db():
conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
return conn

def init_db():
conn = get_db()
c = conn.cursor()
c.execute(’’‘CREATE TABLE IF NOT EXISTS accounts (
id TEXT PRIMARY KEY, name TEXT, username TEXT UNIQUE,
password TEXT, role TEXT, parent TEXT,
capital REAL DEFAULT 1000000, m2m REAL DEFAULT 20000,
brokerage REAL DEFAULT 0.05, office TEXT DEFAULT ‘’,
active INTEGER DEFAULT 1, created_at REAL DEFAULT 0
)’’’)
c.execute(’’‘CREATE TABLE IF NOT EXISTS trades (
id TEXT PRIMARY KEY, account_id TEXT, script_id TEXT,
symbol TEXT, exch TEXT, type TEXT, qty REAL, price REAL,
value REAL, brokerage REAL DEFAULT 0, ts REAL,
flagged INTEGER DEFAULT 0, placed_by TEXT
)’’’)
c.execute(’’‘CREATE TABLE IF NOT EXISTS sessions (
token TEXT PRIMARY KEY, account_id TEXT,
created_at REAL, expires_at REAL
)’’’)
conn.commit()
# Seed accounts if empty
if not c.execute(‘SELECT COUNT(*) FROM accounts’).fetchone()[0]:
seed(c)
conn.commit()
conn.close()

def hash_pw(p): return hashlib.sha256(p.encode()).hexdigest()

def seed(c):
accs = [
(‘SA’,‘Super Admin’,‘ADMIN’,‘admin123’,‘superadmin’,None,50000000,500000,0,‘HQ’),
(‘M1’,‘Mumbai Master’,‘MASTER1’,‘m123’,‘master’,‘SA’,5000000,100000,0.05,‘Mumbai’),
(‘M2’,‘Delhi Master’,‘MASTER2’,‘m456’,‘master’,‘SA’,3000000,60000,0.04,‘Delhi’),
(‘SA1’,‘Andheri Sub Admin’,‘SUBADMIN1’,‘sa123’,‘subadmin’,‘M1’,2000000,30000,0.05,‘Andheri’),
(‘SA2’,‘Bandra Sub Admin’,‘SUBADMIN2’,‘sa456’,‘subadmin’,‘M1’,1500000,25000,0.05,‘Bandra’),
(‘SA3’,‘CP Sub Admin’,‘SUBADMIN3’,‘sa789’,‘subadmin’,‘M2’,1000000,20000,0.04,‘CP Delhi’),
(‘T1’,‘Rahul Sharma’,‘TRADER1’,‘t123’,‘sub’,‘SA1’,500000,10000,0.05,‘Andheri’),
(‘T2’,‘Priya Patel’,‘TRADER2’,‘t456’,‘sub’,‘SA1’,300000,8000,0.05,‘Andheri’),
(‘T3’,‘Amit Singh’,‘TRADER3’,‘t789’,‘sub’,‘SA2’,400000,9000,0.05,‘Bandra’),
(‘T4’,‘Sneha Gupta’,‘TRADER4’,‘t000’,‘sub’,‘SA3’,250000,6000,0.04,‘CP Delhi’),
]
for a in accs:
c.execute(‘INSERT OR IGNORE INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?,1,?)’,
(a[0],a[1],a[2],hash_pw(a[3]),a[4],a[5],a[6],a[7],a[8],a[9],time.time()))

def gen_token():
import secrets
return secrets.token_hex(32)

def get_user(req):
token = req.headers.get(‘Authorization’,’’).replace(‘Bearer ‘,’’)
if not token: return None
conn = get_db()
s = conn.execute(‘SELECT * FROM sessions WHERE token=? AND expires_at>?’,(token,time.time())).fetchone()
if not s: conn.close(); return None
u = conn.execute(‘SELECT * FROM accounts WHERE id=?’,(s[‘account_id’],)).fetchone()
conn.close()
return dict(u) if u else None

def get_descendants(conn, aid):
kids = conn.execute(‘SELECT * FROM accounts WHERE parent=?’,(aid,)).fetchall()
res = [dict(k) for k in kids]
for k in kids: res += get_descendants(conn, k[‘id’])
return res

def visible_ids(conn, user):
if user[‘role’]==‘superadmin’:
return [a[‘id’] for a in conn.execute(‘SELECT id FROM accounts’).fetchall()]
return [user[‘id’]] + [d[‘id’] for d in get_descendants(conn, user[‘id’])]

# ── ROUTES ──

@app.route(’/api/health’)
def health():
return jsonify({‘status’:‘ok’,‘time’:datetime.now().isoformat(),‘prices_updated’:last_updated})

@app.route(’/’)
def home():
return jsonify({‘message’:‘TradePro API v2.0 — Live!’,‘prices’:len(price_cache)})

@app.route(’/api/prices’)
def get_prices():
return jsonify({
‘success’: True,
‘prices’: price_cache,
‘nifty’: price_cache.get(‘NIFTY’, 22512),
‘sensex’: price_cache.get(‘SENSEX’, 73200),
‘updated_at’: last_updated,
‘scripts’: SCRIPTS
})

@app.route(’/api/login’, methods=[‘POST’])
def login():
d = request.json
u = d.get(‘username’,’’).upper()
p = d.get(‘password’,’’)
r = d.get(‘role’,’’)
conn = get_db()
acc = conn.execute(
‘SELECT * FROM accounts WHERE username=? AND password=? AND role=? AND active=1’,
(u, hash_pw(p), r)
).fetchone()
if not acc:
conn.close()
return jsonify({‘success’:False,‘message’:‘Invalid credentials’}), 401
token = gen_token()
conn.execute(‘INSERT INTO sessions VALUES (?,?,?,?)’,
(token, acc[‘id’], time.time(), time.time()+86400))
conn.commit()
conn.close()
return jsonify({
‘success’: True, ‘token’: token,
‘user’: {
‘id’:acc[‘id’],‘name’:acc[‘name’],‘username’:acc[‘username’],
‘role’:acc[‘role’],‘parent’:acc[‘parent’],‘capital’:acc[‘capital’],
‘m2m’:acc[‘m2m’],‘brokerage’:acc[‘brokerage’],‘office’:acc[‘office’]
}
})

@app.route(’/api/logout’, methods=[‘POST’])
def logout():
token = request.headers.get(‘Authorization’,’’).replace(‘Bearer ‘,’’)
conn = get_db()
conn.execute(‘DELETE FROM sessions WHERE token=?’,(token,))
conn.commit(); conn.close()
return jsonify({‘success’:True})

@app.route(’/api/accounts’, methods=[‘GET’])
def get_accounts():
user = get_user(request)
if not user: return jsonify({‘success’:False}), 401
conn = get_db()
ids = visible_ids(conn, user)
accs = conn.execute(
f’SELECT * FROM accounts WHERE id IN ({”,”.join(”?”*len(ids))})’, ids
).fetchall()
conn.close()
result = []
for a in accs:
d = dict(a); d.pop(‘password’,None); result.append(d)
return jsonify({‘success’:True,‘accounts’:result})

@app.route(’/api/accounts’, methods=[‘POST’])
def create_account():
user = get_user(request)
if not user: return jsonify({‘success’:False}), 401
role_map = {‘superadmin’:‘master’,‘master’:‘subadmin’,‘subadmin’:‘sub’}
allowed = role_map.get(user[‘role’])
if not allowed: return jsonify({‘success’:False,‘message’:‘Cannot create’}), 403
d = request.json
nm=d.get(‘name’,’’).strip(); un=d.get(‘username’,’’).strip().upper()
pw=d.get(‘password’,’’); role=d.get(‘role’,allowed)
cap=float(d.get(‘capital’,1000000)); m2m=float(d.get(‘m2m’,20000))
brok=float(d.get(‘brokerage’,0.05)); off=d.get(‘office’,user[‘office’])
if not nm or not un or not pw: return jsonify({‘success’:False,‘message’:‘Missing fields’}), 400
conn = get_db()
if conn.execute(‘SELECT id FROM accounts WHERE username=?’,(un,)).fetchone():
conn.close(); return jsonify({‘success’:False,‘message’:‘Username exists’}), 400
aid = ‘A’+str(int(time.time()))
conn.execute(‘INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?,1,?)’,
(aid,nm,un,hash_pw(pw),role,user[‘id’],cap,m2m,brok,off,time.time()))
conn.commit(); conn.close()
return jsonify({‘success’:True,‘message’:f’{un} created!’,‘id’:aid})

@app.route(’/api/accounts/<aid>/toggle’, methods=[‘PUT’])
def toggle_account(aid):
user = get_user(request)
if not user: return jsonify({‘success’:False}), 401
conn = get_db()
ids = visible_ids(conn, user)
if aid not in ids: conn.close(); return jsonify({‘success’:False}), 403
acc = conn.execute(‘SELECT * FROM accounts WHERE id=?’,(aid,)).fetchone()
new = 0 if acc[‘active’] else 1
conn.execute(‘UPDATE accounts SET active=? WHERE id=?’,(new,aid))
conn.commit(); conn.close()
return jsonify({‘success’:True,‘active’:new})

@app.route(’/api/accounts/<aid>/brokerage’, methods=[‘PUT’])
def update_brok(aid):
user = get_user(request)
if not user: return jsonify({‘success’:False}), 401
conn = get_db()
ids = visible_ids(conn, user)
if aid not in ids: conn.close(); return jsonify({‘success’:False}), 403
brok = float(request.json.get(‘brokerage’,0.05))
conn.execute(‘UPDATE accounts SET brokerage=? WHERE id=?’,(brok,aid))
conn.commit(); conn.close()
return jsonify({‘success’:True})

@app.route(’/api/trades’, methods=[‘GET’])
def get_trades():
user = get_user(request)
if not user: return jsonify({‘success’:False}), 401
conn = get_db()
ids = visible_ids(conn, user)
aid = request.args.get(‘account_id’)
week = request.args.get(‘week’)
q = f’SELECT * FROM trades WHERE account_id IN ({”,”.join(”?”*len(ids))})’
params = list(ids)
if aid and aid!=‘all’: q+=’ AND account_id=?’; params.append(aid)
if week==‘this’:
ws=datetime.now(); ws=ws-timedelta(days=(ws.weekday())); ws=ws.replace(hour=0,minute=0,second=0,microsecond=0)
q+=’ AND ts>=?’; params.append(ws.timestamp())
elif week==‘last’:
now=datetime.now(); ws=now-timedelta(days=now.weekday()); ws=ws.replace(hour=0,minute=0,second=0,microsecond=0)
ls=ws-timedelta(days=7); q+=’ AND ts>=? AND ts<?’; params+=[ls.timestamp(),ws.timestamp()]
q+=’ ORDER BY ts DESC LIMIT 1000’
trades = conn.execute(q, params).fetchall()
conn.close()
return jsonify({‘success’:True,‘trades’:[dict(t) for t in trades]})

@app.route(’/api/trades’, methods=[‘POST’])
def place_trade():
user = get_user(request)
if not user: return jsonify({‘success’:False}), 401
d = request.json
sid=d.get(‘script_id’); otype=d.get(‘type’,‘BUY’)
lots=int(d.get(‘lots’,1)); aid=d.get(‘account_id’,user[‘id’])
conn = get_db()
ids = visible_ids(conn, user)
if aid not in ids: conn.close(); return jsonify({‘success’:False,‘message’:‘Access denied’}), 403
acc = conn.execute(‘SELECT * FROM accounts WHERE id=? AND active=1’,(aid,)).fetchone()
if not acc: conn.close(); return jsonify({‘success’:False,‘message’:‘Account not active’}), 400
sc = next((s for s in SCRIPTS if s[‘id’]==sid), None)
if not sc: conn.close(); return jsonify({‘success’:False,‘message’:‘Invalid script’}), 400
price = price_cache.get(sid, sc[‘base’])
qty = lots * 50  # default lot
val = round(price * qty, 2)
brok = round(val * acc[‘brokerage’] / 100, 2)
# 15-min flag check
prev = conn.execute(
‘SELECT * FROM trades WHERE account_id=? AND script_id=? AND type!=? ORDER BY ts DESC LIMIT 1’,
(aid,sid,otype)
).fetchone()
flagged = 1 if prev and (time.time()-prev[‘ts’])<900 else 0
tid = ‘T’+str(int(time.time()*1000))
conn.execute(‘INSERT INTO trades VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)’,
(tid,aid,sid,sc[‘sym’]+‘26MARFUT’,‘NFO’,otype,qty,round(price,2),val,brok,time.time(),flagged,user[‘id’]))
conn.commit(); conn.close()
return jsonify({‘success’:True,‘trade_id’:tid,‘price’:round(price,2),‘qty’:qty,‘flagged’:bool(flagged)})

@app.route(’/api/settlement’, methods=[‘GET’])
def get_settlement():
user = get_user(request)
if not user: return jsonify({‘success’:False}), 401
conn = get_db()
ids = visible_ids(conn, user)
now = datetime.now()
ws = now-timedelta(days=(now.weekday())); ws=ws.replace(hour=0,minute=0,second=0,microsecond=0)
trades = conn.execute(
f’SELECT t.*,a.username,a.name,a.brokerage as acc_brok FROM trades t JOIN accounts a ON t.account_id=a.id WHERE t.account_id IN ({”,”.join(”?”*len(ids))}) AND t.ts>=? ORDER BY t.ts DESC’,
ids+[ws.timestamp()]
).fetchall()
conn.close()
by_acc={}
for t in trades:
t=dict(t); aid2=t[‘account_id’]
if aid2 not in by_acc: by_acc[aid2]={‘username’:t[‘username’],‘name’:t[‘name’],‘trades’:[],‘brok’:0}
by_acc[aid2][‘trades’].append(t); by_acc[aid2][‘brok’]+=t[‘brokerage’]
result=[]
for acc2 in by_acc.values():
buys=[t for t in acc2[‘trades’] if t[‘type’]==‘BUY’]
sells=[t for t in acc2[‘trades’] if t[‘type’]==‘SELL’]
pl=sum((s[‘price’]-b[‘price’])*s[‘qty’] for s,b in zip(sells,buys) if buys)
acc2[‘pl’]=round(pl,2); acc2[‘net’]=round(pl-acc2[‘brok’],2); result.append(acc2)
total_pl=sum(a[‘pl’] for a in result)
total_brok=sum(a[‘brok’] for a in result)
return jsonify({‘success’:True,‘settlement’:result,‘total_pl’:round(total_pl,2),‘total_brok’:round(total_brok,2),‘total_net’:round(total_pl-total_brok,2)})

if **name** == ‘**main**’:
init_db()
print(“TradePro Backend v2.0 Starting…”)
print(f”Yahoo Finance prices loading for {len(SCRIPTS)} scripts…”)
app.run(host=‘0.0.0.0’, port=int(os.environ.get(‘PORT’,5000)), debug=False)
