"""Find and compare explicit, page-cited tender requirements."""

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import PurePath


@dataclass(frozen=True)
class Page:
    file: int
    number: int
    text: str


@dataclass(frozen=True)
class Evidence:
    page: Page
    quote: str


@dataclass(frozen=True)
class Clause:
    evidence: Evidence
    text: str

    @property
    def reference(self):
        match = REFERENCE.match(self.text)
        return match[1] if match else ""

    @property
    def scope(self):
        named = MODEL.findall(self.text)
        models = tuple(dict.fromkeys(named + PART_CODE.findall(self.text))) if named else ()
        coverage = tuple(name for name, pattern in COVERAGES.items() if pattern.search(self.text))
        return models, coverage


WARRANTY = (
    r"\b(?:گارانتی|warranty|guarantee|"
    r"ضمانت(?!\s*نامه)|"
    r"(?<!استرداد )تضمین(?!\s+(?:فوق|شرکت در|(?:انجام|اجرای) تعهدات|حسن انجام|پیش\s*پرداخت)))\b"
)
MODEL = re.compile(r"\b(?:مدل|model)(?:\s*[:：]\s*|\s+)([a-z0-9]+(?:[-_/][a-z0-9]+)*)\b")
PART_CODE = re.compile(r"\b[a-z]+-\d+[a-z0-9]*(?:[-_/][a-z0-9]+)*\b")
REFERENCE = re.compile(r"^(?:(?:اصلاح|جایگزین|amend|replace)\s+)?(?:بند|clause)\s+(\d+(?:[.-]\d+)*)(?=\s|[:：،]|$)")
REPLACEMENT = re.compile(r"^(?:(?:اصلاح|جایگزین)\s+بند|(?:amend|replace)\s+clause)\s+\d+(?:[.-]\d+)*\s*[:：]")
COVERAGES = {
    name: re.compile(pattern)
    for name, pattern in {
        "بدنه": r"\b(?:بدنه|housing|enclosure|body)\b",
        "قطعات": r"\b(?:قطعات|قطعه|parts|components)\b",
        "کامل": r"\b(?:کامل|کل دستگاه|full|entire unit)\b",
        "خدمات": r"\b(?:خدمات|اجرت|labor|labour|service)\b",
        "باتری": r"\b(?:باتری|battery)\b",
        "تعمیر": r"\b(?:تعمیر|repair)\b",
        "لنز": r"\b(?:لنز|lens)\b",
        "حسگر": r"\b(?:حسگر|سنسور|sensor)\b",
        "کابل": r"\b(?:کابل|cable)\b",
        "نرم‌افزار": r"\b(?:نرم افزار|software)\b",
    }.items()
}
DECLARATION = re.compile(
    r"(?:مدت\s*زمان|مدت)\s+(?:گارانتی|ضمانت).{0,180}?"
    r"(?:الزامی|اعلام شود|ذکر شود|باید)|"
    r"(?:must|shall)\s+(?:state|declare)\s+(?:the\s+)?warranty duration"
)
TIME_UNIT = r"(?:ماه(?:ه)?|سال(?:ه)?|months?|years?)\b"
AMOUNT = rf"\d+\s*{TIME_UNIT}"
DURATION = re.compile(r"(?<!\w)" + AMOUNT)
MONTH = re.compile(r"(\d+)\s*(?:ماه(?:ه)?|months?)\b")
MINIMUM = r"(?:حداقل|دست\s*کم|at least|minimum(?: of)?)"
MIN_MONTHS = re.compile(MINIMUM + r"\s*" + MONTH.pattern)
QUALIFIER = re.compile(
    r"حداکثر|تا سقف|\bتا\b|\bیا\b|در صورت|چنانچه|\bاگر\b|مشروط|"
    r"حدود|کمتر از|بیشتر از|نیست|ندارد|نمی\s*\w+|نباشد|نباید|عدم|بدون|فاقد|"
    r"استثنا(?:ی)?|مستثن[ای]|به جز|بجز|غیر از|خارج از پوشش|"
    r"\b(?:no|not|never|if|or|except|unless|conditional|without|cannot)\b|n't\b|"
    r"up to|less than|more than|\bexclud(?:e[sd]?|ing)\b|\d\s*[-–/.,٫]\s*\d"
)
START_EVENTS = {
    "نصب": r"از\s+(?:(?:زمان|تاریخ|روز)\s+)?نصب\b|from\s+(?:the\s+)?(?:date\s+of\s+)?installation",
    "تحویل": r"از\s+(?:(?:زمان|تاریخ|روز)\s+)?تحویل\b|from\s+(?:the\s+)?(?:date\s+of\s+)?delivery",
    "تاریخ ساخت": r"از\s+(?:زمان|تاریخ|روز)\s+ساخت|from\s+(?:the\s+)?manufacture date",
}
ATTACHMENT = re.compile(r"\b(?:پیوست|ضمیمه|attachment)\s*[:：]?\s*(?:«([^»]+)»|\"([^\"]+)\"|([\w.-]+\.pdf)\b)")
ATTACHMENT_CONTINUATION = re.compile(r"\s*(?:،|,|\bو\b|\band\b)\s*(?:«([^»]+)»|\"([^\"]+)\")")
NUMBER_WORDS = {word: str(number) for number, word in enumerate(
    ("یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه", "ده"), 1
)}
ATTACHMENT_NUMBER = rf"(?:\d+|{'|'.join(NUMBER_WORDS)})\b"
NUMBERED_ATTACHMENT = re.compile(
    rf"\b(?:پیوست|ضمیمه)(?:\s*های)?\s*(?:شماره\s*)?({ATTACHMENT_NUMBER})"
)
NUMBERED_CONTINUATION = re.compile(rf"\s*(?:،|,|\bو\b)\s*({ATTACHMENT_NUMBER})")
REQUIRED = re.compile(r"الزامی|ضروری|باید|ارائه شود|تحویل شود|\b(?:required|must|shall)\b")
SIGNED_ATTACHMENT = re.compile(r"(?:همگی\s+)?ممهور به مهر.+(?:ممضی|امضا).+باشد")
OPTIONAL = re.compile(r"اختیاری|الزامی نیست|ضروری نیست|\b(?:optional|not required)\b")
DOCUMENT = re.compile(r"\b(?:مدرک|گواهی|مستندات|certificate|document)\b")
DOCUMENT_SUBJECT = rf"(?:(?:اصل|the)\s+)?{DOCUMENT.pattern}"
DOCUMENT_BOUNDARY = re.compile(rf"\s+(?:و|and)\s+(?=(?:پیوست|ضمیمه|attachment)\b|{DOCUMENT_SUBJECT})")
DELIVERY = re.compile(
    r"\b(?:پس از (?:عقد|امضای) قرارداد|بعد از (?:عقد|امضای) قرارداد|"
    r"هنگام (?:تحویل|نصب)|در مرحله (?:تحویل|نصب|عقد قرارداد)|"
    r"همراه (?:پیشنهاد|کالا)|(?:after|upon) (?:contract signing|delivery|installation)|with the bid)\b"
)
AMENDMENT_HEADING = re.compile(r"(?:اصلاحیه(?:\s*شماره)?|amendment(?:\s+no\.?)?)\s*[:#]?\s*\d+[.:]?")

