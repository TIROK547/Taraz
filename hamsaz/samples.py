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
    "sarooj": ("ساروج بوشهر · شاهد ناکافی برای گارانتی", (
        ("buyer", "شرایط-شرکت-در-مناقصه.pdf", SAROOJ + quote("شرایط-شرکت-در-مناقصه.pdf")),
        ("buyer", "پیش-نویس-قرارداد-خرید.pdf", SAROOJ + quote("پیش-نویس-قرارداد-خرید.pdf")),
        REFERENCE,
    )),
    "salco": ("سالکو · بستهٔ بدون پیش‌نویس قرارداد", (
        ("buyer", "سالکو-فهرست-مدارک.pdf", None),
        ("seller", "پیوست شماره 1.pdf", None),
        ("seller", "پیوست شماره 2.pdf", None),
        ("seller", "پیوست شماره 3.pdf", None),
    )),
    "sahand": ("لاستیک سهند · بررسی دستی اسناد مناقصه", (
        ("buyer", "sahand.pdf", "https://sahandrubber.com/wp-content/uploads/2019/02/" + quote("مومنی.pdf")),
        REFERENCE,
    )),
}


BUNDLED = Path(__file__).with_name("sample_pdfs")
SAMPLE_INFO = {
    "sarooj": ("نیاز به بررسی", "مدت و مبدأ گارانتی خواسته شده، اما دیتاشیت مرجع برای اثبات تعهد فروشنده کافی نیست."),
    "salco": ("تداخل دارد", "صفحهٔ ۴ اسناد سالکو چهار پیوست می‌خواهد. در این چیدمان سه پیوست ارائه شده‌اند و تراز باید برای پیش‌نویس قرارداد، پیوست ۷، «پیوست پیدا نشد» نشان دهد."),
    "sahand": ("نیاز به بررسی", "موتور فعلی هیچ بند قابل ارزیابی گزارش نمی‌کند. گزارش خالی است و تشخیص سازگاری به بررسی دستی نیاز دارد."),
    "salco-complete": ("بدون تداخل", "هر چهار پیوست خواسته‌شده در صفحهٔ ۴ حاضرند. انتظار: چهار نتیجهٔ «عبارت پیدا شد» برای کنترل حضور پیوست‌ها."),
}
SAMPLE_CASES["salco-complete"] = (
    "سالکو · بستهٔ کامل پیوست‌های الزامی",
    (*SAMPLE_CASES["salco"][1], ("seller", "پیوست شماره 7.pdf", None)),
)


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
