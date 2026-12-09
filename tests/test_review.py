import unittest

from hamsaz.review import Page, mark_changes, review


class MinimumWarrantyTests(unittest.TestCase):
    def compare(self, seller, buyer="دوربین مدل ABC-10 با حداقل ۲۴ ماه گارانتی."):
        findings = review([Page(0, 3, buyer)], [Page(1, 2, seller)])
        return [f for f in findings if f["title"] == "حداقل مدت گارانتی"]

    def test_explicit_same_model(self):
        for value, status in [(12, "اختلاف در متن"), (24, "عبارت هم‌خوان")]:
            with self.subTest(value=value):
                finding, = self.compare(f"دوربین مدل ABC-10 با {value} ماه گارانتی.")
                self.assertEqual(finding["status"], status)
                self.assertEqual(finding["seller"][0].page.number, 2)

    def test_ambiguous_evidence(self):
        for text in ["دوربین مدل B-12 با ۱۲ ماه گارانتی.",
                     "دوربین مدل ABC-10 با ۱۲ تا ۲۴ ماه گارانتی.",
                     "دوربین مدل ABC-10 گارانتی دارد و حمل آن ۱۲ ماه طول می‌کشد.",
                     "مدل ABC-10 با ۱۲ ماه گارانتی. مدل ABC-10 با ۶ ماه گارانتی."]:
            with self.subTest(text=text):
                self.assertEqual(self.compare(text)[0]["status"], "نیاز به بررسی")

    def test_blank_minimum(self):
        self.assertEqual(self.compare("مدل ABC-10 با ۱۲ ماه گارانتی.",
                                      "مدل ABC-10 با گارانتی از زمان نصب."), [])


class ScopedWarrantyTests(unittest.TestCase):
    def compare(self, buyer, seller, title):
        findings = review([Page(0, 3, buyer)], [Page(1, 2, seller)])
        return [f for f in findings if f["title"] == title]

    def test_start_events_match_each_item(self):
        findings = self.compare(
            "مدل ABC-10 با گارانتی از زمان نصب. مدل XYZ-20 با گارانتی از زمان تحویل.",
            "مدل XYZ-20 با گارانتی از زمان تحویل. مدل ABC-10 با گارانتی از زمان تحویل.",
            "زمان شروع گارانتی",
        )
        self.assertEqual([f["status"] for f in findings], ["اختلاف در متن", "عبارت هم‌خوان"])
        self.assertIn("ABC-10", findings[0]["seller"][0].quote)
        finding, = self.compare(
            "مدل ABC-10 با گارانتی از زمان نصب.", "مدل XYZ-20 با گارانتی از زمان تحویل.",
            "زمان شروع گارانتی",
        )
        self.assertEqual(finding["status"], "نیاز به بررسی")
        self.assertFalse(finding["seller"])

    def test_shipping_is_not_warranty_duration(self):
        finding, = self.compare(
            "مدل ABC-10: اعلام مدت گارانتی الزامی است.",
            "مدل ABC-10 گارانتی دارد و حمل آن ۱۲ ماه طول می‌کشد.",
            "اعلام مدت گارانتی",
        )
        self.assertEqual(finding["status"], "نیاز به بررسی")

    def test_coverage_must_match(self):
        finding, = self.compare(
            "مدل ABC-10 با حداقل ۲۴ ماه گارانتی بدنه.",
            "مدل ABC-10 با ۲۴ ماه گارانتی قطعات.", "حداقل مدت گارانتی",
        )
        self.assertEqual(finding["status"], "نیاز به بررسی")

    def test_explicit_coverage_exclusions_are_not_matches(self):
        for seller in (
            "مدل ABC-10 با ۲۴ ماه گارانتی به استثنای قطعات.",
            "مدل ABC-10 با ۲۴ ماه گارانتی غیر از قطعات.",
            "Model ABC-10 has a 24 months warranty excluding parts.",
        ):
            with self.subTest(seller=seller):
                finding, = self.compare(
                    "مدل ABC-10 با حداقل ۲۴ ماه گارانتی قطعات.", seller, "حداقل مدت گارانتی",
                )
                self.assertEqual(finding["status"], "نیاز به بررسی")
                self.assertEqual(finding["seller"][0].quote, seller)

    def test_wrapped_warranty_keeps_minimum_and_page(self):
        seller = "مدل ABC-10 با ۱۲ ماه گارانتی از زمان تحویل."
        for buyer in (
            "مدل ABC-10 با حداقل ۲۴ ماه\nگارانتی از زمان نصب.",
            "مدل ABC-10 با حداقل ۲۴\nماه گارانتی از زمان نصب.",
        ):
            with self.subTest(buyer=buyer):
                finding, = self.compare(buyer, seller, "حداقل مدت گارانتی")
                self.assertEqual(finding["status"], "اختلاف در متن")
                self.assertEqual(finding["buyer"][0].page.number, 3)
                self.assertEqual(finding["buyer"][0].quote, buyer)

    def test_financial_guarantees_are_not_product_warranties(self):
        for text in (
            "تضمین انجام تعهدات پس از تحویل کامل اقلام مسترد می گردد.",
            "تضمین پیشپرداخت پس از تحویل کامل کالا مسترد می شود.",
            "استرداد تضمین مانع مطالبه خساراتی که پس از تحویل کشف شده نیست.",
            "ضمانت نامه بانکی از زمان تحویل آزاد می شود.",
        ):
            with self.subTest(text=text):
                self.assertEqual(review([Page(0, 9, text)], []), [])
        row, = review([Page(0, 9, "مدت ۱۲ (دوازده) ماه از زمان تحویل ضمانت نماید.")], [])
        self.assertEqual(row["title"], "زمان شروع گارانتی")

    def test_negated_and_conditional_start(self):
        for seller in (
            "مدل ABC-10 گارانتی از زمان نصب ندارد.",
            "مدل ABC-10 در صورت تأیید، گارانتی از زمان نصب دارد.",
            "مدل ABC-10 گارانتی دارد و حمل از زمان نصب شروع می‌شود.",
        ):
            with self.subTest(seller=seller):
                finding, = self.compare(
                    "مدل ABC-10 با گارانتی از زمان نصب.", seller, "زمان شروع گارانتی",
                )
                self.assertEqual(finding["status"], "نیاز به بررسی")

    def test_return_of_performance_bond_is_not_warranty_start(self):
        findings = self.compare(
            "تضمین فوق پس از تحویل کالا از تاریخ تحویل به فروشنده عودت داده می‌شود.",
            "مدل ABC-10 با گارانتی از زمان تحویل.",
            "زمان شروع گارانتی",
        )
        self.assertEqual(findings, [])


