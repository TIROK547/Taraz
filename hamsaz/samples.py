"""Download the original public PDFs for the comparison demo."""

from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen


SAROOJ = "https://www.kangancement.ir/wp-content/uploads/2023/02/"
SAMPLES = (
    ("buyer", "شرایط-شرکت-در-مناقصه.pdf", SAROOJ + quote("شرایط-شرکت-در-مناقصه.pdf")),
    ("buyer", "پیش-نویس-قرارداد-خرید.pdf", SAROOJ + quote("پیش-نویس-قرارداد-خرید.pdf")),
    (
        "seller",
        "Honeywell-HC35WZXRXX.pdf",
        "https://prod-edam.honeywell.com/content/dam/honeywell-edam/hbt/en-us/"
        "documents/literature-and-specs/datasheets/security-de/"
        "HBT-SEC-35S-HC35WZXRXX-800-27074-AESPEC-EN.pdf?download=false",
    ),
)


if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1] / "instance" / "samples"
    destination.mkdir(parents=True, exist_ok=True)
    for _, name, url in SAMPLES:
        with urlopen(url, timeout=30) as response:
            data = response.read(25_000_001)
        if not data.startswith(b"%PDF-") or len(data) > 25_000_000:
            raise ValueError(f"Unexpected download: {name}")
        (destination / name).write_bytes(data)
        print(name)
