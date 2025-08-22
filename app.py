from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory, flash
import sqlite3
import os
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "your_secret_key"

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

DB_FILE = "notes_marketplace.db"

# Database connection helper
def get_db_connection():
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn

# Initialize database
def init_db():
    with get_db_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT UNIQUE NOT NULL,
                        phone TEXT,
                        password TEXT NOT NULL
                        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS notes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        title TEXT NOT NULL,
                        subject TEXT NOT NULL,
                        description TEXT,
                        price REAL NOT NULL,
                        filename TEXT NOT NULL,
                        seller TEXT NOT NULL
                        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS purchases (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        note_id INTEGER,
                        buyer_id INTEGER,
                        FOREIGN KEY(note_id) REFERENCES notes(id),
                        FOREIGN KEY(buyer_id) REFERENCES users(id)
                        )""")
init_db()

# Routes
@app.route("/")
def index():
    with get_db_connection() as conn:
        notes = conn.execute("SELECT * FROM notes").fetchall()
    return render_template("index.html", notes=notes)

@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        username = request.form["username"]
        phone = request.form["phone"]
        password = generate_password_hash(request.form["password"])
        try:
            with get_db_connection() as conn:
                conn.execute(
                    "INSERT INTO users (username, phone, password) VALUES (?, ?, ?)",
                    (username, phone, password)
                )
                conn.commit()
            # Redirect to homepage after successful registration
            return redirect(url_for("index"))
        except sqlite3.IntegrityError:
            error = "Username already exists!"
        except sqlite3.OperationalError:
            error = "Database is busy. Please try again."
    return render_template("register.html", error=error)

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        try:
            with get_db_connection() as conn:
                user = conn.execute(
                    "SELECT * FROM users WHERE username = ?", (username,)
                ).fetchone()
            if user and check_password_hash(user["password"], password):
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                return redirect(url_for("index"))
            else:
                error = "Invalid credentials!"
        except sqlite3.OperationalError:
            error = "Database is busy. Please try again."
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/upload", methods=["GET", "POST"])
def upload():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        title = request.form["title"]
        subject = request.form["subject"]
        description = request.form["description"]
        price = float(request.form["price"])
        file = request.files["file"]
        if file:
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(filepath)
            try:
                with get_db_connection() as conn:
                    conn.execute(
                        "INSERT INTO notes (title, subject, description, price, filename, seller) VALUES (?, ?, ?, ?, ?, ?)",
                        (title, subject, description, price, filename, session["username"])
                    )
                    conn.commit()
                return redirect(url_for("index"))
            except sqlite3.OperationalError:
                flash("Database is busy. Please try again.")
    return render_template("upload.html")

@app.route("/buy/<int:note_id>")
def buy(note_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    try:
        with get_db_connection() as conn:
            conn.execute(
                "INSERT INTO purchases (note_id, buyer_id) VALUES (?, ?)",
                (note_id, session["user_id"])
            )
            conn.commit()
    except sqlite3.OperationalError:
        flash("Database is busy. Please try again.")
    return redirect(url_for("purchases"))

@app.route("/purchases")
def purchases():
    if "user_id" not in session:
        return redirect(url_for("login"))
    with get_db_connection() as conn:
        notes = conn.execute(
            """SELECT n.* FROM notes n
               JOIN purchases p ON n.id = p.note_id
               WHERE p.buyer_id = ?""",
            (session["user_id"],)
        ).fetchall()
    return render_template("purchases.html", notes=notes)

@app.route("/download/<filename>")
def download(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)
