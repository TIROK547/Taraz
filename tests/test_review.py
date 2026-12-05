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
