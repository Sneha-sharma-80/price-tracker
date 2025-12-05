from flask import Flask, render_template, request, jsonify, send_file
import sqlite3, io, csv, random, re, requests
from datetime import datetime
from email.message import EmailMessage
import smtplib
from io import BytesIO
from bs4 import BeautifulSoup
from apscheduler.schedulers.background import BackgroundScheduler
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import os
from dotenv import load_dotenv

# load env
load_dotenv()

# config / DB file
DB = os.getenv('DATABASE', 'tracked.db')

app = Flask(__name__, static_folder='static', template_folder='templates')
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret')

# --- robust requests session with retries ---
session = requests.Session()
retries = Retry(total=3, backoff_factor=1, status_forcelist=[429,500,502,503,504])
session.mount('https://', HTTPAdapter(max_retries=retries))
session.mount('http://', HTTPAdapter(max_retries=retries))

# --- in-memory tracked list (dev/test only) ---
tracked_products = []

# --- Database helpers and init ---
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    title TEXT,
                    target_price REAL,
                    current_price REAL,
                    last_checked TEXT
                )''')
    c.execute('''CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    price REAL,
                    checked_at TEXT,
                    FOREIGN KEY(product_id) REFERENCES products(id)
                )''')
    
    conn.commit()
    conn.close()

def query_db(query, args=(), one=False):
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute(query, args)
    rv = c.fetchall()
    conn.commit()
    conn.close()
    return (rv[0] if rv else None) if one else rv

init_db()

# --- Price helpers ---
def fetch_price_demo(url):
    return round(random.uniform(50, 3000), 2)

def parse_price_text(text):
    if not text:
        return None
    s = str(text).replace('₹','').replace('Rs.','').replace(',', '').strip()
    m = re.search(r'(\d+(?:\.\d+)?)', s)
    return float(m.group(1)) if m else None

def fetch_price_from_html(url, timeout=10):
    headers = {'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'en-US,en;q=0.9'}
    try:
        r = session.get(url, headers=headers, timeout=timeout)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, 'html.parser')

        selectors = [
            'span._30jeq3',
            '#priceblock_ourprice',
            '#priceblock_dealprice',
            '.a-price .a-offscreen',
            '.product-price',
            '.price',
            'meta[itemprop="price"]'
        ]
        for sel in selectors:
            el = soup.select_one(sel)
            if el:
                val = el['content'] if sel.startswith('meta') and el.has_attr('content') else el.get_text()
                price = parse_price_text(val)
                if price is not None:
                    return price
        return parse_price_text(soup.get_text())
    except Exception as e:
        print('fetch error for', url, e)
        return None

# --- Email helper (env-driven) ---
def send_alert(subject, body):
    SMTP_HOST = os.getenv('SMTP_HOST', 'smtp.gmail.com')
    SMTP_PORT = int(os.getenv('SMTP_PORT', 587))
    SMTP_USER = os.getenv('SMTP_USER')
    SMTP_PASS = os.getenv('SMTP_PASS')
    ALERT_FROM = os.getenv('ALERT_FROM', SMTP_USER)
    ALERT_TO = os.getenv('ALERT_TO', SMTP_USER)

    if not SMTP_USER or not SMTP_PASS:
        print("SMTP not configured — printing alert instead\nSubject:", subject, "\nBody:\n", body)
        return False

    try:
        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = ALERT_FROM
        msg['To'] = ALERT_TO
        msg.set_content(body)
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASS)
            smtp.send_message(msg)
        print('Alert email sent')
        return True
    except Exception as e:
        print('Send email failed:', e)
        return False

# --- Scheduled fetch function ---
def scheduled_fetch():
    try:
        print("Scheduled fetch running...")
        rows = query_db('SELECT id,url,target_price FROM products')
        alerted = []
        for pid, url, target in rows:
            price = fetch_price_from_html(url) or fetch_price_demo(url)
            now = datetime.utcnow().isoformat()
            query_db('UPDATE products SET current_price=?, last_checked=? WHERE id=?', (price, now, pid))
            # store history
            try:
                query_db('INSERT INTO price_history (product_id, price, checked_at) VALUES (?,?,?)', (pid, price, now))
            except Exception:
                pass
            if price is not None and target is not None and price <= target:
                alerted.append((pid, url, price, target))
        if alerted:
            body = 'The following products hit your target:\n' + '\n'.join([f"{u} — {p} <= {t}" for _, u, p, t in alerted])
            send_alert('Price Tracker Alert', body)
        print("Scheduled fetch done. updated:", len(rows), "alerts:", len(alerted))
    except Exception as e:
        print("scheduled_fetch error:", e)

# --- Start scheduler AFTER DB init ---
scheduler = BackgroundScheduler()
interval_minutes = int(os.getenv('FETCH_INTERVAL_MINUTES', 30))
scheduler.add_job(func=scheduled_fetch, trigger="interval", minutes=interval_minutes, id='fetch_job', replace_existing=True)
scheduler.start()
print(f"Scheduler started — interval {interval_minutes} minutes")

# --- Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/products', methods=['GET','POST','DELETE'])
def products_api():
    if request.method == 'GET':
        rows = query_db('SELECT id,url,title,target_price,current_price,last_checked FROM products')
        keys = ['id','url','title','target_price','current_price','last_checked']
        return jsonify([dict(zip(keys, r)) for r in rows])

    if request.method == 'POST':
        data = request.json or request.form
        url = data.get('url')
        if not url:
            return jsonify({'error':'url required'}), 400
        try:
            target = float(data.get('target_price') or 0)
        except:
            target = 0.0
        title = data.get('title') or url
        current = fetch_price_demo(url)
        now = datetime.utcnow().isoformat()
        query_db('INSERT INTO products (url,title,target_price,current_price,last_checked) VALUES (?,?,?,?,?)',
                 (url,title,target,current,now))
        return jsonify({'status':'ok'})

    if request.method == 'DELETE':
        pid = request.args.get('id')
        if not pid:
            return jsonify({'error':'no id'}), 400
        query_db('DELETE FROM products WHERE id=?', (pid,))
        return jsonify({'status':'deleted'})

@app.route('/api/fetch', methods=['POST'])
def api_fetch():
    rows = query_db('SELECT id,url,target_price FROM products')
    alerted = []
    for pid, url, target in rows:
        price = fetch_price_from_html(url) or fetch_price_demo(url)
        now = datetime.utcnow().isoformat()
        query_db('UPDATE products SET current_price=?, last_checked=? WHERE id=?', (price, now, pid))
        try:
            query_db('INSERT INTO price_history (product_id, price, checked_at) VALUES (?,?,?)', (pid, price, now))
        except Exception:
            pass
        if price is not None and target is not None and price <= target:
            alerted.append((pid, url, price, target))
    if alerted:
        body = 'The following products hit your target:\n' + '\n'.join([f"{u} — {p} <= {t}" for _, u, p, t in alerted])
        send_alert('Price Tracker Alert', body)
    return jsonify({'updated': len(rows), 'alerts': len(alerted)})

@app.route('/track')
def track_prices():
    results = []
    for item in tracked_products:
        try:
            price = fetch_price_from_html(item['url']) or fetch_price_demo(item['url'])
            results.append({"url": item['url'], "price": price if price is not None else "Error fetching"})
        except Exception as e:
            print('track error for', item.get('url'), e)
            results.append({"url": item['url'], "price": "Error fetching"})
    return jsonify(results)

@app.route('/add', methods=['POST'])
def add_product():
    data = request.get_json()
    url = data.get('url')
    target = data.get('target_price')
    if not url:
        return jsonify({'error':'url required'}), 400
    try:
        tval = float(target) if target is not None else 0.0
    except:
        tval = 0.0
    tracked_products.append({"url": url, "target_price": tval})
    return jsonify({"message": "Product added successfully!"})

@app.route('/api/export')
def api_export():
    rows = query_db('SELECT url,title,current_price,target_price,last_checked FROM products')
    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['url','title','current_price','target_price','last_checked'])
    cw.writerows(rows)
    b = BytesIO()
    b.write(si.getvalue().encode('utf-8'))
    b.seek(0)
    return send_file(b, mimetype='text/csv', as_attachment=True, download_name='tracked_products.csv')

if __name__ == '__main__':
    # Run directly with python app.py to avoid Flask reloader creating duplicate scheduler runs.
    app.run(debug=True, use_reloader=False)
