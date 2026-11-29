"""Poledu: political education. Short, balanced lessons on politics and the
subjects underneath it (psychology, ethics, economics, geography), a separate
Discussions section, and a private notes sidebar. The A/B test asks whether
offering "Post anonymously" gets more people to start a discussion.
Flagsmith code is in flags.py.

Run:  .venv/bin/flask --app app run --port 5057
"""
import os
import pathlib
import random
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
MAX_BODY = 4000
MAX_NOTE = 5000
MAX_NOTES = 200
WIKI_RE = re.compile(r"\[\[([^\[\]\n]{1,80})\]\]")
SHOW_DEBUG = os.environ.get("SHOW_DEBUG") == "1"

app = Flask(__name__)


# ---------------------------------------------------------------- database

SCHEMA_VERSION = 3
SCHEMA = """
CREATE TABLE visitors (
    id TEXT PRIMARY KEY,
    display_name TEXT,
    handle TEXT                   -- Reddit-style anonymous username, chosen once
);
CREATE UNIQUE INDEX visitors_handle ON visitors(handle COLLATE NOCASE);
-- A discussion is a post with a title and no parent; replies have a parent.
CREATE TABLE posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER REFERENCES posts(id),
    title TEXT,
    lesson_slug TEXT,             -- optional: the lesson a discussion is about
    visitor_id TEXT NOT NULL,
    display_name TEXT,            -- NULL for anonymous posts: the name is never stored
    is_anonymous INTEGER NOT NULL DEFAULT 0,
    handle TEXT,                  -- set when posted under an anonymous username
    body TEXT NOT NULL,
    report_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE reports (
    post_id INTEGER NOT NULL REFERENCES posts(id),
    reporter_id TEXT NOT NULL,
    PRIMARY KEY (post_id, reporter_id)
);
-- Private notes: only the visitor who wrote them can see them.
CREATE TABLE notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    visitor_id TEXT NOT NULL,
    body TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def init_db() -> None:
    """Create the tables. An older local database (dev data only) is rebuilt."""
    with sqlite3.connect(DB_PATH) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version == SCHEMA_VERSION:
            return
        if version == 2:  # keep existing posts and notes: only add the username columns
            conn.execute("ALTER TABLE visitors ADD COLUMN handle TEXT")
            conn.execute("ALTER TABLE posts ADD COLUMN handle TEXT")
            conn.execute("CREATE UNIQUE INDEX visitors_handle ON visitors(handle COLLATE NOCASE)")
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            return
        for table in ("notes", "reports", "posts", "visitors"):
            conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.executescript(SCHEMA)
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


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


init_db()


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
        subtitle = meta.group(1).strip() if meta else ""
        if meta:
            rest = rest[meta.end():].lstrip()  # shown in the lesson header instead
        subject, _, minutes = subtitle.partition("·")
        lessons.append({"slug": slug, "title": title, "source": rest, "subtitle": subtitle,
                        "subject": subject.strip() or "Lesson", "minutes": minutes.strip(),
                        "subject_key": re.sub(r"[^a-z]+", "-", subject.strip().lower()).strip("-")})
    for i, lesson in enumerate(lessons):
        lesson["number"] = i + 1
        lesson["prev"] = lessons[i - 1] if i > 0 else None
        lesson["next"] = lessons[i + 1] if i + 1 < len(lessons) else None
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
    # "!!! goal|key|warning|question|try "Title"" blocks become styled callout boxes
    return Markup(markdown.markdown(source, extensions=["tables", "admonition"]))


def text_html(body: str, wiki_on: bool) -> Markup:
    """User text (posts, notes): escape every piece, then add [[links]] and line breaks."""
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


def visitor_flags() -> flags.VisitorFlags:
    """One Flagsmith call per request, shared by everything on the page."""
    if "vf" not in g:
        g.vf = flags.VisitorFlags(g.vid)
    return g.vf


def remembered_name() -> str:
    row = db().execute("SELECT display_name FROM visitors WHERE id = ?", (g.vid,)).fetchone()
    return row["display_name"] if row and row["display_name"] else ""


HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
_ADJ = ["quiet", "curious", "honest", "calm", "careful", "brave", "patient", "thoughtful", "open", "steady"]
_NOUN = ["otter", "owl", "heron", "fox", "lynx", "badger", "falcon", "panda", "robin", "tortoise"]


def my_handle() -> str:
    """This visitor's anonymous username, once they've used one ('' before that)."""
    row = db().execute("SELECT handle FROM visitors WHERE id = ?", (g.vid,)).fetchone()
    return row["handle"] if row and row["handle"] else ""


_LOOKALIKE = str.maketrans({"0": "o", "1": "l", "i": "l", "3": "e", "5": "s",
                            "_": None, " ": None, "-": None, ".": None})


def handle_key(name: str) -> str:
    """Usernames that look alike share a key, so 'curious_0wl' and 'CuriousOwl'
    count as the same name as 'curious_owl'. This stops impersonation."""
    return name.lower().removeprefix("u/").translate(_LOOKALIKE)


def handle_taken(handle: str) -> bool:
    """True if another visitor already owns this username, or one that looks like it."""
    key = handle_key(handle)
    rows = db().execute("SELECT handle FROM visitors WHERE handle IS NOT NULL AND id != ?", (g.vid,))
    return any(handle_key(r["handle"]) == key for r in rows)


def name_impersonates_handle(name: str) -> bool:
    """A display name may not pose as an anonymous username: no 'u/...' names,
    and no name that matches (or looks like) any claimed username."""
    if name.lower().startswith("u/"):
        return True
    return handle_taken(name) or (my_handle() and handle_key(name) == handle_key(my_handle()))


def suggest_handle() -> str:
    rng = random.Random(g.vid)  # stable suggestion for this visitor
    for _ in range(20):
        h = f"{rng.choice(_ADJ)}_{rng.choice(_NOUN)}{rng.randint(10, 99)}"
        if not handle_taken(h):
            return h
    return f"user_{uuid.uuid4().hex[:8]}"


def my_notes() -> list[dict]:
    wiki_on = visitor_flags().wiki_links
    rows = db().execute("SELECT * FROM notes WHERE visitor_id = ? ORDER BY updated_at DESC, id DESC",
                        (g.vid,)).fetchall()
    return [dict(r, html=text_html(r["body"], wiki_on)) for r in rows]


@app.context_processor
def template_globals():
    vf = visitor_flags()
    return {"app_name": APP_NAME, "lessons": LESSONS, "by_slug": BY_SLUG,
            "show_debug": SHOW_DEBUG, "visitor_id": g.get("vid"),
            "variant": vf.variant, "anonymous_allowed": vf.anonymous_allowed,
            "anonymity_mode": vf.anonymity_mode,
            "notes_enabled": vf.notes, "section": g.get("section", "")}


# ----------------------------------------------------------------- lessons

@app.get("/")
def index():
    g.section = "lessons"
    counts = dict(db().execute(
        "SELECT lesson_slug, COUNT(*) FROM posts WHERE parent_id IS NULL AND lesson_slug IS NOT NULL"
        " GROUP BY lesson_slug"))
    return render_template("index.html", counts=counts, notes=my_notes())


@app.get("/lesson/<slug>")
def lesson(slug):
    g.section = "lessons"
    lesson = BY_SLUG.get(slug) or abort(404)
    vf = visitor_flags()
    vf.record_exposure()  # the "Start a discussion" button shows the variation
    return render_template(
        "lesson.html", lesson=lesson, content=lesson_html(lesson, vf.wiki_links),
        discussions=list_discussions(lesson_slug=slug), notes=my_notes())


# ------------------------------------------------------------- discussions

def list_discussions(lesson_slug=None) -> list[dict]:
    sql = """
        SELECT p.*, COUNT(r.id) AS reply_count,
               COALESCE(MAX(r.created_at), p.created_at) AS last_activity
        FROM posts p LEFT JOIN posts r ON r.parent_id = p.id
        WHERE p.parent_id IS NULL {where}
        GROUP BY p.id ORDER BY last_activity DESC, p.id DESC"""
    if lesson_slug:
        rows = db().execute(sql.format(where="AND p.lesson_slug = ?"), (lesson_slug,)).fetchall()
    else:
        rows = db().execute(sql.format(where="")).fetchall()
    out = []
    for row in rows:
        d = dict(row)
        d["hidden"] = d["report_count"] >= HIDE_AFTER_REPORTS
        plain = WIKI_RE.sub(lambda m: m.group(1), d["body"])
        d["excerpt"] = plain[:180] + ("…" if len(plain) > 180 else "")
        out.append(d)
    return out


def author_from_form(vf: flags.VisitorFlags) -> dict:
    """Who is posting, as {'posted_as', 'name', 'handle', 'error'}.

    posted_as is 'name' (display name shown), 'anonymous' (shown as Anonymous)
    or 'username' (Reddit-style anonymous username). The experiment group and
    the anonymity mode come from Flagsmith, never from the form, so a hand-made
    request can't post anonymously from the control group."""
    name = request.form.get("display_name", "").strip()
    hidden = vf.anonymous_allowed and request.form.get("anonymous") == "on"
    a = {"posted_as": "name", "name": name, "handle": "", "error": None}
    if not hidden:
        if not (2 <= len(name) <= 30):
            a["error"] = "Add a display name (2 to 30 characters)."
        elif name_impersonates_handle(name):
            a["error"] = "That display name looks like someone's anonymous username. Please use your own name."
        return a
    if vf.anonymity_mode == "anonymous":
        a["posted_as"] = "anonymous"
        return a
    # username mode: reuse the visitor's username, or claim the one they typed
    a["posted_as"] = "username"
    a["handle"] = my_handle() or request.form.get("handle", "").strip()
    if not my_handle():
        if not HANDLE_RE.match(a["handle"]):
            a["error"] = "Pick a username: 3 to 20 letters, numbers or _."
        elif handle_taken(a["handle"]):
            a["error"] = f"u/{a['handle']} is taken or too similar to an existing username. Try another."
    return a