CHECK_TITLES = {
    "declaration": "اعلام مدت گارانتی",
    "minimum": "حداقل مدت گارانتی",
    "start": "زمان شروع گارانتی",
    "attachment": "پیوست نام‌برده",
    "delivery": "مرحلهٔ تحویل مدرک",
}
REVIEW = "نیاز به بررسی"
MATCH = "عبارت هم‌خوان"
DIFFERENCE = "اختلاف در متن"
FOUND = "عبارت پیدا شد"
MISSING = "پیوست پیدا نشد"
OPEN_STATUSES = {REVIEW, DIFFERENCE, MISSING}


def normalize(text):
    text = re.sub(r"[\u064b-\u065f\u0670]", "", text)
    return " ".join(text.translate(str.maketrans(
        "يكۀة۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩\u200c", "یکهه01234567890123456789 "
    )).split()).casefold()


def clauses(pages):
    for page in pages:
        lines = []
        for line in page.text.splitlines():
            left = normalize(lines[-1]) if lines else ""
            right = normalize(line)
            # shortcut: join explicit warranty continuations within a page, until PDF layout is available.
            continues = (
                re.search(rf"{AMOUNT}$", left)
                and re.match(WARRANTY, right)
                or re.search(rf"{WARRANTY}$", left)
                and re.match(rf"(?:به مدت\s+|{MINIMUM}\s*)?{AMOUNT}|از\s+|from\s+", right)
                or re.search(rf"(?:{MINIMUM}|مدت)\s*\d+$", left)
                and re.match(TIME_UNIT, right)
            )
            if continues:
                lines[-1] += "\n" + line
            else:
                lines.append(line)
        for line in lines:
            for passage in re.split(r"(?<=[.!؟؛;])\s+", line.strip()):
                if passage:
                    yield Clause(Evidence(page, passage), normalize(passage))


