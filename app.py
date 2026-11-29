import os, logging
from functools import wraps
from flask import Flask, render_template, request, redirect, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

db = SQLAlchemy()
REQS = Counter("app_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    done = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    def to_dict(self):
        return {"id": self.id, "title": self.title, "done": self.done}


def create_app(config=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-secret"),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///tasks.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if config:
        app.config.update(config)
    db.init_app(app)
    with app.app_context():
        try:
            db.create_all()
        except Exception as e:  # another worker may have created the tables
            app.logger.warning("create_all: %s", e)

    def login_required(f):
        @wraps(f)
        def wrapper(*a, **kw):
            if "uid" not in session:
                if request.path.startswith("/api"):
                    return jsonify(error="login required"), 401
                return redirect("/login")
            return f(*a, **kw)
        return wrapper

    def own_tasks():
        return Task.query.filter_by(user_id=session["uid"])

    @app.after_request
    def count(resp):
        REQS.labels(request.method, request.endpoint or "unknown", resp.status_code).inc()
        return resp

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/metrics")
    def metrics():
        return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    # ---------- Auth ----------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            u, p = request.form.get("username", "").strip(), request.form.get("password", "")
            if not u or not p:
                return render_template("login.html", mode="register", error="All fields required"), 400
            if User.query.filter_by(username=u).first():
                return render_template("login.html", mode="register", error="User exists"), 400
            db.session.add(User(username=u, password_hash=generate_password_hash(p)))
            db.session.commit()
            app.logger.info("registered user=%s", u)
            return redirect("/login")
        return render_template("login.html", mode="register")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = User.query.filter_by(username=request.form.get("username", "")).first()
            if user and check_password_hash(user.password_hash, request.form.get("password", "")):
                session["uid"] = user.id
                app.logger.info("login user=%s", user.username)
                return redirect("/tasks")
            return render_template("login.html", mode="login", error="Invalid credentials"), 401
        return render_template("login.html", mode="login")

    @app.get("/logout")
    def logout():
        session.clear()
        return redirect("/login")

    # ---------- Web UI ----------
    @app.get("/")
    def index():
        return redirect("/tasks")

    @app.get("/tasks")
    @login_required
    def tasks_page():
        f = request.args.get("f", "all")
        everything = own_tasks().order_by(Task.id).all()
        shown = [t for t in everything if f == "all" or (f == "open" and not t.done) or (f == "done" and t.done)]
        return render_template("tasks.html", tasks=shown, total=len(everything),
                               done=sum(1 for t in everything if t.done), f=f,
                               username=db.session.get(User, session["uid"]).username)

    @app.post("/tasks")
    @login_required
    def add_task():
        title = request.form.get("title", "").strip()
        if title:
            db.session.add(Task(title=title, user_id=session["uid"]))
            db.session.commit()
        return redirect("/tasks")

    @app.post("/tasks/<int:tid>/toggle")
    @login_required
    def toggle(tid):
        t = own_tasks().filter_by(id=tid).first_or_404()
        t.done = not t.done
        db.session.commit()
        return redirect("/tasks")

    @app.post("/tasks/<int:tid>/delete")
    @login_required
    def delete_page(tid):
        db.session.delete(own_tasks().filter_by(id=tid).first_or_404())
        db.session.commit()
        return redirect("/tasks")

    # ---------- REST API ----------
    @app.get("/api/tasks")
    @login_required
    def api_list():
        return jsonify([t.to_dict() for t in own_tasks().order_by(Task.id)])

    @app.post("/api/tasks")
    @login_required
    def api_create():
        title = (request.get_json(silent=True) or {}).get("title", "").strip()
        if not title:
            return jsonify(error="title required"), 400
        t = Task(title=title, user_id=session["uid"])
        db.session.add(t)
        db.session.commit()
        return jsonify(t.to_dict()), 201

    @app.get("/api/tasks/<int:tid>")
    @login_required
    def api_get(tid):
        return jsonify(own_tasks().filter_by(id=tid).first_or_404().to_dict())

    @app.put("/api/tasks/<int:tid>")
    @login_required
    def api_update(tid):
        t = own_tasks().filter_by(id=tid).first_or_404()
        data = request.get_json(silent=True) or {}
        t.title = data.get("title", t.title)
        t.done = data.get("done", t.done)
        db.session.commit()
        return jsonify(t.to_dict())

    @app.delete("/api/tasks/<int:tid>")
    @login_required
    def api_delete(tid):
        db.session.delete(own_tasks().filter_by(id=tid).first_or_404())
        db.session.commit()
        return "", 204

    # ---------- Errors ----------
    @app.errorhandler(404)
    def nf(e):
        return (jsonify(error="not found"), 404) if request.path.startswith("/api") else ("<h1>404 Not Found</h1>", 404)

    @app.errorhandler(500)
    def err(e):
        app.logger.exception("server error")
        return (jsonify(error="server error"), 500) if request.path.startswith("/api") else ("<h1>500 Server Error</h1>", 500)

    return app


app = create_app() if os.getenv("CREATE_APP", "1") == "1" else None
