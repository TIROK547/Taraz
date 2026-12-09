"""Local web app for page-cited tender review."""

import fcntl
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from io import BytesIO
from pathlib import Path
from shutil import rmtree
from tempfile import mkdtemp
from threading import Lock, Thread, current_thread

from flask import Flask, abort, redirect, render_template, request, send_from_directory, url_for
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .review import DIFFERENCE, MISSING, REVIEW, Page, mark_changes, review
from .samples import BUNDLED, SAMPLE_CASES, SAMPLE_INFO


MAX_BYTES = 25_000_000
MAX_PAGES = 50
MAX_FILES = 10
ROLES = ("buyer", "seller", "amendment")
REPORT_CASE = "coalesce(json_extract(report, '$.case_id'), id)"
TOO_LARGE = "حداکثر ۱۰ فایل و مجموعاً ۲۵ مگابایت بارگذاری کنید."
INVALID_PDF = "فایل «{}» باز نشد. یک PDF سالم و بدون رمز انتخاب کنید."


class ReviewError(ValueError):
    pass


def extract_pages(folder, data):
    pages = {role: [] for role in ROLES}
    unreadable = []
    count = 0
    file_error = (PyPdfError, ValueError, RecursionError, KeyError, TypeError)
    for file_id, (role, name) in enumerate(zip(data["roles"], data["files"])):
        try:
            reader = PdfReader(BytesIO((folder / f"{file_id}.pdf").read_bytes()))
            if reader.is_encrypted or not reader.pages:
                raise ValueError("Encrypted or empty PDF")
            count += len(reader.pages)
        except file_error:
            raise ReviewError(INVALID_PDF.format(name)) from None
        if count > MAX_PAGES:
            raise ReviewError("مجموع فایل‌ها باید حداکثر ۵۰ صفحه باشد.")
        try:
            for number, page in enumerate(reader.pages, 1):
                try:
                    content = page.extract_text().strip()
                except file_error:
                    content = ""
                if any(char.isalpha() for char in content):
                    pages[role].append(Page(file_id, number, content))
                else:
                    unreadable.append({"file": file_id, "number": number})
        except file_error:
            raise ReviewError(INVALID_PDF.format(name)) from None
    return pages, unreadable, count


def analyze(folder, data, previous):
    pages, unreadable, count = extract_pages(folder, data)
    seller_files = [(i, data["files"][i]) for i, role in enumerate(data["roles"]) if role == "seller"]
    findings = review(pages["buyer"], pages["seller"], seller_files=seller_files, amendments=pages["amendment"])
    for page in unreadable:
        if data["roles"][page["file"]] == "amendment":
            citation = {**page, "quote": ""}
            findings.append({
                "key": ["unreadable_amendment", page["file"], page["number"]],
                "title": "صفحهٔ ناخوانای اصلاحیه", "status": REVIEW,
                "detail": "اثر این صفحه از اصلاحیه قابل تعیین نیست.",
                "buyer": [citation], "seller": [],
            })
    unreadable_amendments = [f["buyer"][0] for f in findings if f["key"][0] == "unreadable_amendment"]
    for row in findings:
        for role in ("buyer", "seller"):
            row[role] = [
                item if isinstance(item, dict) else
                {"file": item.page.file, "number": item.page.number, "quote": item.quote}
                for item in row[role]
            ]
        if unreadable_amendments and row["key"][0] != "unreadable_amendment":
            row["status"] = REVIEW
            row["detail"] = "اثر صفحهٔ ناخوانای اصلاحیه بر این بند روشن نیست."
            row["buyer"].extend(unreadable_amendments)
    mark_changes(findings, previous.get("findings", []))
    priority = {DIFFERENCE: 0, MISSING: 0, REVIEW: 1}
    findings.sort(key=lambda finding: priority.get(finding["status"], 2))
    return {**data, "page_count": count, "unreadable": unreadable, "findings": findings,
            "rules_version": 3}