def warranty_text(text):
    text = MODEL.sub("", text)
    text = REFERENCE.sub("", text)
    return " ".join(text.split())


def warranty_duration(text):
    count = rf"(?:{MINIMUM}\s*)?({AMOUNT})"
    found = re.search(
        rf"{WARRANTY}\s*[:،,]?\s*(?:(?:به مدت|برای|of|is)\s+)?{count}|"
        rf"{count}\s+{WARRANTY}", text
    )
    if found and len(DURATION.findall(text)) == 1 and not QUALIFIER.search(text):
        return found[1] or found[2]
    return None


def warranty_event(text, shorthand=False):
    if QUALIFIER.search(text):
        return None
    events = [event for event, pattern in START_EVENTS.items() if re.search(pattern, text)]
    if len(events) != 1:
        return None
    event = events[0]
    event_pattern = START_EVENTS[event]
    source = rf"{WARRANTY}(?:\s+(?:بدنه|قطعات|کامل|parts|housing))?(?:\s+(?:به مدت\s+)?(?:{MINIMUM}\s*)?{AMOUNT})?"
    if re.search(rf"{source}\s*(?:محاسبه می شود\s+|starts?\s+|begins?\s+)?(?:{event_pattern})", text):
        return event
    if re.search(rf"(?:{event_pattern})\s+(?:ضمانت|تضمین)\s+(?:می\s+)?(?:شود|نماید|کند)", text):
        return event
    if shorthand and re.search(rf"(?:{MINIMUM}\s*)?{AMOUNT}\s+(?:{event_pattern})", text):
        return event
    return None


def attachment_names(text):
    for match in ATTACHMENT.finditer(text):
        yield next(part.strip() for part in match.groups() if part)
        end = match.end()
        while continuation := ATTACHMENT_CONTINUATION.match(text, end):
            yield next(part.strip() for part in continuation.groups() if part)
            end = continuation.end()
    for match in NUMBERED_ATTACHMENT.finditer(text):
        yield "شماره " + NUMBER_WORDS.get(match[1], match[1])
        end = match.end()
        while continuation := NUMBERED_CONTINUATION.match(text, end):
            number = continuation[1]
            yield "شماره " + NUMBER_WORDS.get(number, number)
            end = continuation.end()


def requirements(clause, amendment=False):
    text = REPLACEMENT.sub("", clause.text) if amendment else clause.text
    if re.search(WARRANTY, text) or amendment:
        if DECLARATION.search(text):
            yield "declaration", True
        if minimum := MIN_MONTHS.search(text):
            cleaned = warranty_text(text)
            duration = warranty_duration(cleaned)
            months = MONTH.fullmatch(duration) if duration else None
            if (months and int(months[1]) == int(minimum[1])) or (
                amendment and MIN_MONTHS.match(cleaned.strip()) and not QUALIFIER.search(cleaned)
                and len(DURATION.findall(cleaned)) == 1
            ):
                yield "minimum", int(minimum[1])
            else:
                yield "minimum", None
        if any(re.search(p, text) for p in START_EVENTS.values()):
            yield "start", warranty_event(warranty_text(text), shorthand=amendment)
    pending = []
    for part in DOCUMENT_BOUNDARY.split(text):
        if re.match(DOCUMENT_SUBJECT, part):
            pending.clear()
        pending.extend(attachment_names(part))
        if OPTIONAL.search(part) or QUALIFIER.search(warranty_text(part)):
            pending.clear()
        elif REQUIRED.search(part) or (NUMBERED_ATTACHMENT.search(part) and SIGNED_ATTACHMENT.search(part)):
            for name in pending:
                yield "attachment", name
            pending.clear()
            if DOCUMENT.search(part) and (stages := set(DELIVERY.findall(part))):
                yield "delivery", next(iter(stages)) if len(stages) == 1 else None


