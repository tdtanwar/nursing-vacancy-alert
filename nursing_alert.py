import os
import re
import io
import requests
from bs4 import BeautifulSoup
from datetime import datetime, date
from urllib.parse import urljoin
from pypdf import PdfReader

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

TODAY = date.today()

SOURCES = [
    ("AIIMS Delhi Recruitment", "https://www.aiims.edu/index.php/en/notices/recruitment/aiims-recruitment"),
    ("AIIMS Rishikesh Jobs", "https://aiimsrishikesh.edu.in/job-new.php"),
    ("DSSSB Vacancies", "https://dsssb.delhi.gov.in/dsssb-vacancies"),
    ("Delhi Health Vacancies", "https://health.delhi.gov.in/vacancy"),
    ("Delhi Health Latest Vacancy", "https://health.delhi.gov.in/health/latest-vacancy"),
    ("VMMC Safdarjung Recruitment", "https://vmmc-sjh.mohfw.gov.in/recruitment"),
    ("RML Hospital", "https://rmlh.nic.in"),
    ("LHMC", "https://lhmc-hosp.gov.in"),
    ("ESIC Recruitment", "https://www.esic.gov.in/recruitments"),
    ("NHM Haryana Jobs", "https://nhmharyana.gov.in/page?id=37"),
    ("UKMSSB Uttarakhand", "https://ukmssb.org"),
    ("Fortis Careers", "https://www.fortishealthcare.com/careers-at-Fortis-basic"),
    ("Apna Staff Nurse Delhi", "https://apna.co/jobs/title_staff_nurse-jobs-in-new_delhi"),
    ("Indeed Nurse Delhi", "https://in.indeed.com/q-nurse-l-delhi-jobs.html"),
]

NURSING_KEYWORDS = [
    "nursing officer",
    "staff nurse",
    "project nurse",
    "nurse",
    "gnm",
    "b.sc nursing",
    "b.sc. nursing",
    "bsc nursing",
    "anm",
    "health worker female",
    "health worker (female)",
    "महिला स्वास्थ्य कार्यकर्ता",
    "स्वास्थ्य कार्यकर्ता",
]

# Strong reject list: these are not active job openings
IGNORE_KEYWORDS = [
    "result",
    "answer key",
    "admit card",
    "shortlisted",
    "selected candidates",
    "final result",
    "rejected",
    "interview result",
    "interview notification",
    "interview schedule",
    "list of applicants",
    "list of eligible candidates",
    "seniority list",
    "office order",
    "circular",
    "allotment",
    "residential complex",
    "higher studies",
    "induction training",
    "college of nursing",
    "b.sc. nursing admissions",
    "b.sc nursing admissions",
    "admission",
    "admissions",
    "cne department",
    "training",
    "notice for gem bid",
    "procurement",
    "corrigendum only",
    "addendum only",
    "minutes of meeting",
    "roster",
    "charge of nursing superintendent",
]

# Words that usually indicate an actual open vacancy
VACANCY_KEYWORDS = [
    "advertisement",
    "recruitment",
    "walk-in",
    "walk in",
    "apply online",
    "online application",
    "applications are invited",
    "vacancy",
    "contractual",
    "contract basis",
    "regular",
    "notification",
    "विज्ञप्ति",
    "विज्ञापन",
    "ऑनलाइन आवेदन",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 NursingVacancyAlert/2.0"
}

def send_telegram(message: str) -> None:
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": True,
    }
    response = requests.post(api_url, json=payload, timeout=30)
    response.raise_for_status()

def fetch_url(url: str) -> bytes:
    response = requests.get(url, headers=HEADERS, timeout=35)
    response.raise_for_status()
    return response.content

def html_text(content: bytes) -> str:
    soup = BeautifulSoup(content, "html.parser")
    return soup.get_text(" ", strip=True)

def extract_pdf_text(content: bytes, max_pages: int = 3) -> str:
    try:
        reader = PdfReader(io.BytesIO(content))
        pages = []
        for page in reader.pages[:max_pages]:
            pages.append(page.extract_text() or "")
        return "\n".join(pages)
    except Exception:
        return ""

def is_pdf_url(url: str) -> bool:
    return ".pdf" in url.lower()

def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()

def has_any(text: str, keywords: list[str]) -> bool:
    t = text.lower()
    return any(k.lower() in t for k in keywords)

def is_ignored(text: str) -> bool:
    return has_any(text, IGNORE_KEYWORDS)

