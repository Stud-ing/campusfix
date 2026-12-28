"""CampusFix web application. Run: python app.py"""
import hmac
import logging
from datetime import datetime
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)

import config
import db
import rules
import watcher

app = Flask(__name__)
app.config.update(SECRET_KEY=config.SECRET_KEY, DB_PATH=config.DB_PATH,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)


def con():
    if "con" not in g:
        g.con = db.connect(app.config["DB_PATH"])
    return g.con


@app.teardown_appcontext
def close(_error):
    if "con" in g:
        g.con.close()


def staff_only(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("staff"):
            flash("Staff sign-in is needed for that.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


@app.context_processor
def helpers():
    now = datetime.now()
    return {
        "late": lambda r: rules.is_overdue(
            datetime.fromisoformat(r["due_at"]), now, r["status"]),
        "when": lambda t: datetime.fromisoformat(t).strftime("%d %b, %H:%M"),
        "rules": rules,
    }


@app.get("/")
def dashboard():
    status = request.args.get("status", "")
    category = request.args.get("category", "")
    return render_template("dashboard.html", rows=db.listing(con(), status, category),
                           s=db.summary(con()), status=status, category=category)


@app.route("/report", methods=["GET", "POST"])
def report():
    if request.method == "GET":
        return render_template("report.html", form={})
    data, errors = rules.validate(request.form)
    if errors:
        for message in errors:
            flash(message, "error")
        return render_template("report.html", form=data), 400
    cid, new = db.add_complaint(con(), data)
    if new:
        watcher.run_once(app.config["DB_PATH"])
        flash(f"Complaint #{cid} registered.", "ok")
    else:
        flash(f"Already reported as #{cid}. Your report was added to it.", "ok")
    return redirect(url_for("detail", cid=cid))


@app.get("/complaint/<int:cid>")
def detail(cid):
    row = db.get(con(), cid) or abort(404)
    return render_template("detail.html", r=row, events=db.events(con(), cid),
                           next=rules.TRANSITIONS[row["status"]])


@app.post("/complaint/<int:cid>/move")
@staff_only
def move(cid):
    error = db.move(con(), cid, request.form.get("status", ""),
                    request.form.get("assignee", ""))
    flash(error or "Status updated.", "error" if error else "ok")
    return redirect(url_for("detail", cid=cid))


@app.post("/check")
@staff_only
def check():
    found, sent = watcher.run_once(app.config["DB_PATH"])
    flash(f"Check finished: {found} newly overdue, {sent} Slack alert(s) sent.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        given = request.form.get("password", "")
        if config.STAFF_PASSWORD and hmac.compare_digest(
                given.encode(), config.STAFF_PASSWORD.encode()):
            session["staff"] = True
            return redirect(url_for("dashboard"))
        flash("Wrong password, or STAFF_PASSWORD is not set in .env.", "error")
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    watcher.start_background()
    app.run(host="127.0.0.1", port=5000, debug=False)
