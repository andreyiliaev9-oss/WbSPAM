from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import sqlite3
from config import DB_PATH

app = FastAPI(title="PERSPECTIVA Admin")

app.mount("/static", StaticFiles(directory="miniapp/static"), name="static")

@app.get("/api/rules")
def api_rules():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT pattern, action, type FROM rules")
    data = [{"pattern":p,"action":a,"type":t} for p,a,t in cur.fetchall()]
    con.close()
    return data

@app.get("/api/violations")
def api_violations():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT user_id, username, rule, action, timestamp FROM violations ORDER BY id DESC LIMIT 100")
    data = [{"user_id":u,"username":n,"rule":r,"action":a,"ts":ts} for u,n,r,a,ts in cur.fetchall()]
    con.close()
    return data