def has_nursing_keyword(text: str) -> bool:
    return has_any(text, NURSING_KEYWORDS)

def has_vacancy_keyword(text: str) -> bool:
    return has_any(text, VACANCY_KEYWORDS)

def parse_date_dd_mm_yyyy(day: str, month: str, year: str) -> date | None:
    try:
        d, m, y = int(day), int(month), int(year)
        if y < 100:
            y += 2000
        return date(y, m, d)
    except Exception:
        return None

def extract_dates(text: str) -> list[date]:
    """
    Extract common Indian job notification date formats:
    04.05.2026
    04-05-2026
    04/05/2026
    04 May 2026
    4th May, 2026
    """
    text = clean_text(text)
    found = []

    # dd-mm-yyyy / dd.mm.yyyy / dd/mm/yyyy
    for m in re.finditer(r"\b([0-3]?\d)[./-]([01]?\d)[./-](20\d{2}|\d{2})\b", text):
        dt = parse_date_dd_mm_yyyy(m.group(1), m.group(2), m.group(3))
        if dt:
            found.append(dt)

    month_map = {
        "jan": 1, "january": 1,
        "feb": 2, "february": 2,
        "mar": 3, "march": 3,
        "apr": 4, "april": 4,
        "may": 5,
        "jun": 6, "june": 6,
        "jul": 7, "july": 7,
        "aug": 8, "august": 8,
        "sep": 9, "sept": 9, "september": 9,
        "oct": 10, "october": 10,
        "nov": 11, "november": 11,
        "dec": 12, "december": 12,
    }

    # 04 May 2026 / 4th May, 2026
    pattern = r"\b([0-3]?\d)(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(20\d{2})\b"
    for m in re.finditer(pattern, text, flags=re.IGNORECASE):
        day = int(m.group(1))
        mon_name = m.group(2).lower()
        year = int(m.group(3))
        mon = month_map.get(mon_name)
        if mon:
            try:
                found.append(date(year, mon, day))
            except Exception:
                pass

    return found

def extract_deadline(text: str) -> date | None:
    """
    Prefer dates near deadline/last-date text.
    If not found, use latest date in the document/page.
    """
    text = clean_text(text)
    lower = text.lower()

    deadline_patterns = [
        r"(last date.{0,120})",
        r"(closing date.{0,120})",
        r"(last date of application.{0,120})",
        r"(last date for submission.{0,120})",
        r"(apply online.{0,120})",
        r"(online application.{0,120})",
        r"(upto.{0,120})",
        r"(up to.{0,120})",
        r"(till.{0,120})",
        r"(before.{0,120})",
        r"(अंतिम तिथि.{0,120})",
        r"(आवेदन की अंतिम तिथि.{0,120})",
    ]

    nearby_dates = []
    for pat in deadline_patterns:
        for match in re.finditer(pat, lower, flags=re.IGNORECASE):
            segment = text[match.start(): match.end()]
            nearby_dates.extend(extract_dates(segment))

    future_nearby_dates = [d for d in nearby_dates if d >= TODAY]
    if future_nearby_dates:
        return max(future_nearby_dates)

    all_dates = extract_dates(text)
    future_dates = [d for d in all_dates if d >= TODAY]

    if future_dates:
        return max(future_dates)

    return None

def is_expired_or_old(text: str, deadline: date | None) -> bool:
    if deadline:
        return deadline < TODAY

    # If only old years are present and no 2026/current date, reject.
    lower = text.lower()
    has_old = any(y in lower for y in ["2023", "2024", "2025"])
    has_current_or_future = any(y in lower for y in ["2026", "2027"])
    if has_old and not has_current_or_future:
        return True

    return False

def get_detail_text(url: str) -> str:
    """
    Fetch linked PDF/page and extract text.
    """
    try:
        content = fetch_url(url)
        if is_pdf_url(url):
            return extract_pdf_text(content, max_pages=4)
        return html_text(content)
    except Exception:
        return ""