def save_author(a: dict) -> None:
    """Remember the display name, and claim the username the first time it's used."""
    if a["posted_as"] == "name" and a["name"]:
        db().execute("INSERT INTO visitors (id, display_name) VALUES (?, ?)"
                     " ON CONFLICT(id) DO UPDATE SET display_name = excluded.display_name",
                     (g.vid, a["name"]))
    if a["posted_as"] == "username" and not my_handle():
        db().execute("INSERT INTO visitors (id, handle) VALUES (?, ?)"
                     " ON CONFLICT(id) DO UPDATE SET handle = excluded.handle",
                     (g.vid, a["handle"]))


def author_columns(a: dict) -> tuple:
    """(display_name, is_anonymous, handle) for the posts table. The real display
    name is never stored on an anonymous or username post."""
    if a["posted_as"] == "name":
        return a["name"], 0, None
    return None, 1, (a["handle"] if a["posted_as"] == "username" else None)


def form_context() -> dict:
    return {"name": remembered_name(), "handle": my_handle(), "handle_suggestion": suggest_handle()}


@app.get("/discussions")
def discussions():
    g.section = "discussions"
    slug = request.args.get("lesson") or None
    if slug and slug not in BY_SLUG:
        abort(404)
    visitor_flags().record_exposure()
    return render_template("discussions.html", discussions=list_discussions(slug),
                           current_lesson=slug, notes=my_notes())