class AmendmentTests(unittest.TestCase):
    def setUp(self):
        self.buyer = [
            Page(0, 3, "بند ۱: مدل ABC-10 با گارانتی از زمان نصب."),
            Page(0, 4, "بند ۲: مدل XYZ-20 با حداقل ۲۴ ماه گارانتی."),
        ]
        self.seller = [Page(1, 2, "مدل ABC-10 با ۱۲ ماه گارانتی از زمان نصب. مدل XYZ-20 با ۲۴ ماه گارانتی.")]

    def test_numbered_amendment_adds_minimum_and_preserves_original_start(self):
        amendment = Page(2, 1, "اصلاح بند ۱: حداقل ۲۴ ماه از زمان نصب.")
        findings = review(self.buyer, self.seller, amendments=[amendment])
        start, new_minimum, other_minimum = findings
        self.assertEqual([f["status"] for f in findings],
                         ["عبارت هم‌خوان", "اختلاف در متن", "عبارت هم‌خوان"])
        self.assertEqual(new_minimum["buyer"][0].page, amendment)
        self.assertEqual(new_minimum["seller"][0].page, self.seller[0])
        self.assertEqual(start["buyer"][0].page, amendment)
        self.assertEqual(other_minimum["buyer"][0].page, self.buyer[1])

    def test_ambiguous_amendment_downgrades_affected_clause(self):
        amendment = Page(2, 1, "بند ۱: شرایط گارانتی تغییر کرد.")
        start, other, warning = review(self.buyer, self.seller, amendments=[amendment])
        self.assertEqual(start["status"], "نیاز به بررسی")
        self.assertEqual(start["buyer"][1].page, amendment)
        self.assertEqual(other["status"], "عبارت هم‌خوان")
        self.assertEqual(warning["title"], "اثر اصلاحیه نامعلوم")

    def test_amendment_signature_does_not_hide_shortfall(self):
        for heading in ("", "اصلاحیه شماره ۱\n"):
            with self.subTest(heading=heading):
                amendment = Page(2, 1, heading + "اصلاح بند ۱: حداقل ۲۴ ماه از زمان نصب.\nواحد تدارکات")
                findings = review(self.buyer, self.seller, amendments=[amendment])
                self.assertEqual([row["status"] for row in findings],
                                 ["عبارت هم‌خوان", "اختلاف در متن", "عبارت هم‌خوان"])
                self.assertEqual(findings[1]["buyer"][0].page, amendment)

    def test_amendment_heading_without_terms_still_needs_review(self):
        amendment = Page(2, 1, "اصلاحیه شماره ۱\nواحد تدارکات")
        rows = review(self.buyer, self.seller, amendments=[amendment])
        self.assertTrue(all(row["status"] == "نیاز به بررسی" for row in rows))
        self.assertEqual(rows[-1]["title"], "اثر اصلاحیه نامعلوم")


