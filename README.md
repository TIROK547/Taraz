# تراز · نمونهٔ اولیهٔ بررسی گارانتی

این نسخه PDFهای خریدار و فروشنده را می‌گیرد و برای اعلام مدت و زمان شروع گارانتی، عبارت و صفحهٔ مربوط را نشان می‌دهد. پردازش روی کامپیوتر خودتان انجام می‌شود و بر اساس عبارت‌های صریح در متن است. کاربر باید مطابقت کالا و دامنهٔ گارانتی را بررسی کند.

## اجرا با uv

پس از نصب [uv](https://docs.astral.sh/uv/getting-started/installation/)، از پوشهٔ پروژه اجرا کنید. پروژه به Python 3.11 یا جدیدتر نیاز دارد. uv محیط مجازی را می‌سازد و نسخه‌های ثبت‌شده در `uv.lock` را نصب می‌کند.

```sh
uv sync --locked
uv run --locked waitress-serve --host=127.0.0.1 --port=8080 --call hamsaz.web:create_app
```

[برنامه را باز کنید](http://127.0.0.1:8080). برای فعال شدن «اجرای نمونهٔ عمومی»، در یک ترمینال دیگر `uv run --locked python -m hamsaz.samples` را اجرا کنید. این فرمان PDFهای عمومی را دانلود می‌کند. بارگذاری فایل‌های خودتان به دانلود نمونه‌ها نیاز ندارد.

## اجرا با Docker

```sh
docker build -t taraz .
docker run --rm --name taraz -p 127.0.0.1:8080:8080 -v taraz-data:/app/instance taraz
```

[برنامه را باز کنید](http://127.0.0.1:8080). PDFها و گزارش‌ها در volume به نام `taraz-data` می‌مانند و با ساخت دوبارهٔ کانتینر در دسترس‌اند. برای دانلود اختیاری نمونه‌ها در کانتینر در حال اجرا، از ترمینال دیگری این فرمان را اجرا کنید.

```sh
docker exec taraz /app/.venv/bin/python -m hamsaz.samples
```

## آزمون

```sh
uv run --locked python -m unittest discover -s tests -v
```

## نمونه‌ها

- [شرایط شرکت در مناقصهٔ ساروج بوشهر، صفحهٔ ۱](https://www.kangancement.ir/wp-content/uploads/2023/02/شرایط-شرکت-در-مناقصه.pdf#page=1) و [پیش‌نویس قرارداد، صفحهٔ ۶](https://www.kangancement.ir/wp-content/uploads/2023/02/پیش-نویس-قرارداد-خرید.pdf#page=6)
- [مشخصات عمومی دوربین هانیول، صفحهٔ ۳](https://prod-edam.honeywell.com/content/dam/honeywell-edam/hbt/en-us/documents/literature-and-specs/datasheets/security-de/HBT-SEC-35S-HC35WZXRXX-800-27074-AESPEC-EN.pdf?download=false#page=3)، برای تمرین مقایسه در سمت فروشنده

در نمونهٔ عمومی، برنامه باید فرق «زمان نصب» و «تاریخ ساخت» را نشان دهد. جای مدت در قرارداد نمونه خالی است. اگر دو سند یک مدل کالا را نام برده باشند و مدت گارانتی همان مدل به ماه روشن باشد، برنامه حداقل صریح خریدار را با مدت پیشنهادی مقایسه می‌کند. در موارد مبهم، گزارش از کاربر می‌خواهد متن را بررسی کند. گزارش‌های تازه نشانی ثابت دارند و پنج گزارش آخر از صفحهٔ اصلی باز می‌شوند. دکمهٔ «چاپ گزارش» نسخهٔ مناسب چاپ را باز می‌کند. گزارش‌ها در فایل reports.sqlite3 کنار پوشهٔ runs نگهداری می‌شوند. فایل‌های هر بررسی برای باز کردن صفحهٔ مدرک در `instance/runs/` یا زیر مسیر `HAMSAZ_DATA_DIR` نگهداری می‌شوند.

## مستندات پروژه

- [برنامهٔ توسعهٔ فارسی](docs/DEVELOPMENT_PLAN.fa.html) و [نسخهٔ انگلیسی](docs/DEVELOPMENT_PLAN.html)
- [نقشهٔ راه تصویری](docs/DEVELOPMENT_ROADMAP.fa.html)
- [طرح محصول](docs/hamsaz-tender-revised.html)، [درخواست پیشنهاد](docs/hamsaz-mvp-rfp.html) و [پیشنهاد فنی](docs/hamsaz-mvp-proposal.html)