@app.get("/discussions/new")
def new_discussion():
    g.section = "discussions"
    visitor_flags().record_exposure()
    return render_template("new_discussion.html", notes=my_notes(), **form_context(),
                           form={"lesson": request.args.get("lesson", "")}, error=None)


@app.post("/discussions")
def create_discussion():
    g.section = "discussions"
    vf = visitor_flags()
    title = request.form.get("title", "").strip()
    body = request.form.get("body", "").strip()
    slug = request.form.get("lesson") or None
    a = author_from_form(vf)
    if slug and slug not in BY_SLUG:
        abort(400)
    error = a["error"]
    if not (5 <= len(title) <= 120):
        error = "Give it a title (5 to 120 characters)."
    elif not body or len(body) > MAX_BODY:
        error = f"Write your post (up to {MAX_BODY} characters)."
    if error:
        form = {"title": title, "body": body, "lesson": slug or "",
                "anonymous": a["posted_as"] != "name"}
        ctx = form_context() | {"name": a["name"] or remembered_name()}
        if a["handle"] and not my_handle():
            ctx["handle_suggestion"] = a["handle"]
        return render_template("new_discussion.html", notes=my_notes(), **ctx,
                               form=form, error=error), 400

    conn = db()
    cur = conn.execute(
        "INSERT INTO posts (title, lesson_slug, visitor_id, display_name, is_anonymous, handle, body)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (title, slug, g.vid, *author_columns(a), body))
    save_author(a)
    conn.commit()
    # the conversion: this visitor started a discussion
    flags.track_question(g.vid, posted_as=a["posted_as"])
    return redirect(url_for("discussion", post_id=cur.lastrowid))


@app.get("/discussions/<int:post_id>")
def discussion(post_id):
    g.section = "discussions"
    vf = visitor_flags()
    conn = db()
    root = conn.execute("SELECT * FROM posts WHERE id = ? AND parent_id IS NULL",
                        (post_id,)).fetchone() or abort(404)
    rows = [root] + conn.execute("SELECT * FROM posts WHERE parent_id = ? ORDER BY created_at, id",
                                 (post_id,)).fetchall()
    reported = {r["post_id"] for r in conn.execute(
        "SELECT post_id FROM reports WHERE reporter_id = ?", (g.vid,))}
    posts = []
    for row in rows:
        p = dict(row)
        p["html"] = text_html(p["body"], vf.wiki_links)
        p["hidden"] = p["report_count"] >= HIDE_AFTER_REPORTS
        p["mine"] = p["visitor_id"] == g.vid
        p["reported_by_me"] = p["id"] in reported
        posts.append(p)
    vf.record_exposure()  # the reply form shows the variation
    return render_template("discussion.html", thread=posts[0], replies=posts[1:],
                           notes=my_notes(), **form_context(),
                           error=request.args.get("error"))


@app.post("/discussions/<int:post_id>/reply")
def reply(post_id):
    conn = db()
    conn.execute("SELECT 1 FROM posts WHERE id = ? AND parent_id IS NULL",
                 (post_id,)).fetchone() or abort(404)
    body = request.form.get("body", "").strip()
    a = author_from_form(visitor_flags())
    error = a["error"]
    if not body or len(body) > MAX_BODY:
        error = f"Write your reply (up to {MAX_BODY} characters)."
    if error:
        return redirect(url_for("discussion", post_id=post_id, error=error) + "#reply")
    cur = conn.execute(
        "INSERT INTO posts (parent_id, visitor_id, display_name, is_anonymous, handle, body)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (post_id, g.vid, *author_columns(a), body))
    save_author(a)
    conn.commit()
    return redirect(url_for("discussion", post_id=post_id) + f"#post-{cur.lastrowid}")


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
    thread_id = post["parent_id"] or post["id"]
    return redirect(url_for("discussion", post_id=thread_id) + f"#post-{post_id}")


# ------------------------------------------------------------------- notes

def notes_response():
    """The notes sidebar updates in place via fetch(); without JavaScript, go back."""
    if request.headers.get("X-Requested-With") == "fetch":
        return render_template("_notes.html", notes=my_notes())
    return redirect(request.referrer or url_for("index"))


def require_notes():
    if not visitor_flags().notes:
        abort(404)


@app.post("/notes")
def create_note():
    require_notes()
    body = request.form.get("body", "").strip()[:MAX_NOTE]
    count = db().execute("SELECT COUNT(*) FROM notes WHERE visitor_id = ?", (g.vid,)).fetchone()[0]
    if body and count < MAX_NOTES:
        db().execute("INSERT INTO notes (visitor_id, body) VALUES (?, ?)", (g.vid, body))
        db().commit()
    return notes_response()


@app.post("/notes/<int:note_id>")
def update_note(note_id):
    require_notes()
    body = request.form.get("body", "").strip()[:MAX_NOTE]
    if body:
        db().execute("UPDATE notes SET body = ?, updated_at = datetime('now')"
                     " WHERE id = ? AND visitor_id = ?", (body, note_id, g.vid))
        db().commit()
    return notes_response()


@app.post("/notes/<int:note_id>/delete")
def delete_note(note_id):
    require_notes()
    db().execute("DELETE FROM notes WHERE id = ? AND visitor_id = ?", (note_id, g.vid))
    db().commit()
    return notes_response()


# -------------------------------------------------------------------- misc

@app.get("/new-visitor")
def new_visitor():
    """Demo helper (debug footer only): forget this browser's ID and start fresh."""
    if not SHOW_DEBUG:
        abort(404)
    response = make_response(redirect(url_for("index")))
    response.delete_cookie(VISITOR_COOKIE)
    return response