class AttachmentTests(unittest.TestCase):
    def test_numbered_attachments_match_individually(self):
        buyer = Page(0, 4, "پیشنویس قرارداد (پیوستهای یک، دو، سه و هفت) که همگی ممهور "
                           "به مهر شرکت و ممضی به امضای مجاز و تعهدآور باشد.")
        heading = Page(1, 2, "پیوست شمارۀ دو (شرایط اختصاصی مناقصه)")
        rows = review([buyer], [heading], seller_files=[(2, "پیوست شماره ۷.pdf")])
        self.assertEqual([row["status"] for row in rows],
                         ["پیوست پیدا نشد", "عبارت پیدا شد", "پیوست پیدا نشد", "عبارت پیدا شد"])
        self.assertEqual(rows[1]["seller"][0].page, heading)
        self.assertIn("فقط با نام فایل", rows[3]["detail"])
        self.assertEqual(review([Page(0, 1, "فهرست: پیوست شمارۀ یک (شرایط عمومی)")], []), [])

    def test_each_attachment_in_one_requirement_has_its_own_result(self):
        for sentence in ("پیوست «الف» و پیوست «ب» الزامی است.", "پیوست «الف» و «ب» الزامی است."):
            with self.subTest(sentence=sentence):
                rows = review([Page(0, 3, sentence)], [], seller_files=[(1, "الف.pdf")])
                self.assertEqual([row["status"] for row in rows], ["عبارت پیدا شد", "پیوست پیدا نشد"])
                self.assertIn("«ب»", rows[1]["detail"])
                self.assertEqual(rows[1]["buyer"][0].page.number, 3)

    def test_optional_attachment_is_not_required_by_a_separate_obligation(self):
        buyer = Page(0, 1, "پیوست «الف» اختیاری است و گواهی ب باید پس از عقد قرارداد تحویل شود.")
        row, = review([buyer], [])
        self.assertEqual(row["title"], "مرحلهٔ تحویل مدرک")

    def test_filename_only_and_pdf_heading_are_distinct(self):
        buyer = [Page(0, 1, "پیوست «گواهی الف» الزامی است.")]
        filename, = review(buyer, [Page(1, 1, "محتوای نامربوط")], seller_files=[(1, "گواهی الف.pdf")])
        heading, = review(buyer, [Page(1, 2, "پیوست «گواهی الف»")], seller_files=[(1, "offer.pdf")])
        self.assertIn("فقط با نام فایل", filename["detail"])
        self.assertEqual(filename["seller"][0].page.number, 0)
        self.assertIn("عنوان داخل PDF", heading["detail"])
        self.assertEqual(heading["seller"][0].page.number, 2)

    def test_duplicate_clause_numbers_track_each_attachment(self):
        buyer = [Page(0, 1, "بند ۱: پیوست «الف» الزامی است."),
                 Page(1, 1, "بند ۱: پیوست «ب» الزامی است.")]
        before = review(buyer, [])
        after = review(buyer, [], seller_files=[(2, "الف.pdf")])
        mark_changes(after, before)
        self.assertEqual([row["change"] for row in after], ["رفع‌شده", "باز"])
        self.assertNotEqual(after[0]["key"], after[1]["key"])

    def test_existing_reports_keep_unambiguous_history_after_upgrade(self):
        buyer = [Page(0, 1, "بند ۱: پیوست «الف» الزامی است.")]
        before = review(buyer, [])
        before[0]["key"] = before[0]["key"][:4]
        after = review(buyer, [], seller_files=[(1, "الف.pdf")])
        mark_changes(after, before)
        self.assertEqual(after[0]["change"], "رفع‌شده")