def controls_for(clause, amendment=False):
    return {(kind, attachment_key(value) if kind == "attachment" else ""): (value, clause)
            for kind, value in requirements(clause, amendment)}


def finding(kind, clause, status, detail, seller=(), source=None, subject=""):
    models, coverage = clause.scope
    buyer = [clause.evidence] if not source or source == clause else [source.evidence, clause.evidence]
    return {
        "key": [kind, clause.reference or clause.text, list(models), list(coverage),
                clause.evidence.page.file, clause.evidence.page.number, clause.text, subject],
        "title": CHECK_TITLES[kind],
        "status": status, "detail": detail,
        "buyer": buyer, "seller": list(seller),
    }


def compare_warranty(kind, expected, clause, seller):
    models, coverage = clause.scope
    candidates = []
    for item in seller:
        if len(models) != 1 or len(coverage) > 1 or item.scope != clause.scope:
            continue
        text = warranty_text(item.text)
        if kind == "start" and not any(re.search(p, text) for p in START_EVENTS.values()):
            continue
        if kind != "start" and not DURATION.search(text) and not QUALIFIER.search(text):
            continue
        candidates.append(item)
    evidence = [item.evidence for item in candidates]
    if len(candidates) == 1 and expected is not None:
        text = warranty_text(candidates[0].text)
        if kind == "start":
            if event := warranty_event(text):
                return (MATCH if event == expected else DIFFERENCE,
                        f"مبدأ خریدار «{expected}» و مبدأ فروشنده «{event}» است.", evidence)
        else:
            amount = warranty_duration(text)
            if kind == "declaration" and amount:
                return FOUND, f"فروشنده مدت «{amount}» را برای همین کالا نوشته است.", evidence
            months = MONTH.fullmatch(amount) if amount else None
            if months and not MIN_MONTHS.search(text):
                offered = int(months[1])
                return (MATCH if offered >= expected else DIFFERENCE,
                        f"خریدار حداقل {expected} ماه خواسته و فروشنده {offered} ماه نوشته است.", evidence)
    if len(models) == 1 and not evidence:
        return REVIEW, "شاهدی برای همین مدل و پوشش در متن خوانای فروشنده پیدا نشد.", evidence
    return REVIEW, "برای این بند، مدل، پوشش و عبارت گارانتی را در هر دو طرف بررسی کنید.", evidence


def attachment_key(name):
    stem = PurePath(name.replace("\\", "/")).name.removesuffix(".pdf")
    if match := NUMBERED_ATTACHMENT.fullmatch(stem):
        return "شماره" + NUMBER_WORDS.get(match[1], match[1])
    return re.sub(r"[\s_-]+", "", stem)


def attachment_evidence(name, seller_pages, seller_files):
    wanted = attachment_key(name)
    declared = {}
    for page in seller_pages:
        heading = next((line.strip() for line in page.text.splitlines() if line.strip()), "")
        label = normalize(heading)
        if (ATTACHMENT.fullmatch(label) or NUMBERED_ATTACHMENT.match(label)) and any(
            attachment_key(name) == wanted for name in attachment_names(label)
        ):
            declared.setdefault(page.file, Evidence(page, heading))
    for file, filename in seller_files:
        if attachment_key(normalize(filename)) == wanted:
            declared.setdefault(file, Evidence(Page(file, 0, ""), ""))
    return list(declared.values())


