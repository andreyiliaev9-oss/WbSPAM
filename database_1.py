import sqlite3, time
from config import DB_PATH

def init_db():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS rules (
        id INTEGER PRIMARY KEY,
        pattern TEXT UNIQUE,
        action TEXT,
        type TEXT,
        priority INTEGER DEFAULT 10,
        active INTEGER DEFAULT 1
    )''')
    cur.execute('''CREATE TABLE IF NOT EXISTS violations (
        id INTEGER PRIMARY KEY,
        user_id INTEGER,
        username TEXT,
        rule TEXT,
        action TEXT,
        timestamp INTEGER
    )''')
    cur.execute('''CREATE TABLE IF NOT EXISTS whitelist (
        user_id INTEGER PRIMARY KEY
    )''')
    con.commit()
    con.close()

def add_rule(pattern, action="delete", rtype="word"):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("INSERT OR REPLACE INTO rules (pattern, action, type) VALUES (?,?,?)",
                (pattern.lower(), action, rtype))
    con.commit(); con.close()

def del_rule(pattern):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("DELETE FROM rules WHERE pattern=?", (pattern.lower(),))
    con.commit(); con.close()

def get_rules():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT pattern, action, type FROM rules WHERE active=1")
    rows = cur.fetchall(); con.close()
    return rows

def log_violation(user_id, username, rule, action):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("INSERT INTO violations (user_id, username, rule, action, timestamp) VALUES (?,?,?,?,?)",
                (user_id, username, rule, action, int(time.time())))
    con.commit(); con.close()

def get_stats():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM violations")
    total = cur.fetchone()[0]
    con.close()
    return total