def candidate_is_active(title: str, url: str, source_name: str) -> tuple[bool, str, date | None]:
    """
    Return: (is_active, reason, deadline)
    """
    combined = clean_text(f"{source_name} {title} {url}")

    if is_ignored(combined):
        return False, "Rejected: result/circular/admission/internal notice", None

    if not has_nursing_keyword(combined):
        return False, "Rejected: no nursing keyword", None

    if not has_vacancy_keyword(combined):
        # Allow private job boards because their titles may be simple.
        private_sources = ["apna", "indeed", "fortis"]
        if not any(s in source_name.lower() for s in private_sources):
            return False, "Rejected: nursing word found, but not a vacancy/advt/apply notice", None

    detail = get_detail_text(url)
    detail_combined = clean_text(f"{combined} {detail[:5000]}")

    if is_ignored(detail_combined):
        return False, "Rejected after detail check: result/circular/admission/internal notice", None

    deadline = extract_deadline(detail_combined)

    # For government/official PDFs/pages, require a valid future deadline.
    private_sources = ["apna", "indeed", "fortis"]
    is_private_job_source = any(s in source_name.lower() for s in private_sources)

    if not is_private_job_source:
        if not deadline:
            return False, "Rejected: no valid future last date found", None
        if deadline < TODAY:
            return False, f"Rejected: deadline expired on {deadline.strftime('%d-%m-%Y')}", deadline

    if is_expired_or_old(detail_combined, deadline):
        return False, "Rejected: old/expired notice", deadline

    return True, "Active", deadline

def extract_links_from_source(source_name: str, source_url: str) -> list[dict]:
    """
    Fetch source page and return relevant active nursing vacancy links.
    """
    try:
        content = fetch_url(source_url)
    except Exception as e:
        return [{
            "source": source_name,
            "title": f"Could not fetch source: {e}",
            "url": source_url,
            "deadline": None,
            "status": "ERROR",
        }]

    soup = BeautifulSoup(content, "html.parser")
    candidates = []

    # Check links from source page
    for a in soup.find_all("a", href=True):
        title = clean_text(a.get_text(" ", strip=True))
        href = a["href"]
        full_url = urljoin(source_url, href)

        combined = f"{title} {full_url}"
        if has_nursing_keyword(combined) and not is_ignored(combined):
            candidates.append((title or "Nursing vacancy link found", full_url))

    # If source page itself contains nursing vacancy text
    page_text = html_text(content)
    if has_nursing_keyword(page_text) and has_vacancy_keyword(page_text) and not is_ignored(page_text):
        candidates.append(("Nursing vacancy found on source page", source_url))

    results = []
    seen = set()

    for title, url in candidates:
        if url in seen:
            continue
        seen.add(url)

        active, reason, deadline = candidate_is_active(title, url, source_name)

        if active:
            results.append({
                "source": source_name,
                "title": title[:180],
                "url": url,
                "deadline": deadline,
                "status": reason,
            })

    return results[:10]

def format_deadline(deadline: date | None) -> str:
    return deadline.strftime("%d-%m-%Y") if deadline else "Check official page"

def format_message(results: list[dict]) -> str:
    today = datetime.now().strftime("%d-%m-%Y")

    if not results:
        return (
            f"Daily Nursing Vacancy Alert - {today}\n\n"
            "No confirmed ACTIVE nursing vacancy found today.\n\n"
            "The script rejected old notices, results, admissions, circulars, seniority lists, interview lists, and items without a valid future last date.\n\n"
            "Checked: AIIMS Delhi, AIIMS Rishikesh, DSSSB, Delhi Health, VMMC/Safdarjung, RML, LHMC, ESIC, NHM Haryana, UKMSSB, Fortis, Apna, Indeed."
        )

    lines = [
        f"Daily Nursing Vacancy Alert - {today}",
        "",
        "Confirmed ACTIVE nursing openings:",
        "",
    ]

    for i, item in enumerate(results, start=1):
        lines.append(f"{i}. {item['title']}")
        lines.append(f"Source: {item['source']}")
        lines.append(f"Last date: {format_deadline(item['deadline'])}")
        lines.append(f"Link: {item['url']}")
        lines.append("")

    lines.append("Note: Open the official link and verify eligibility/category/fee before applying.")
    return "\n".join(lines)

def main():
    all_results = []

    for source_name, source_url in SOURCES:
        try:
            all_results.extend(extract_links_from_source(source_name, source_url))
        except Exception:
            continue

    # Deduplicate by URL
    unique = []
    seen_urls = set()

    for item in all_results:
        if item["url"] not in seen_urls:
            unique.append(item)
            seen_urls.add(item["url"])

    # Sort by deadline, items without deadline last
    unique.sort(key=lambda x: x["deadline"] or date(2099, 12, 31))

    message = format_message(unique[:20])

    # Telegram safe splitting
    for start in range(0, len(message), 3500):
        send_telegram(message[start:start + 3500])

if __name__ == "__main__":
    main()