def create_app():
    app = Flask(__name__)
    trusted_hosts = ["localhost", "127.0.0.1", "[::1]"]
    if trusted_host := os.environ.get("HAMSAZ_TRUSTED_HOST"):
        trusted_hosts.append(trusted_host)
    public_host = os.environ.get("HAMSAZ_PUBLIC_HOST", "").strip().lower()
    if public_host:
        trusted_hosts.append(public_host)
    app.config.update(
        TRUSTED_HOSTS=trusted_hosts,
        MAX_CONTENT_LENGTH=MAX_BYTES + 32_768,
        MAX_FORM_PARTS=MAX_FILES + 2,
    )
    root = Path(os.environ.get("HAMSAZ_DATA_DIR") or app.instance_path).resolve()
    uploads = root / "runs"
    uploads.mkdir(parents=True, exist_ok=True)
    samples = root / "samples"
    database = root / "reports.sqlite3"
    worker_guard = Lock()
    worker = None

    @contextmanager
    def connect(write=False):
        with closing(sqlite3.connect(database)) as db, db:
            if write:
                db.execute("PRAGMA secure_delete = ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    with connect(write=True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS reports
                      (id TEXT PRIMARY KEY, created TEXT NOT NULL, title TEXT NOT NULL, report TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS jobs
                      (id TEXT PRIMARY KEY, created TEXT NOT NULL, title TEXT NOT NULL,
                       case_id TEXT NOT NULL, data TEXT NOT NULL, error TEXT)""")
        db.execute("CREATE TABLE IF NOT EXISTS deletions (id TEXT PRIMARY KEY)")
        if not any(column[1] == "failed" for column in db.execute("PRAGMA table_info(deletions)")):
            db.execute("ALTER TABLE deletions ADD COLUMN failed INTEGER NOT NULL DEFAULT 0")
        registered = {row[0] for row in db.execute(
            "SELECT id FROM reports UNION SELECT id FROM jobs UNION SELECT id FROM deletions"
        )}
        # A stopped upload may leave files from before its job transaction committed.
        for folder in uploads.glob("review-*"):
            if folder.name not in registered and folder.is_dir() and not folder.is_symlink():
                try:
                    rmtree(folder)
                except OSError:
                    app.logger.error("Could not remove interrupted upload %s", folder.name)

    def history(db, case_id):
        return db.execute(
            f"SELECT id, created, title FROM reports WHERE {REPORT_CASE} = ? ORDER BY rowid DESC",
            (case_id,),
        ).fetchall()

    def drain():
        nonlocal worker
        try:
            # One local processor per directory. The kernel releases this lock after an interruption.
            with (root / "worker.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                while True:
                    with worker_guard, connect() as db:
                        deletions = db.execute("SELECT id FROM deletions WHERE failed = 0").fetchall()
                        job = db.execute(
                            "SELECT id, created, title, data FROM jobs WHERE error IS NULL ORDER BY rowid LIMIT 1"
                        ).fetchone()
                        if not deletions and not job:
                            worker = None
                            return
                    for (run,) in deletions:
                        folder = uploads / run
                        try:
                            try:
                                rmtree(folder)
                            except FileNotFoundError:
                                if folder.exists():
                                    raise
                        except OSError:
                            app.logger.error("Could not remove report files for %s", run)
                            with connect(write=True) as db:
                                db.execute("UPDATE deletions SET failed = 1 WHERE id = ?", (run,))
                            continue
                        with connect(write=True) as db:
                            db.execute("DELETE FROM deletions WHERE id = ?", (run,))
                    if not job:
                        continue
                    run, created, title, raw = job
                    try:
                        data = json.loads(raw)
                        with connect() as db:
                            parent = db.execute("SELECT report FROM reports WHERE id = ?", (data.get("parent"),)).fetchone()
                        result = analyze(uploads / run, data, json.loads(parent[0]) if parent else {})
                        with connect(write=True) as db:
                            db.execute("INSERT INTO reports VALUES (?, ?, ?, ?)",
                                       (run, created, title, json.dumps(result, ensure_ascii=False)))
                            db.execute("DELETE FROM jobs WHERE id = ?", (run,))
                    except ReviewError as error:
                        with connect(write=True) as db:
                            db.execute("UPDATE jobs SET error = ? WHERE id = ?", (str(error), run))
                    except Exception as error:
                        app.logger.error("Review %s failed (%s)", run, type(error).__name__)
                        with connect(write=True) as db:
                            db.execute("UPDATE jobs SET error = ? WHERE id = ?",
                                       ("پردازش ناموفق بود. دوباره تلاش کنید.", run))
        except (OSError, sqlite3.Error) as error:
            app.logger.error("Review worker could not access stored files (%s)", type(error).__name__)
        finally:
            with worker_guard:
                # The idle worker may already have handed off to a newly started thread.
                if worker is current_thread():
                    worker = None

    def wake_worker():
        nonlocal worker
        with worker_guard:
            if worker is None:
                worker = Thread(target=drain, daemon=True)
                worker.start()

    @app.template_filter("fa")
    def persian_digits(value):
        return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

    def sample_path(name):
        downloaded = samples / name
        return downloaded if downloaded.is_file() else BUNDLED / name

    def show(**context):
        with connect() as db:
            recent = db.execute(
                """SELECT id, created, title FROM (
                    SELECT id, created, title FROM reports
                    UNION ALL SELECT id, created, title FROM jobs
                ) ORDER BY created DESC LIMIT 5"""
            ).fetchall()
        return render_template("review.html", sample_cases=SAMPLE_CASES, sample_info=SAMPLE_INFO, recent=recent,
                               sample_files={name for _, files in SAMPLE_CASES.values()
                                             for _, name, _ in files if sample_path(name).is_file()},
                               **context)

    def same_site():
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)
        expected_origin = request.host_url.rstrip("/")
        if public_host and request.host.lower() in (public_host, f"{public_host}:443"):
            expected_origin = f"https://{public_host}"
        if request.origin and request.origin.rstrip("/") != expected_origin:
            abort(403)

    @app.get("/")
    def index():
        return show()

    @app.get("/archive")
    def archive():
        with connect() as db:
            records = db.execute(
                """SELECT id, created, title FROM reports UNION ALL
                   SELECT id, created, title FROM jobs ORDER BY created DESC"""
            ).fetchall()
            deletions = db.execute("SELECT id, failed FROM deletions ORDER BY rowid").fetchall()
        return show(recent_archive=records, deletions=deletions)

    @app.get("/samples/<case>/<int:file_id>.pdf")
    def sample_pdf(case, file_id):
        if case not in SAMPLE_CASES or file_id >= len(SAMPLE_CASES[case][1]):
            abort(404)
        _, name, _ = SAMPLE_CASES[case][1][file_id]
        return send_from_directory(sample_path(name).parent, name, mimetype="application/pdf")

    @app.get("/about")
    def about():
        return render_template("about.html", title="درباره و راهنما")

    @app.errorhandler(413)
    def too_large(_error):
        return show(error=TOO_LARGE), 413

    @app.post("/review")
    @app.post("/runs/<parent>/versions")
    def run_review(parent=None):
        same_site()
        sample_id = None
        if parent is None and request.form.get("mode") == "demo":
            sample_id = request.form.get("sample", "sarooj")
            if sample_id not in SAMPLE_CASES:
                abort(404)
            sample_title, sample_sources = SAMPLE_CASES[sample_id]
            try:
                documents = [(role, name, sample_path(name).read_bytes()) for role, name, _ in sample_sources]
            except FileNotFoundError:
                return show(error="فایل‌های این پروندهٔ نمونه هنوز کامل نیستند."), 400
        else:
            files = [(role, file) for role in ROLES for file in request.files.getlist(role) if file.filename]
            documents = [(role, file.filename, file.read()) for role, file in files]
        roles = {role for role, _, _ in documents}
        if parent is None and roles != {"buyer", "seller"}:
            return show(error="برای هر طرف دست‌کم یک PDF انتخاب کنید."), 400
        if parent is not None and roles not in ({"seller"}, {"amendment"}):
            return show(error="فایل‌های نسخهٔ فروشنده یا اصلاحیهٔ خریدار را انتخاب کنید."), 400
        for _, name, data in documents:
            if not data.startswith(b"%PDF-"):
                return show(error=INVALID_PDF.format(name)), 400

        run = None
        try:
            with connect(write=True) as db:
                if parent:
                    row = db.execute("SELECT title, report FROM reports WHERE id = ?", (parent,)).fetchone()
                    if row is None:
                        abort(404)
                    title, saved = row[0], json.loads(row[1])
                    case_id = saved.get("case_id", parent)
                    if history(db, case_id)[0][0] != parent or db.execute(
                        "SELECT 1 FROM jobs WHERE case_id = ? AND error IS NULL", (case_id,)
                    ).fetchone():
                        raise ReviewError("نسخهٔ تازه را از آخرین گزارش پرونده اضافه کنید.")
                    carried = [(role, saved["files"][i], uploads / parent / f"{i}.pdf")
                               for i, role in enumerate(saved["roles"]) if role != "seller" or "seller" not in roles]
                    documents = carried + documents
                else:
                    title = sample_title if sample_id is not None else documents[0][1]
                    case_id = None
                if len(documents) > MAX_FILES or sum(
                    data.stat().st_size if isinstance(data, Path) else len(data) for _, _, data in documents
                ) > MAX_BYTES:
                    raise ReviewError(TOO_LARGE)
                run = Path(mkdtemp(prefix="review-", dir=uploads))
                for file_id, (_, _, data) in enumerate(documents):
                    (run / f"{file_id}.pdf").write_bytes(data.read_bytes() if isinstance(data, Path) else data)
                data = {
                    "case_id": case_id or run.name, "parent": parent,
                    "demo": sample_id is not None, "sample_id": sample_id,
                    "files": [name for _, name, _ in documents],
                    "roles": [role for role, _, _ in documents],
                }
                created = datetime.now().astimezone().isoformat(timespec="microseconds")
                db.execute("INSERT INTO jobs VALUES (?, ?, ?, ?, ?, NULL)",
                           (run.name, created, title, data["case_id"], json.dumps(data, ensure_ascii=False)))
        except ReviewError as error:
            return show(error=str(error)), 413 if str(error) == TOO_LARGE else 409
        except (OSError, sqlite3.Error):
            if run is not None:
                rmtree(run, ignore_errors=True)
            raise
        wake_worker()
        return redirect(url_for("report_page", run=run.name, progress=request.args.get("progress")), code=303)

    @app.get("/runs/<run>")
    def report_page(run):
        with connect() as db:
            row = db.execute("SELECT title, created, report FROM reports WHERE id = ?", (run,)).fetchone()
            if row:
                report = json.loads(row[2])
                versions = history(db, report.get("case_id", run))
            else:
                job = db.execute("SELECT title, error FROM jobs WHERE id = ?", (run,)).fetchone()
        if request.method == "GET" and request.args.get("progress") == "1" and (row or job):
            return show(title=(row or job)[0], run=run, pending=True), 202
        if row:
            return show(title=row[0], created=row[1], run=run, versions=versions, **report)
        if job:
            if not job[1]:
                wake_worker()
            return show(title=job[0], run=run, pending=not job[1], job_error=job[1]), 202 if not job[1] else 200
        abort(404)

    @app.post("/runs/<run>/retry")
    def retry(run):
        same_site()
        with connect(write=True) as db:
            job = db.execute("SELECT case_id, data, error FROM jobs WHERE id = ?", (run,)).fetchone()
            if not job:
                abort(404)
            case_id, data, error = job
            if error:
                versions = history(db, case_id)
                parent = json.loads(data)["parent"]
                if (parent and (not versions or versions[0][0] != parent)) or db.execute(
                    "SELECT 1 FROM jobs WHERE case_id = ? AND error IS NULL", (case_id,)
                ).fetchone():
                    abort(409)
                db.execute("UPDATE jobs SET error = NULL WHERE id = ?", (run,))
        wake_worker()
        return redirect(url_for("report_page", run=run, progress=request.args.get("progress")), code=303)

    @app.post("/runs/<run>/delete")
    def delete(run):
        same_site()
        if request.form.get("confirm") != "on":
            abort(400)
        with connect(write=True) as db:
            row = db.execute(f"SELECT {REPORT_CASE} FROM reports WHERE id = ?", (run,)).fetchone()
            job = db.execute("SELECT case_id, error FROM jobs WHERE id = ?", (run,)).fetchone()
            if row is None and job is None:
                abort(404)
            case_id = row[0] if row else job[0]
            jobs = db.execute("SELECT id, error FROM jobs WHERE case_id = ?", (case_id,)).fetchall()
            if any(error is None for _, error in jobs):
                abort(409)
            if request.form.get("scope") == "case":
                runs = [version[0] for version in history(db, case_id)] + [id_ for id_, _ in jobs]
            else:
                runs = [run]
            ids = [(id_,) for id_ in runs]
            db.executemany("INSERT INTO deletions (id) VALUES (?)", ids)
            db.executemany("DELETE FROM reports WHERE id = ?", ids)
            db.executemany("DELETE FROM jobs WHERE id = ?", ids)
        wake_worker()
        return redirect(url_for("archive"), code=303)

    @app.post("/runs/<run>/retry-delete")
    def retry_delete(run):
        same_site()
        with connect(write=True) as db:
            if not db.execute("UPDATE deletions SET failed = 0 WHERE id = ? AND failed = 1", (run,)).rowcount:
                abort(404)
        wake_worker()
        return redirect(url_for("archive"), code=303)

    @app.get("/runs/<run>/<int:file_id>.pdf")
    def pdf(run, file_id):
        with connect() as db:
            if not db.execute("SELECT 1 FROM reports WHERE id = ?", (run,)).fetchone():
                abort(404)
        return send_from_directory(uploads, f"{run}/{file_id}.pdf", mimetype="application/pdf")

    wake_worker()
    return app
