import json, os, sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DATASET=ROOT/'dataset'
DB_PATH=Path(os.getenv('DATABASE_PATH',str(ROOT/'backend'/'twiggy.db')))
def connect():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB_PATH); db.row_factory=sqlite3.Row; db.execute('PRAGMA foreign_keys=ON'); return db
def init_db():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password_hash TEXT,diet TEXT NOT NULL,allergens TEXT NOT NULL,city TEXT NOT NULL,budget REAL NOT NULL DEFAULT 500,address TEXT,lat REAL,lng REAL);
        CREATE TABLE IF NOT EXISTS tokens(token TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS restaurants(id TEXT PRIMARY KEY,name TEXT,city TEXT,cuisine TEXT,description TEXT,lat REAL,lng REAL,rating REAL,open_hours TEXT,is_open INTEGER,price_band INTEGER);
        CREATE TABLE IF NOT EXISTS dishes(id TEXT PRIMARY KEY,restaurant_id TEXT REFERENCES restaurants(id),name TEXT,veg_type TEXT,jain_friendly INTEGER,spice_level INTEGER,allergens TEXT,price REAL,prep_minutes INTEGER,rating REAL);
        CREATE TABLE IF NOT EXISTS cart_items(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),dish_id TEXT REFERENCES dishes(id),quantity INTEGER CHECK(quantity>0),UNIQUE(user_id,dish_id));
        CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY,user_id INTEGER REFERENCES users(id),status TEXT,total REAL,items_json TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS confirmations(id TEXT PRIMARY KEY,user_id INTEGER REFERENCES users(id),cart_hash TEXT,expires_at REAL,used INTEGER DEFAULT 0);
        ''')
        if db.execute('SELECT COUNT(*) FROM restaurants').fetchone()[0]==0:
            rs=json.loads((DATASET/'restaurants.json').read_text()); ds=json.loads((DATASET/'dishes.json').read_text())
            db.executemany('INSERT INTO restaurants VALUES(?,?,?,?,?,?,?,?,?,?,?)',[(r['id'],r['name'],r['city'],r['cuisine'],r['description'],r['lat'],r['lng'],r['rating'],r['open_hours'],int(r['is_open']),r['price_band']) for r in rs])
            db.executemany('INSERT INTO dishes VALUES(?,?,?,?,?,?,?,?,?,?)',[(d['id'],d['restaurant_id'],d['name'],d['veg_type'],int(d['jain_friendly']),d['spice_level'],json.dumps(d['allergens']),d['price'],d['prep_minutes'],d['rating']) for d in ds])
