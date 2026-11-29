"""Poledu: political education. Short, balanced lessons on politics and the
subjects underneath it (psychology, ethics, economics, geography), with a
discussion thread under each one. The A/B test asks whether offering "Post
anonymously" gets more people to ask a question. Flagsmith code is in flags.py.

Run:  .venv/bin/flask --app app run --debug
"""
import os
import pathlib
import re
import sqlite3
import uuid

import markdown
from flask import (Flask, abort, g, make_response, redirect, render_template,
                   request, url_for)
from markupsafe import Markup, escape

import flags

APP_NAME = "Poledu"
ROOT = pathlib.Path(__file__).resolve().parent
DB_PATH = os.environ.get("POLEDU_DB", str(ROOT / "poledu.db"))
LESSON_DIR = ROOT / "lessons"
VISITOR_COOKIE = "vid"
VISITOR_RE = re.compile(r"^v_[0-9a-f]{32}$")
HIDE_AFTER_REPORTS = 3
MAX_BODY = 2000
WIKI_RE = re.compile(r"\[\[([^\[\]\n]{1,80})\]\]")
SHOW_DEBUG = os.environ.get("SHOW_DEBUG") == "1"

app = Flask(__name__)


# ---------------------------------------------------------------- database

SCHEMA = """
CREATE TABLE IF NOT EXISTS visitors (
    id TEXT PRIMARY KEY,
    display_name TEXT
);
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_slug TEXT NOT NULL,
    parent_id INTEGER REFERENCES posts(id),
    visitor_id TEXT NOT NULL,
    display_name TEXT,            -- NULL for anonymous posts: the name is never stored
    is_anonymous INTEGER NOT NULL DEFAULT 0,
    body TEXT NOT NULL,
    report_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS reports (
    post_id INTEGER NOT NULL REFERENCES posts(id),
    reporter_id TEXT NOT NULL,
    PRIMARY KEY (post_id, reporter_id)
);
"""


def db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


with sqlite3.connect(DB_PATH) as _conn:
    _conn.executescript(SCHEMA)


# ----------------------------------------------------------------- lessons

