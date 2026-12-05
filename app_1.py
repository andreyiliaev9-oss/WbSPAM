from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
import sqlite3
from config import DB_PATH, ADMIN_ID

app = FastAPI(title="PERSPECTIVA Admin")

app.mount("/static", StaticFiles(directory="miniapp/static"), name="static")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

@app.get("/api/rules")
def api_rules():
    con = db()
    data = [dict(r) for r in con.execute("SELECT rowid as id, pattern, action, type, active FROM rules").fetchall()]
    con.close()
    return data

@app.post("/api/rules/add")
async def add_rule_api(req: Request):
    data = await req.json()
    pattern = data.get("pattern","").lower().strip()
    action = data.get("action","delete_mute_warn")
    rtype = data.get("type","word")
    con = db()
    con.execute("INSERT OR REPLACE INTO rules (pattern, action, type, active) VALUES (?,?,?,1)", (pattern, action, rtype))
    con.commit(); con.close()
    return {"ok": True}

@app.post("/api/rules/delete")
async def del_rule_api(req: Request):
    data = await req.json()
    pattern = data.get("pattern","")
    con = db()
    con.execute("DELETE FROM rules WHERE pattern=?", (pattern,))
    con.commit(); con.close()
    return {"ok": True}

@app.post("/api/rules/toggle")
async def toggle_rule(req: Request):
    data = await req.json()
    pattern = data.get("pattern","")
    con = db()
    con.execute("UPDATE rules SET active = 1 - active WHERE pattern=?", (pattern,))
    con.commit(); con.close()
    return {"ok": True}

@app.get("/api/violations")
def api_violations():
    con = db()
    rows = con.execute("SELECT user_id, username, rule, action, timestamp FROM violations ORDER BY id DESC LIMIT 200").fetchall()
    con.close()
    return [dict(r) for r in rows]

@app.get("/api/stats")
def api_stats():
    con = db()
    total = con.execute("SELECT COUNT(*) as c FROM violations").fetchone()["c"]
    by_rule = [dict(r) for r in con.execute("SELECT rule, COUNT(*) as c FROM violations GROUP BY rule ORDER BY c DESC LIMIT 10").fetchall()]
    con.close()
    return {"total": total, "by_rule": by_rule}

@app.get("/")
def root():
    return JSONResponse({"status": "PERSPECTIVA Admin API running"})
