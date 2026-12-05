"""Find warranty evidence in extracted page text."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    file: int
    number: int
    text: str


@dataclass(frozen=True)
class Evidence:
    page: Page
    quote: str
    event: str = ""


WARRANTY = r"گارانتی|ضمانت|تضمین|warranty|guarantee"
DECLARATION = re.compile(r"(?:مدت\s*زمان|مدت)\s+(?:گارانتی|ضمانت).{0,180}?الزامی", re.I)
DURATION = re.compile(r"(?<!\w)(?:\d+|\(\d+\))\s*(?:ماه(?:ه)?|سال(?:ه)?|months?|years?)\b", re.I)
START_EVENTS = {
    "نصب": r"از\s+(?:زمان|تاریخ|روز)\s+نصب|from\s+(?:the\s+)?(?:date\s+of\s+)?installation",
    "تحویل": r"از\s+(?:زمان|تاریخ|روز)\s+تحویل|from\s+(?:the\s+)?(?:date\s+of\s+)?delivery",
    "تاریخ ساخت": r"از\s+(?:زمان|تاریخ|روز)\s+ساخت|from\s+(?:the\s+)?manufacture date",
}


def clauses(pages):
    for page in pages:
        text = " ".join(page.text.split())
        for quote in re.split(r"(?<=[.!؟؛])\s+", text):
            normalized = quote.translate(str.maketrans("يك", "یک")).replace("\u200c", " ")
            if re.search(WARRANTY, normalized, re.I):
                yield page, quote, normalized


# Restrict numeric comparisons to an explicit model and a single warranty in months.
MODEL = re.compile(r"(?:مدل|model)\s*[:：]?\s*([a-z0-9]+(?:[-_/][a-z0-9]+)*)\b", re.I)
MINIMUM = re.compile(r"(?:حداقل|دست\s*کم|at least|minimum(?: of)?)\s*(\d+)\s*(?:ماه(?:ه)?|months?)\b", re.I)
QUALIFIER = re.compile(
    r"حداکثر|تا سقف|\bتا\b|\bیا\b|در صورت|حدود|کمتر از|بیشتر از|نیست|ندارد|"
    r"up to|\bor\b|less than|except|unless|\d\s*[-–/.,٫]\s*\d", re.I
)


def warranty_months(text):
    """Accept an amount tied directly to the warranty of a named item."""
    clean = MODEL.sub("", text)
    count = r"(?:حداقل|دست\s*کم|at least|minimum(?: of)?)?\s*(\d+)\s*(?:ماه(?:ه)?|months?)\b"
    term = r"(?:گارانتی|ضمانت|warranty|guarantee)"
    before = re.search(term + r"\s*[:،,]?\s*(?:(?:به مدت|برای|of|is)\s+)?" + count, clean, re.I)
    after = re.search(count + r"\s+" + term, clean, re.I)
    found = before or after
    if found and len(DURATION.findall(clean)) == 1 and not QUALIFIER.search(clean):
        return int(found[1])
    return None


def minimum_findings(buyer, seller):
    for page, quote, text in buyer:
        minimum = MINIMUM.search(text)
        if not minimum:
            continue
        models = MODEL.findall(text)
        buyer_model = models[0].casefold() if len(models) == 1 else None
        candidates = []
        amounts = []
        for source, passage, normalized in seller:
            seller_models = [model.casefold() for model in MODEL.findall(normalized)]
            if not buyer_model or buyer_model not in seller_models:
                continue
            candidates.append(Evidence(source, passage))
            amount = warranty_months(normalized)
            if seller_models == [buyer_model] and amount is not None and not MINIMUM.search(normalized):
                amounts.append(amount)

        status = "نیاز به بررسی"
        detail = "برای مقایسه، مدل کالا و مدت گارانتی آن باید در هر دو سند روشن باشد."
        if len(candidates) == len(amounts) == 1 and warranty_months(text) == int(minimum[1]):
            required, offered = int(minimum[1]), amounts[0]
            status = "اختلاف در متن" if offered < required else "عبارت هم‌خوان"
            detail = f"برای مدل {models[0]}، خریدار حداقل {required} ماه خواسته و فروشنده {offered} ماه نوشته است."
            if offered < required:
                detail += f" مدت پیشنهادی {required - offered} ماه کمتر است."
        yield {
            "title": "حداقل مدت گارانتی",
            "status": status,
            "detail": detail,
            "buyer": [Evidence(page, quote)],
            "seller": candidates,
        }


def review(buyer_pages, seller_pages):
    # shortcut: explicit warranty wording only, until an approved model can resolve item scope and paraphrases.
    buyer = list(clauses(buyer_pages))
    seller = list(clauses(seller_pages))
    findings = []
    declaration = next((Evidence(p, q) for p, q, t in buyer if DECLARATION.search(t)), None)
    if declaration:
        durations = [Evidence(p, q) for p, q, t in seller if DURATION.search(t)]
        findings.append({
            "title": "اعلام مدت گارانتی",
            "status": "عبارت پیدا شد" if len(durations) == 1 else "نیاز به بررسی",
            "detail": (
                "در سند فروشنده مدت گارانتی ذکر شده است. عبارت زیر را با کالای موردنظر تطبیق دهید."
                if len(durations) == 1 else "برنامه نتوانست یک عبارت روشن و یکتا برای مدت گارانتی مشخص کند."
            ),
            "buyer": [declaration],
            "seller": durations,
        })

    def dates(items):
        return [
            Evidence(page, quote, event)
            for page, quote, text in items
            for event, pattern in START_EVENTS.items()
            if re.search(pattern, text, re.I)
        ]

    expected, offered = dates(buyer), dates(seller)
    if expected:
        buyer_events = {e.event for e in expected}
        seller_events = {e.event for e in offered}
        if len(buyer_events) == len(seller_events) == 1:
            required = next(iter(buyer_events))
            declared = next(iter(seller_events))
            status = "اختلاف در متن" if required != declared else "عبارت هم‌خوان"
            detail = f"در سند خریدار مبنا «{required}» است و در سند مقابل «{declared}». دامنهٔ پوشش و کالای مربوط را بررسی کنید."
        else:
            status = "نیاز به بررسی"
            detail = "برای مقایسه، باید زمان شروع گارانتی در هر دو طرف روشن باشد."
        findings.append({
            "title": "زمان شروع گارانتی",
            "status": status,
            "detail": detail,
            "buyer": expected,
            "seller": offered,
        })
    findings.extend(minimum_findings(buyer, seller))
    return findings