def load_lessons() -> list[dict]:
    """Each lessons/NN-slug.md file is a lesson; its first '# ' line is the title."""
    lessons = []
    for path in sorted(LESSON_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        first, _, rest = text.partition("\n")
        title = first.lstrip("# ").strip() if first.startswith("#") else path.stem
        slug = re.sub(r"^\d+-", "", path.stem)
        rest = rest.strip()
        # Optional first line like "*Economics · 5 minutes*" is shown on the lesson list.
        meta = re.match(r"^\*([^*\n]+)\*\s*\n", rest)
        lessons.append({"slug": slug, "title": title, "source": rest,
                        "subtitle": meta.group(1).strip() if meta else ""})
    return lessons


LESSONS = load_lessons()
BY_SLUG = {lesson["slug"]: lesson for lesson in LESSONS}
BY_TITLE = {lesson["title"].casefold(): lesson for lesson in LESSONS}


def lesson_html(lesson: dict, wiki_on: bool) -> Markup:
    source = lesson["source"]
    if wiki_on:
        def to_link(m):
            target = BY_TITLE.get(m.group(1).strip().casefold())
            return f"[{m.group(1)}]({url_for('lesson', slug=target['slug'])})" if target else m.group(1)
        source = WIKI_RE.sub(to_link, source)
    else:
        source = WIKI_RE.sub(lambda m: m.group(1), source)
    # lesson files are ours, not user input
    return Markup(markdown.markdown(source, extensions=["tables"]))


def post_html(body: str, wiki_on: bool) -> Markup:
    """User text: escape every piece, then add [[links]] and line breaks."""
    out, pos = [], 0
    for m in WIKI_RE.finditer(body):
        out.append(escape(body[pos:m.start()]))
        target = BY_TITLE.get(m.group(1).strip().casefold()) if wiki_on else None
        if target:
            out.append(Markup('<a class="wiki" href="{}">{}</a>').format(
                url_for("lesson", slug=target["slug"]), m.group(1)))
        else:
            out.append(escape(m.group(0) if wiki_on else m.group(1)))
        pos = m.end()
    out.append(escape(body[pos:]))
    return Markup("").join(out).replace("\n", Markup("<br>"))


# ---------------------------------------------------------------- visitors

@app.before_request
def identify_visitor():
    """Every visitor gets a random ID. It is the Flagsmith identity, so exposures
    and conversions can be joined, but it holds no name, email or anything else."""
    vid = request.cookies.get(VISITOR_COOKIE, "")
    g.new_visitor = not VISITOR_RE.match(vid)
    g.vid = f"v_{uuid.uuid4().hex}" if g.new_visitor else vid


@app.after_request
def set_visitor_cookie(response):
    if g.get("new_visitor"):
        response.set_cookie(VISITOR_COOKIE, g.vid, max_age=60 * 60 * 24 * 365,
                            httponly=True, samesite="Lax")
    return response


def remembered_name() -> str:
    row = db().execute("SELECT display_name FROM visitors WHERE id = ?", (g.vid,)).fetchone()
    return row["display_name"] if row and row["display_name"] else ""


@app.context_processor
def template_globals():
    return {"app_name": APP_NAME, "lessons": LESSONS, "show_debug": SHOW_DEBUG,
            "visitor_id": g.get("vid")}


# ------------------------------------------------------------------ routes

@app.get("/")
def index():
    counts = dict(db().execute(
        "SELECT lesson_slug, COUNT(*) FROM posts WHERE parent_id IS NULL GROUP BY lesson_slug"))
    return render_template("index.html", counts=counts)


@app.get("/lesson/<slug>")
def lesson(slug):
    lesson = BY_SLUG.get(slug) or abort(404)
    vf = flags.VisitorFlags(g.vid)
    vf.record_exposure()  # this page shows the post form, i.e. the variation

    rows = db().execute(
        "SELECT * FROM posts WHERE lesson_slug = ? ORDER BY created_at, id", (slug,)).fetchall()
    reported = {r["post_id"] for r in db().execute(
        "SELECT post_id FROM reports WHERE reporter_id = ?", (g.vid,))}
    questions, replies = [], {}
    for row in rows:
        post = dict(row)
        post["html"] = post_html(post["body"], vf.wiki_links)
        post["hidden"] = post["report_count"] >= HIDE_AFTER_REPORTS
        post["mine"] = post["visitor_id"] == g.vid
        post["reported_by_me"] = post["id"] in reported
        if post["parent_id"] is None:
            questions.append(post)
        else:
            replies.setdefault(post["parent_id"], []).append(post)
    questions.reverse()  # newest question first, replies stay oldest first

    return render_template(
        "lesson.html", lesson=lesson, content=lesson_html(lesson, vf.wiki_links),
        questions=questions, replies=replies, anonymous_allowed=vf.anonymous_allowed,
        variant=vf.variant, name=remembered_name(), error=request.args.get("error"))


@app.post("/lesson/<slug>/post")
def create_post(slug):
    BY_SLUG.get(slug) or abort(404)
    body = request.form.get("body", "").strip()
    name = request.form.get("display_name", "").strip()
    parent_id = request.form.get("parent_id", type=int)
    # Never trust the form for the variant: ask Flagsmith again for this visitor.
    vf = flags.VisitorFlags(g.vid)
    anonymous = vf.anonymous_allowed and request.form.get("anonymous") == "on"

    error = None
    if not body:
        error = "Write something first."
    elif len(body) > MAX_BODY:
        error = f"Keep it under {MAX_BODY} characters."
    elif not anonymous and not (2 <= len(name) <= 30):
        error = "Add a display name (2 to 30 characters)."
    if parent_id is not None and not db().execute(
            "SELECT 1 FROM posts WHERE id = ? AND lesson_slug = ? AND parent_id IS NULL",
            (parent_id, slug)).fetchone():
        abort(400)
    if error:
        return redirect(url_for("lesson", slug=slug, error=error) + "#ask")

    conn = db()
    cur = conn.execute(
        "INSERT INTO posts (lesson_slug, parent_id, visitor_id, display_name, is_anonymous, body)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (slug, parent_id, g.vid, None if anonymous else name, int(anonymous), body))
    if name:
        conn.execute("INSERT INTO visitors (id, display_name) VALUES (?, ?)"
                     " ON CONFLICT(id) DO UPDATE SET display_name = excluded.display_name",
                     (g.vid, name))
    conn.commit()

    if parent_id is None:
        flags.track_question(g.vid)  # the conversion: this visitor asked a question
    return redirect(url_for("lesson", slug=slug) + f"#post-{cur.lastrowid}")


@app.post("/post/<int:post_id>/report")
def report_post(post_id):
    conn = db()
    post = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone() or abort(404)
    if post["visitor_id"] != g.vid:
        cur = conn.execute("INSERT OR IGNORE INTO reports (post_id, reporter_id) VALUES (?, ?)",
                           (post_id, g.vid))
        if cur.rowcount:
            conn.execute("UPDATE posts SET report_count = report_count + 1 WHERE id = ?", (post_id,))
            conn.commit()
            flags.track_reported(post["visitor_id"])
    return redirect(url_for("lesson", slug=post["lesson_slug"]) + f"#post-{post_id}")


@app.get("/new-visitor")
def new_visitor():
    """Demo helper (debug footer only): forget this browser's ID and start fresh."""
    if not SHOW_DEBUG:
        abort(404)
    response = make_response(redirect(request.referrer or url_for("index")))
    response.delete_cookie(VISITOR_COOKIE)
    return response
