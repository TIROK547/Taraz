import json
import os
import sqlite3
import time
import unittest
from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from hamsaz.web import create_app
from hamsaz.samples import SAMPLE_CASES


def pdf(*pages):
    writer = PdfWriter()
    for lines in pages:
        page = writer.add_blank_page(612, 792)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        content = DecodedStreamObject()
        body = "\n".join(f"0 -20 Td <{line.encode('ascii').hex()}> Tj" for line in lines.splitlines())
        content.set_data(f"BT /F1 12 Tf 50 750 Td\n{body}\nET".encode())
        page.replace_contents(content)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class ReviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        env = patch.dict(os.environ, {"HAMSAZ_DATA_DIR": directory.name})
        env.start()
        self.addCleanup(env.stop)
        self.app = create_app()
        self.app.testing = True
        self.client = self.app.test_client()

    def upload(self, path, **files):
        streams = {role: [(BytesIO(data), name) for name, data in docs] for role, docs in files.items()}
        with self.client as client:
            response = client.post(path, data=streams)
            response.request.input_stream.close()
        self.assertEqual(response.status_code, 303, response.get_data(as_text=True))
        return response.location

    def test_lan_host_must_be_explicitly_trusted(self):
        url = "http://192.0.2.10:32774"
        self.assertEqual(self.client.get("/", base_url=url).status_code, 400)
        with patch.dict(os.environ, {"HAMSAZ_TRUSTED_HOST": "192.0.2.10"}):
            client = create_app().test_client()
            self.assertEqual(client.get("/", base_url=url).status_code, 200)
            self.assertEqual(client.get("/", base_url="http://192.0.2.20").status_code, 400)

    def test_https_public_origin_works_through_an_http_proxy(self):
        public = "mvp.tirok.ir"
        with patch.dict(os.environ, {"HAMSAZ_PUBLIC_HOST": public, "HAMSAZ_TRUSTED_HOST": "192.0.2.10"}):
            client = create_app().test_client()
            self.assertEqual(client.get("/", base_url=f"http://{public}").status_code, 200)
            self.assertEqual(client.get("/", base_url="http://192.0.2.10:32774").status_code, 200)
            self.assertEqual(client.get("/", base_url="http://other.tirok.ir").status_code, 400)
            content = pdf("Model ABC-10 warranty from installation.")
            accepted = client.post("/review", base_url=f"http://{public}", headers={"Origin": f"https://{public}"},
                                   data={"buyer": (BytesIO(content), "buyer.pdf"),
                                         "seller": (BytesIO(content), "seller.pdf")})
            self.assertEqual(accepted.status_code, 303)
            self.wait(accepted.location)
            for origin in ("https://other.tirok.ir", f"http://{public}"):
                self.assertEqual(client.post("/review", base_url=f"http://{public}",
                                             headers={"Origin": origin}).status_code, 403)
            self.assertEqual(client.post("/review", base_url="http://192.0.2.10:32774",
                                         headers={"Origin": f"https://{public}"}).status_code, 403)

    def wait(self, path):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            response = self.client.get(path)
            if response.status_code != 202:
                self.assertEqual(response.status_code, 200)
                return response.get_data(as_text=True)
            time.sleep(.02)
        self.fail(f"Run did not finish: {path}")

    def test_sample_files_and_reruns_survive_report_deletion(self):
        samples = self.root / "samples"
        samples.mkdir()
        title, documents = SAMPLE_CASES["salco"]
        with self.client.get("/samples/salco/0.pdf") as bundled:
            self.assertEqual(bundled.status_code, 200)
        self.assertEqual(self.client.post("/review", data={"mode": "demo", "sample": "../runs"}).status_code, 404)
        content = pdf("Model ABC-10 warranty from installation.")
        for _, name, _ in documents:
            (samples / name).write_bytes(content)
        original = self.client.get("/samples/salco/0.pdf")
        self.addCleanup(original.close)
        self.assertEqual(original.data, content)
        self.assertEqual(self.client.get("/samples/salco/99.pdf").status_code, 404)
        first = self.client.post("/review", data={"mode": "demo", "sample": "salco"}).location
        self.assertIn("اجرای دوبارهٔ نمونه", self.wait(first))
        second = self.client.post("/review", data={"mode": "demo", "sample": "salco"}).location
        self.assertNotEqual(first, second)
        self.assertIn(title, self.wait(second))
        self.assertEqual(self.client.post(f"{first}/delete", data={"confirm": "on"}).status_code, 303)
        self.client = create_app().test_client()
        self.assertEqual(self.client.get(first).status_code, 404)
        archive = self.client.get("/archive").get_data(as_text=True)
        self.assertIn(second, archive)
        self.assertIn('value="salco"', archive)
        self.assertEqual((samples / documents[0][1]).read_bytes(), content)

    def test_multifile_review_reopens_after_restart_and_deletes(self):
        path = self.upload(
            "/review",
            buyer=[
                ("warranty.pdf", pdf("Buyer warranty requirements", "\n".join([
                    "Clause 1: Model ABC-10 must declare the warranty duration.",
                    "Clause 2: Model ABC-10 at least 24 months warranty.",
                    "Clause 3: Model ABC-10 warranty from installation.",
                ]))),
                ("documents.pdf", pdf('Attachment "datasheet.pdf" is required.\nCertificate must be delivered after contract signing.')),
            ],
            seller=[
                ("offer.pdf", pdf("Model ABC-10 12 months warranty from delivery.")),
                ("other.pdf", pdf("Model XYZ-20 24 months warranty from installation.")),
            ],
        )
        report = self.wait(path)
        for label in ("اعلام مدت گارانتی", "حداقل مدت گارانتی", "زمان شروع گارانتی",
                      "پیوست پیدا نشد", "موعد تحویل مدرک"):
            self.assertIn(label, report)
        self.assertIn(f'{path}/0.pdf#page=2', report)
        self.assertIn(f'{path}/2.pdf#page=1', report)

        current = self.upload(f"{path}/versions", seller=[
            ("corrected.pdf", pdf("Model ABC-10 24 months warranty from installation.")),
            ("datasheet.pdf", pdf("Product specifications")),
        ])
        self.assertEqual(self.wait(current).count("رفع‌شده"), 3)
        self.client = create_app().test_client()
        self.assertIn("پیوست پیدا نشد", self.wait(path))
        response = self.client.get(f"{path}/0.pdf")
        self.addCleanup(response.close)
        self.assertTrue(response.data.startswith(b"%PDF-"))
        response.close()
        self.assertIn(path, self.client.get("/archive").get_data(as_text=True))
        self.assertEqual(self.client.post(f"{current}/delete").status_code, 400)
        self.assertEqual(self.client.post(f"{current}/delete", data={
            "confirm": "on", "scope": "case",
        }).status_code, 303)
        for version in (path, current):
            self.assertEqual(self.client.get(version).status_code, 404)
            self.assertEqual(self.client.get(f"{version}/0.pdf").status_code, 404)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with closing(sqlite3.connect(self.root / "reports.sqlite3")) as db:
                if db.execute("SELECT COUNT(*) FROM deletions").fetchone()[0] == 0:
                    break
            time.sleep(.02)
        self.assertEqual(list((self.root / "runs").iterdir()), [])

    def test_failed_pdf_deletion_stays_visible_and_can_be_retried(self):
        path = self.upload(
            "/review",
            buyer=[("buyer.pdf", pdf("Model ABC-10 warranty from installation."))],
            seller=[("seller.pdf", pdf("Model ABC-10 warranty from delivery."))],
        )
        self.wait(path)
        folder = self.root / "runs" / path.rsplit("/", 1)[1]
        with patch("hamsaz.web.rmtree", side_effect=PermissionError("test denial")):
            response = self.client.post(f"{path}/delete", data={"confirm": "on"})
            self.assertEqual(response.status_code, 303)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                archive = self.client.get(response.location).get_data(as_text=True)
                if f"{path}/retry-delete" in archive:
                    break
                time.sleep(.02)
            self.assertIn("حذف فایل‌های بررسی ناموفق بود", archive)
            self.assertIn(f"{path}/retry-delete", archive)
            self.assertTrue((folder / "0.pdf").is_file())
            self.assertEqual(self.client.get(path).status_code, 404)

        self.client = create_app().test_client()
        self.assertIn(f"{path}/retry-delete", self.client.get("/archive").get_data(as_text=True))
        self.assertEqual(self.client.post(f"{path}/retry-delete").status_code, 303)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            archive = self.client.get("/archive").get_data(as_text=True)
            if folder.name not in archive:
                break
            time.sleep(.02)
        self.assertNotIn(folder.name, archive)
        self.assertFalse(folder.exists())

    def test_upgrades_existing_deletion_queue(self):
        run = "review-legacy-delete"
        folder = self.root / "runs" / run
        folder.mkdir()
        (folder / "0.pdf").write_bytes(pdf("Saved document"))
        with closing(sqlite3.connect(self.root / "reports.sqlite3")) as db, db:
            db.execute("DROP TABLE deletions")
            db.execute("CREATE TABLE deletions (id TEXT PRIMARY KEY)")
            db.execute("INSERT INTO deletions VALUES (?)", (run,))
        self.client = create_app().test_client()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            archive = self.client.get("/archive").get_data(as_text=True)
            if run not in archive:
                break
            time.sleep(.02)
        self.assertNotIn(run, archive)
        self.assertFalse(folder.exists())

    def test_invalid_files_and_page_limit(self):
        self.assertEqual(self.client.post("/review", data={
            "buyer": (BytesIO(b"invalid"), "bad.pdf"),
            "seller": (BytesIO(pdf("Offer")), "offer.pdf"),
        }).status_code, 400)
        path = self.upload("/review", buyer=[("buyer.pdf", pdf(*["Requirement"] * 50))],
                           seller=[("seller.pdf", pdf("Offer"))])
        self.assertIn("۵۰ صفحه", self.wait(path))
        self.assertEqual(self.client.get(f"{path}/0.pdf").status_code, 404)

    def test_supported_input_limits(self):
        # Ten PDFs, fifty pages and exactly 25 million submitted bytes.
        documents = [pdf(*["Specifications"] * 5) for _ in range(10)]
        before, marker, trailer = documents[0].rpartition(b"startxref")
        padding = 25_000_000 - sum(map(len, documents))
        lines, rest = divmod(padding, 80)
        comments = (b"%" + b" " * 78 + b"\n") * lines
        if rest:
            comments += b"\n" if rest == 1 else b"%" + b" " * (rest - 2) + b"\n"
        documents[0] = before + comments + marker + trailer
        path = self.upload(
            "/review",
            buyer=[(f"buyer-{i}.pdf", data) for i, data in enumerate(documents[:5])],
            seller=[(f"seller-{i}.pdf", data) for i, data in enumerate(documents[5:])],
        )
        self.assertIn("<b>۵۰</b> صفحه", self.wait(path))

    def test_resumes_saved_job_after_app_restart(self):
        database = self.root / "reports.sqlite3"
        run = "review-interrupted"
        folder = self.root / "runs" / run
        folder.mkdir()
        (folder / "0.pdf").write_bytes(pdf("Model ABC-10 warranty from installation."))
        (folder / "1.pdf").write_bytes(pdf("Model ABC-10 warranty from delivery."))
        data = {"case_id": run, "parent": None, "demo": False,
                "files": ["buyer.pdf", "seller.pdf"], "roles": ["buyer", "seller"]}
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("INSERT INTO jobs VALUES (?, ?, ?, ?, ?, NULL)",
                       (run, "2026-12-06T09:00:00+00:00", "Saved run", run, json.dumps(data)))
        self.client = create_app().test_client()
        text = self.wait(f"/runs/{run}")
        self.assertIn("اختلاف در متن", text)
        self.assertIn(f'/runs/{run}/1.pdf#page=1', text)

    def test_seller_and_amendment_version_cycle(self):
        baseline = self.upload(
            "/review",
            buyer=[("buyer.pdf", pdf("Clause 1: Model ABC-10 warranty from installation."))],
            seller=[("initial.pdf", pdf("Model ABC-10 12 months warranty from delivery."))],
        )
        self.assertIn("تازه", self.wait(baseline))
        revised = self.upload(f"{baseline}/versions", seller=[
            ("revised.pdf", pdf("Model ABC-10 12 months warranty from installation.")),
        ])
        self.assertIn("رفع‌شده", self.wait(revised))
        amended = self.upload(f"{revised}/versions", amendment=[
            ("amendment.pdf", pdf("Amend clause 1: at least 24 months from installation.")),
        ])
        amended_report = self.wait(amended)
        self.assertIn("حداقل مدت گارانتی", amended_report)
        self.assertIn("تازه", amended_report)
        self.assertIn(f"{amended}/2.pdf#page=1", amended_report)
        self.assertIn(baseline, amended_report)
        self.assertIn(revised, amended_report)
        ambiguous = self.upload(f"{amended}/versions", amendment=[
            ("vague.pdf", pdf("The warranty terms are updated.")),
        ])
        ambiguous_report = self.wait(ambiguous)
        self.assertIn("اثر اصلاحیه نامعلوم", ambiguous_report)
        self.assertIn("نیاز به بررسی", ambiguous_report)
        self.assertNotIn("عبارت هم‌خوان", ambiguous_report)
