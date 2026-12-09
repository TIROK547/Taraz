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


if __name__ == "__main__":
    root = os.environ.get("HAMSAZ_DATA_DIR") or Path(__file__).resolve().parents[1] / "instance"
    destination = Path(root) / "samples"
    destination.mkdir(parents=True, exist_ok=True)
    sources = {name: url for _, files in SAMPLE_CASES.values() for _, name, url in files}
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
