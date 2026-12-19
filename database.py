Idhuvum ready da macha 🔥 Copy panni `database.py` la paste pannidu:
import os
import psycopg2
import psycopg2.extras

# .env file la irundhu DATABASE_URL edukkurom
if not os.environ.get('DATABASE_URL'):
    try:
        with open('.env') as f:
            for line in f:
                if line.strip().startswith('DATABASE_URL='):
                    os.environ['DATABASE_URL'] = line.strip().split('=', 1)[1]
    except FileNotFoundError:
        pass

class Row(dict):
    # row['username'] um row[0] um renduume work aagum
    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)

class Cursor:
    def __init__(self, cur):
        self.cur = cur
    def execute(self, query, params=()):
        self.cur.execute(query.replace('%', '%%').replace('?', '%s'), params)
        return self
    def fetchone(self):
        row = self.cur.fetchone()
        return Row(row) if row else None
    def fetchall(self):
        return [Row(r) for r in self.cur.fetchall()]

class Conn:
    def __init__(self):
        self.conn = psycopg2.connect(os.environ['DATABASE_URL'], connect_timeout=5)
        self.cur = self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    def execute(self, query, params=()):
        return Cursor(self.cur).execute(query, params)
    def cursor(self):
        return Cursor(self.cur)
    def commit(self):
        self.conn.commit()
    def close(self):
        self.conn.close()

def get_db():
    return Conn()

def init_db():
    try:
        conn = get_db()
        conn.execute('''CREATE TABLE IF NOT EXISTS users
            (id SERIAL PRIMARY KEY,
             username TEXT UNIQUE NOT NULL,
             password TEXT NOT NULL,
             last_login TEXT)''')
        conn.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login TEXT")
        conn.execute('''CREATE TABLE IF NOT EXISTS history
            (id SERIAL PRIMARY KEY,
             username TEXT,
             filename TEXT,
             result TEXT,
             confidence TEXT)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS feedback
            (id SERIAL PRIMARY KEY,
             username TEXT,
             rating INTEGER,
             message TEXT,
             date TEXT)''')
        conn.commit()
        conn.close()
        print("Database ready")
    except Exception as e:
        print("Database error:", e)
Rendum commit pannitu Render logs paaru da, indha vaati *Live* varanum 😎