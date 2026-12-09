"""Download the public PDFs used by the repeatable sample cases."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote
from urllib.request import urlopen


SAROOJ = "https://www.kangancement.ir/wp-content/uploads/2023/02/"
REFERENCE = (
    "seller", "Honeywell-HC35WZXRXX.pdf",
    "https://prod-edam.honeywell.com/content/dam/honeywell-edam/hbt/en-us/"
    "documents/literature-and-specs/datasheets/security-de/"
    "HBT-SEC-35S-HC35WZXRXX-800-27074-AESPEC-EN.pdf?download=false",
)
SAMPLE_CASES = {
    "sarooj": ("مناقصهٔ ساروج بوشهر", (
        ("buyer", "شرایط-شرکت-در-مناقصه.pdf", SAROOJ + quote("شرایط-شرکت-در-مناقصه.pdf")),
        ("buyer", "پیش-نویس-قرارداد-خرید.pdf", SAROOJ + quote("پیش-نویس-قرارداد-خرید.pdf")),
        REFERENCE,
    )),
    "salco": ("مناقصهٔ صنایع آلومینیوم جنوب (سالکو)", (
        ("buyer", "salco.pdf", "https://www.salcocomplex.com/wp-content/uploads/2025/04/"
         + quote("مناقصۀ-عمومی-سفارش-ساخت-و-خرید-600-ششصد-عدد-درپوش-دیگ-احیا.pdf")),
        REFERENCE,
    )),
    "sahand": ("اسناد مناقصهٔ صنایع لاستیکی سهند", (
        ("buyer", "sahand.pdf", "https://sahandrubber.com/wp-content/uploads/2019/02/" + quote("مومنی.pdf")),
        REFERENCE,
    )),
}


BUNDLED = Path(__file__).with_name("sample_pdfs")
SAMPLE_INFO = {
    "sarooj": ("نیاز به بررسی", "مدت و مبدأ گارانتی خواسته شده، اما دیتاشیت مرجع برای اثبات تعهد فروشنده کافی نیست."),
    "salco": ("نیاز به بررسی", "۴ مورد «پیوست پیدا نشد» و ۲ مورد «نیاز به بررسی» برای زمان شروع گارانتی. فایل مرجع فروشنده مربوط به دوربین است."),
    "sahand": ("نیاز به بررسی", "موتور فعلی هیچ بند قابل ارزیابی گزارش نمی‌کند. گزارش خالی است و تشخیص سازگاری به بررسی دستی نیاز دارد."),
}
for case, title, status, expected in (
    ("short", "مدت کوتاه‌تر از حداقل", "تداخل دارد", "۱۲ ماه در برابر حداقل ۲۴ ماه: اختلاف در متن. شروع از نصب: عبارت هم‌خوان."),
    ("early", "تفاوت تاریخ شروع", "تداخل دارد", "تحویل در برابر نصب: اختلاف در متن. مدت ۲۴ ماه: عبارت هم‌خوان."),
    ("other", "پیشنهاد برای مدل دیگر", "نیاز به بررسی", "خریدار CAM-42 خواسته و فروشنده CAM-90 پیشنهاد داده؛ مدت و مبدأ هر دو نیاز به بررسی دارند."),
    ("aligned", "پیشنهاد مطابق شرایط", "بدون تداخل", "مدل، مدت ۲۴ ماه و شروع از نصب یکسان‌اند؛ هر دو نتیجه عبارت هم‌خوان است."),
):
    SAMPLE_CASES[case] = (title, (("buyer", "terms.pdf", None), ("seller", case + ".pdf", None)))
    SAMPLE_INFO[case] = (status, expected)


if __name__ == "__main__":
    root = os.environ.get("HAMSAZ_DATA_DIR") or Path(__file__).resolve().parents[1] / "instance"
    destination = Path(root) / "samples"
    destination.mkdir(parents=True, exist_ok=True)
    sources = {name: url for _, files in SAMPLE_CASES.values() for _, name, url in files if url}
    failed = False
    for name, url in sources.items():
        path = destination / name
        try:
            if path.is_file():
                with path.open("rb") as current:
                    if current.read(5) == b"%PDF-":
                        continue
            with urlopen(url, timeout=30) as response:
                data = response.read(25_000_001)
            if not data.startswith(b"%PDF-") or len(data) > 25_000_000:
                raise ValueError("Unexpected PDF content")
            with NamedTemporaryFile(dir=destination, delete=False) as temporary:
                temp_path = Path(temporary.name)
                try:
                    temporary.write(data)
                    temporary.close()
                    temp_path.replace(path)
                finally:
                    temp_path.unlink(missing_ok=True)
            print(name)
        except (OSError, ValueError) as error:
            print(f"{name}: {error}")
            failed = True
    raise SystemExit(failed)
