import os
import sqlite3
from functools import wraps
from flask import Flask, g, request, session, redirect, url_for, render_template_string, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
DB_PATH = os.environ.get("DATABASE_PATH", "cloudtask.db")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        done INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    """)
    db.commit()
    db.close()


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


BASE_HTML = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CloudTask - 简易云端任务系统</title>
<style>
  * { box-sizing: border-box; }
  body { margin:0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
         background: linear-gradient(135deg,#eef2ff,#f8fafc); color:#1e293b; }
  .nav { background:#1e293b; color:#fff; padding:14px 24px; display:flex;
         justify-content:space-between; align-items:center; }
  .nav a { color:#93c5fd; text-decoration:none; margin-left:16px; font-size:14px; }
  .container { max-width:680px; margin:40px auto; background:#fff; border-radius:14px;
               box-shadow:0 10px 30px rgba(15,23,42,.08); padding:28px; }
  h2 { margin-top:0; }
  input[type=text], input[type=password] {
      width:100%; padding:11px 12px; margin:8px 0 16px; border:1px solid #cbd5e1;
      border-radius:8px; font-size:14px; }
  button { background:#2563eb; color:#fff; border:none; padding:10px 18px;
           border-radius:8px; cursor:pointer; font-size:14px; }
  button:hover { background:#1d4ed8; }
  .btn-sm { padding:5px 10px; font-size:12px; margin-left:6px; }
  .btn-danger { background:#dc2626; }
  .btn-gray { background:#64748b; }
  .task { display:flex; justify-content:space-between; align-items:center;
          padding:12px; border:1px solid #e2e8f0; border-radius:10px; margin-bottom:10px; }
  .done { text-decoration:line-through; color:#94a3b8; }
  .msg { color:#dc2626; font-size:14px; margin-bottom:10px; }
  .footer { text-align:center; color:#94a3b8; font-size:12px; margin-top:24px; }
</style>
</head>
<body>
<div class="nav">
  <strong>☁️ CloudTask</strong>
  <div>
    {% if session.get('username') %}
      <span>你好，{{ session['username'] }}</span>
      <a href="{{ url_for('logout') }}">退出</a>
    {% else %}
      <a href="{{ url_for('login') }}">登录</a>
      <a href="{{ url_for('register') }}">注册</a>
    {% endif %}
  </div>
</div>
<div class="container">
  {% block content %}{% endblock %}
</div>
<div class="footer">CloudTask Demo · Flask + SQLite · 可用于 IaaS / PaaS 部署对比实验</div>
</body>
</html>
"""

LOGIN_HTML = BASE_HTML.replace("{% block content %}{% endblock %}", """
  <h2>用户登录</h2>
  {% if error %}<div class="msg">{{ error }}</div>{% endif %}
  <form method="post">
    <label>用户名</label>
    <input type="text" name="username" required>
    <label>密码</label>
    <input type="password" name="password" required>
    <button type="submit">登录</button>
  </form>
  <p style="margin-top:16px;font-size:14px;">还没有账号？<a href="{{ url_for('register') }}">去注册</a></p>
""")

REGISTER_HTML = BASE_HTML.replace("{% block content %}{% endblock %}", """
  <h2>注册新用户</h2>
  {% if error %}<div class="msg">{{ error }}</div>{% endif %}
  <form method="post">
    <label>用户名</label>
    <input type="text" name="username" required>
    <label>密码</label>
    <input type="password" name="password" required>
    <button type="submit">注册</button>
  </form>
  <p style="margin-top:16px;font-size:14px;">已有账号？<a href="{{ url_for('login') }}">去登录</a></p>
""")

INDEX_HTML = BASE_HTML.replace("{% block content %}{% endblock %}", """
  <h2>我的任务列表</h2>
  <form method="post" action="{{ url_for('add_task') }}" style="display:flex;gap:10px;">
    <input type="text" name="title" placeholder="输入新任务，例如：完成IaaS部署截图" required style="margin:0;">
    <button type="submit">添加</button>
  </form>
  <div style="margin-top:20px;">
    {% for t in tasks %}
      <div class="task">
        <span class="{{ 'done' if t.done else '' }}">{{ t.title }}</span>
        <div>
          <form method="post" action="{{ url_for('toggle_task', task_id=t.id) }}" style="display:inline;">
            <button class="btn-sm {{ 'btn-gray' if t.done else '' }}" type="submit">
              {{ '标为未完成' if t.done else '标为完成' }}
            </button>
          </form>
          <form method="post" action="{{ url_for('delete_task', task_id=t.id) }}" style="display:inline;">
            <button class="btn-sm btn-danger" type="submit">删除</button>
          </form>
        </div>
      </div>
    {% else %}
      <p style="color:#94a3b8;">暂无任务，添加一条吧。</p>
    {% endfor %}
  </div>
""")


@app.route("/")
@login_required
def index():
    db = get_db()
    tasks = db.execute(
        "SELECT * FROM tasks WHERE user_id=? ORDER BY id DESC",
        (session["user_id"],)
    ).fetchall()
    return render_template_string(INDEX_HTML, tasks=tasks)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            return render_template_string(REGISTER_HTML, error="用户名和密码不能为空")
        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(password))
            )
            db.commit()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            return render_template_string(REGISTER_HTML, error="用户名已存在")
    return render_template_string(REGISTER_HTML, error=None)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("index"))
        return render_template_string(LOGIN_HTML, error="用户名或密码错误")
    return render_template_string(LOGIN_HTML, error=None)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/add", methods=["POST"])
@login_required
def add_task():
    title = request.form.get("title", "").strip()
    if title:
        db = get_db()
        db.execute("INSERT INTO tasks (user_id, title) VALUES (?, ?)",
                   (session["user_id"], title))
        db.commit()
    return redirect(url_for("index"))


@app.route("/toggle/<int:task_id>", methods=["POST"])
@login_required
def toggle_task(task_id):
    db = get_db()
    task = db.execute("SELECT * FROM tasks WHERE id=? AND user_id=?",
                      (task_id, session["user_id"])).fetchone()
    if task:
        db.execute("UPDATE tasks SET done=? WHERE id=?",
                   (0 if task["done"] else 1, task_id))
        db.commit()
    return redirect(url_for("index"))


@app.route("/delete/<int:task_id>", methods=["POST"])
@login_required
def delete_task(task_id):
    db = get_db()
    db.execute("DELETE FROM tasks WHERE id=? AND user_id=?",
               (task_id, session["user_id"]))
    db.commit()
    return redirect(url_for("index"))


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "cloudtask"})


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)