def review(buyer_pages, seller_pages, *, seller_files=(), amendments=()):
    # shortcut: explicit wording and named scopes only, until an approved model is available.
    buyer = list(clauses(buyer_pages))
    seller_pages = list(seller_pages)
    seller = list(clauses(seller_pages))
    warranties = [clause for clause in seller if re.search(WARRANTY, clause.text)]
    controls = [controls_for(clause) for clause in buyer]
    ambiguous = []
    headings = {}
    amendment_files = set()
    for amendment in clauses(amendments):
        file = amendment.evidence.page.file
        if AMENDMENT_HEADING.fullmatch(amendment.text):
            headings.setdefault(file, amendment)
            continue
        targets = [i for i, original in enumerate(buyer) if controls[i] and amendment.reference
                   and original.reference == amendment.reference]
        changed = controls_for(amendment, amendment=True)
        amended_models, amended_coverage = amendment.scope
        if len(targets) == 1 and REPLACEMENT.match(amendment.text) and changed:
            index = targets[0]
            models, coverage = buyer[index].scope
            if (not amended_models or amended_models == models) and (not amended_coverage or amended_coverage == coverage):
                if all(value is not None for value, _ in changed.values()):
                    amendment_files.add(file)
                    if any(kind == "attachment" for kind, _ in changed):
                        controls[index] = {key: value for key, value in controls[index].items()
                                           if key[0] != "attachment"}
                    controls[index].update(changed)
                    continue
        if not (amendment.reference or changed or re.search(WARRANTY, amendment.text)
                or ATTACHMENT.search(amendment.text) or NUMBERED_ATTACHMENT.search(amendment.text)
                or DELIVERY.search(amendment.text)
                or re.search(r"تغییر|اصلاحیه|جایگزین|\b(?:amended|updated|replaced|changed)\b", amendment.text)):
            continue
        # An unknown reference can affect any clause. An explicit reference limits the uncertainty.
        amendment_files.add(file)
        ambiguous.append((amendment, targets))
    ambiguous.extend((heading, []) for file, heading in headings.items() if file not in amendment_files)

    findings = []
    for index, clause in enumerate(buyer):
        for (kind, subject), (value, source) in controls[index].items():
            uncertainty = [item.evidence for item, targets in ambiguous if not targets or index in targets]
            if uncertainty:
                row = finding(kind, clause, REVIEW, "اثر اصلاحیه بر این بند روشن نیست.", source=source, subject=subject)
                row["buyer"].extend(uncertainty)
            elif kind == "delivery" and value is None:
                row = finding(kind, clause, REVIEW, "موعد تحویل مدرک در این بند روشن نیست.", source=source)
            elif kind == "delivery":
                row = finding(kind, clause, "موعد تحویل مدرک", f"مرحلهٔ تحویل طبق سند خریدار «{value}» است.", source=source)
            elif kind == "attachment":
                matches = attachment_evidence(value, seller_pages, seller_files)
                status = FOUND if matches else MISSING
                if any(item.quote for item in matches):
                    detail = f"پیوست «{value}» با عنوان داخل PDF تطبیق دارد."
                elif matches:
                    detail = f"پیوست «{value}» فقط با نام فایل تطبیق دارد. محتوای فایل را بررسی کنید."
                else:
                    detail = f"پیوست «{value}» در فهرست فایل‌ها یا عنوان پیوست‌ها پیدا نشد. بستهٔ پیشنهاد را بررسی کنید."
                row = finding(kind, clause, status, detail, matches, source, subject)
            else:
                status, detail, evidence = compare_warranty(kind, value, clause, warranties)
                if kind == "minimum" and status == DIFFERENCE:
                    detail += " مدت گارانتی پیشنهاد را به حداقل خواسته‌شده برسانید."
                elif kind == "start" and status == DIFFERENCE:
                    detail += " مبدأ گارانتی پیشنهاد را با بند خریدار تطبیق دهید."
                row = finding(kind, clause, status, detail, evidence, source)
            findings.append(row)
    for item, _ in ambiguous:
        findings.append({
            "key": ["amendment", item.text], "title": "اثر اصلاحیه نامعلوم",
            "status": REVIEW, "detail": "بند مرجع یا متن تغییر با اطمینان تعیین نشد.",
            "buyer": [item.evidence], "seller": [],
        })
    return findings


def mark_changes(findings, previous):
    def identity(row):
        return repr(row.get("key"))

    counts = Counter(map(identity, findings))
    prior_counts = Counter(map(identity, previous))
    prior = {identity(row): row for row in previous}
    legacy_counts = Counter(repr(row["key"][:4]) for row in findings)
    for row in findings:
        key = identity(row)
        legacy = repr(row["key"][:4])
        before = prior.get(key, {})
        if not before and legacy_counts[legacy] == prior_counts[legacy] == 1:
            before = prior[legacy]
        if counts[key] != 1 or prior_counts[key] > 1:
            continue
        if row["status"] in OPEN_STATUSES:
            row["change"] = "باز" if before.get("status") in OPEN_STATUSES else "تازه"
        elif row["status"] in {MATCH, FOUND} and row["seller"] and before.get("status") in OPEN_STATUSES:
            row["change"] = "رفع‌شده"
