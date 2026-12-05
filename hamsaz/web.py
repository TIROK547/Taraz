"""Local web app for the public-document warranty prototype."""

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from shutil import rmtree
from io import BytesIO
from pathlib import Path
from tempfile import mkdtemp

from flask import Flask, abort, redirect, render_template, request, send_from_directory, url_for
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .review import Page, review
from .samples import SAMPLES


MAX_BYTES = 25_000_000
MAX_PAGES = 50
MAX_FILES = 10


def create_app():
    app = Flask(__name__)
    app.config.update(
        TRUSTED_HOSTS=["localhost", "127.0.0.1", "[::1]"],
        MAX_CONTENT_LENGTH=MAX_BYTES + 32_768,
        MAX_FORM_PARTS=MAX_FILES + 2,
    )
    root = Path(os.environ.get("HAMSAZ_DATA_DIR") or app.instance_path).resolve()
    uploads = root / "runs"
    uploads.mkdir(parents=True, exist_ok=True)
    samples = Path(app.instance_path) / "samples"

    database = root / "reports.sqlite3"
    with closing(sqlite3.connect(database)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS reports
                      (id TEXT PRIMARY KEY, created TEXT NOT NULL, title TEXT NOT NULL, report TEXT NOT NULL)""")
        db.commit()

    @app.template_filter("fa")
    def persian_digits(value):
        return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

    def show(**context):
        with closing(sqlite3.connect(database)) as db:
            recent = db.execute(
                "SELECT id, created, title FROM reports ORDER BY rowid DESC LIMIT 5"
            ).fetchall()
        return render_template(
            "review.html",
            demo_ready=all((samples / name).is_file() for _, name, _ in SAMPLES),
            sources=SAMPLES, recent=recent,
            **context,
        )

    @app.get("/")
    def index():
        return show()

    @app.get("/about")
    def about():
        return render_template("about.html", title="درباره و راهنما")

    @app.errorhandler(413)
    def too_large(_error):
        return show(error="حداکثر ۱۰ فایل و مجموعاً ۲۵ مگابایت بارگذاری کنید."), 413

    @app.post("/review")
    def run_review():
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)
        demo = request.form.get("mode") == "demo"
        if demo:
            try:
                documents = [(role, name, (samples / name).read_bytes()) for role, name, _ in SAMPLES]
            except FileNotFoundError:
                return show(error="ابتدا نمونه‌های عمومی را دانلود کنید."), 400
        else:
            files = [(role, file) for role in ("buyer", "seller") for file in request.files.getlist(role) if file.filename]
            if len(files) > MAX_FILES:
                return too_large(None)
            documents = [(role, file.filename, file.read()) for role, file in files]
        if {role for role, _, _ in documents} != {"buyer", "seller"}:
            return show(error="برای هر طرف دست‌کم یک PDF انتخاب کنید."), 400
        if sum(len(data) for _, _, data in documents) > MAX_BYTES:
            return too_large(None)

        pages = {"buyer": [], "seller": []}
        unreadable = []
        count = 0
        for file_id, (role, name, data) in enumerate(documents):
            try:
                if not data.startswith(b"%PDF-"):
                    raise ValueError("Missing PDF header")
                reader = PdfReader(BytesIO(data))
                if reader.is_encrypted or not reader.pages:
                    raise ValueError("Encrypted or empty PDF")
                count += len(reader.pages)
                if count > MAX_PAGES:
                    return show(error="مجموع فایل‌ها باید حداکثر ۵۰ صفحه باشد."), 400
                for number, page in enumerate(reader.pages, 1):
                    try:
                        content = page.extract_text().strip()
                    except (PyPdfError, ValueError):
                        content = ""
                    if not any(char.isalpha() for char in content):
                        unreadable.append(Page(file_id, number, ""))
                    else:
                        pages[role].append(Page(file_id, number, content))
            except (PyPdfError, ValueError, RecursionError, KeyError, TypeError):
                return show(error=f"فایل «{name}» باز نشد. یک PDF سالم و بدون رمز انتخاب کنید."), 400

        findings = review(pages["buyer"], pages["seller"])
        # Keep report snapshots small. Only cited passages need to survive extraction.
        for finding in findings:
            for role in ("buyer", "seller"):
                finding[role] = [
                    {"file": item.page.file, "number": item.page.number, "quote": item.quote}
                    for item in finding[role]
                ]
        priority = {"اختلاف در متن": 0, "نیاز به بررسی": 1}
        findings.sort(key=lambda finding: priority.get(finding["status"], 2))
        title = "مناقصهٔ ساروج بوشهر" if demo else documents[0][1]
        created = datetime.now().astimezone().isoformat(timespec="seconds")
        report = {
            "demo": demo, "files": [name for _, name, _ in documents],
            "roles": [role for role, _, _ in documents], "page_count": count,
            "unreadable": [{"file": p.file, "number": p.number} for p in unreadable],
            "findings": findings,
        }
        run = Path(mkdtemp(prefix="review-", dir=uploads))
        try:
            for file_id, (_, _, data) in enumerate(documents):
                (run / f"{file_id}.pdf").write_bytes(data)
            with closing(sqlite3.connect(database)) as db:
                db.execute("INSERT INTO reports VALUES (?, ?, ?, ?)",
                           (run.name, created, title, json.dumps(report, ensure_ascii=False)))
                db.commit()
        except (OSError, sqlite3.Error):
            rmtree(run, ignore_errors=True)
            raise
        return redirect(url_for("report_page", run=run.name), code=303)

    @app.get("/runs/<run>")
    def report_page(run):
        with closing(sqlite3.connect(database)) as db:
            row = db.execute("SELECT title, created, report FROM reports WHERE id = ?", (run,)).fetchone()
        if row is None:
            abort(404)
        return show(title=row[0], created=row[1], run=run, **json.loads(row[2]))

    @app.get("/runs/<run>/<int:file_id>.pdf")
    def pdf(run, file_id):
        return send_from_directory(uploads, f"{run}/{file_id}.pdf", mimetype="application/pdf")

    return app
