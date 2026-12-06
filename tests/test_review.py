import unittest

from hamsaz.review import Page, review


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
