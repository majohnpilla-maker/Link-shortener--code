import os
import secrets
import string

import psycopg2
from flask import Flask, abort, redirect, render_template_string, request

app = Flask(__name__)
DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
ALPHABET = string.ascii_letters + string.digits

PAGE = """<!doctype html><meta charset=utf-8><title>Link shortener</title>
<style>body{font-family:sans-serif;max-width:850px;margin:2rem auto}
td,th{padding:6px;border-bottom:1px solid #ddd;text-align:left;word-break:break-all}</style>
<h1>Link shortener</h1>
<form method=post action=/shorten>
<input name=url placeholder="https://..." size=50 required>
{% if admin %}<input name=token type=password placeholder="admin token">{% endif %}
<button>Shorten</button></form>
<table><tr><th>Short</th><th>Target</th><th>Clicks</th></tr>
{% for code, target, clicks in rows %}
<tr><td><a href="{{ base }}{{ code }}">{{ code }}</a></td><td>{{ target }}</td><td>{{ clicks }}</td></tr>
{% endfor %}</table>"""


def run(sql, params=(), fetch=False):
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall() if fetch else None
        conn.commit()
        return rows
    finally:
        conn.close()


run("""CREATE TABLE IF NOT EXISTS links (
    code TEXT PRIMARY KEY,
    target TEXT NOT NULL,
    clicks INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now())""")


@app.get("/")
def index():
    rows = run("SELECT code, target, clicks FROM links ORDER BY created_at DESC LIMIT 200", fetch=True)
    return render_template_string(PAGE, rows=rows, base=request.host_url, admin=bool(ADMIN_TOKEN))


@app.post("/shorten")
def shorten():
    if ADMIN_TOKEN and request.form.get("token") != ADMIN_TOKEN:
        abort(403)
    target = request.form.get("url", "").strip()
    if not target.startswith(("http://", "https://")):
        return "URL http:// அல்லது https:// உடன் தொடங்க வேண்டும்", 400
    code = "".join(secrets.choice(ALPHABET) for _ in range(6))
    run("INSERT INTO links (code, target) VALUES (%s, %s)", (code, target))
    return redirect("/")


@app.get("/<code>")
def go(code):
    rows = run("UPDATE links SET clicks = clicks + 1 WHERE code = %s RETURNING target",
               (code,), fetch=True)
    if not rows:
        abort(404)
    return redirect(rows[0][0])
