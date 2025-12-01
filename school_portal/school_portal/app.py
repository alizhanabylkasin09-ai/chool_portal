from flask import Flask, render_template, request, redirect, session, url_for
import sqlite3
import hashlib
from datetime import datetime

app = Flask(__name__)
app.secret_key = "supersecretkey"  # меняй на свой ключ

# --- Инициализация базы данных ---
conn = sqlite3.connect("users.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    login TEXT UNIQUE,
    password TEXT,
    phone TEXT,
    class TEXT,
    coins INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    description TEXT,
    reward INTEGER
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS completed_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    task_id INTEGER,
    date TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(task_id) REFERENCES tasks(id)
)
""")

conn.commit()
conn.close()

# --- Маршрут главной ---
@app.route("/")
def index():
    return render_template("index.html")

# --- Регистрация ---
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        login = request.form["login"]
        password = request.form["password"]
        phone = request.form["phone"]
        user_class = request.form["class"]
        hashed_password = hashlib.sha256(password.encode()).hexdigest()
        try:
            conn = sqlite3.connect("users.db")
            cursor = conn.cursor()
            cursor.execute("INSERT INTO users (login, password, phone, class) VALUES (?, ?, ?, ?)",
                           (login, hashed_password, phone, user_class))
            conn.commit()
            conn.close()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            return "Логин уже занят!"
    return render_template("register.html")

# --- Вход ---
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login = request.form["login"]
        password = request.form["password"]
        hashed_password = hashlib.sha256(password.encode()).hexdigest()
        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE login=? AND password=?", (login, hashed_password))
        user = cursor.fetchone()
        conn.close()
        if user:
            session["user_id"] = user[0]
            return redirect(url_for("profile"))
        else:
            return "Неверный логин или пароль!"
    return render_template("login.html")

# --- Личный кабинет ---
@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect(url_for("login"))
    user_id = session["user_id"]
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    cursor.execute("SELECT login, phone, class, coins FROM users WHERE id=?", (user_id,))
    user = cursor.fetchone()
    cursor.execute("""
        SELECT tasks.title, completed_tasks.date, tasks.reward 
        FROM completed_tasks 
        JOIN tasks ON completed_tasks.task_id = tasks.id
        WHERE completed_tasks.user_id=?
    """, (user_id,))
    history = cursor.fetchall()
    conn.close()
    return render_template("profile.html", user=user, history=history)

# --- Страница заданий ---
@app.route("/tasks", methods=["GET", "POST"])
def tasks():
    if "user_id" not in session:
        return redirect(url_for("login"))
    user_id = session["user_id"]
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    if request.method == "POST":
        task_id = int(request.form["task_id"])
        # Проверяем, выполнял ли уже задание
        cursor.execute("SELECT id FROM completed_tasks WHERE user_id=? AND task_id=?", (user_id, task_id))
        if cursor.fetchone():
            pass  # Уже выполнено
        else:
            cursor.execute("SELECT reward FROM tasks WHERE id=?", (task_id,))
            reward = cursor.fetchone()[0]
            cursor.execute("INSERT INTO completed_tasks (user_id, task_id, date) VALUES (?, ?, ?)",
                           (user_id, task_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            cursor.execute("UPDATE users SET coins = coins + ? WHERE id=?", (reward, user_id))
            conn.commit()
    cursor.execute("SELECT id, title, description, reward FROM tasks")
    all_tasks = cursor.fetchall()
    conn.close()
    return render_template("tasks.html", tasks=all_tasks)

# --- Рейтинг ---
@app.route("/ranking")
def ranking():
    if "user_id" not in session:
        return redirect(url_for("login"))
    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()
    # Получаем все классы
    cursor.execute("SELECT DISTINCT class FROM users")
    classes = [row[0] for row in cursor.fetchall()]
    class_rankings = {}
    for cls in classes:
        cursor.execute("SELECT login, coins FROM users WHERE class=? ORDER BY coins DESC", (cls,))
        class_rankings[cls] = cursor.fetchall()
    conn.close()
    return render_template("ranking.html", rankings=class_rankings)

# --- Выход ---
@app.route("/logout")
def logout():
    session.pop("user_id", None)
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)

