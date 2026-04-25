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

HEADERS = {
    "User-Agent": "Mozilla/5.0 GovernmentNursingVacancyAlert/4.0"
}

# Direct official vacancy links.
# These are checked first because listing pages sometimes do not expose all valid links properly.
DIRECT_VACANCY_LINKS = [
    {
        "source": "AIIMS Rishikesh",
        "title": "Project Nurse - Department of Anaesthesia, AIIMS Rishikesh",
        "url": "https://aiimsrishikesh.edu.in/images/upload_documents/adv%20anesthisia%2011th%20april%202026.pdf",
        "type": "Government Contract",
    },
    {
        "source": "UKMSSB Uttarakhand",
        "title": "Health Worker Female / ANM - 335 Posts",
        "url": "https://ukmssb.org/wp-content/uploads/2026/04/Detail-advertisment-335-Post-ANM.pdf",
        "type": "Government Regular",
    },
    {
        "source": "UKMSSB Uttarakhand",
        "title": "Short Advertisement - Health Worker Female / ANM - 335 Posts",
        "url": "https://ukmssb.org/wp-content/uploads/2026/04/Advertisment-ANM-335.pdf",
        "type": "Government Regular",
    },
]

# Government / government-contract listing pages only.
SOURCE_PAGES = [
    ("BECIL Vacancies", "https://www.becil.com/Vacancies"),
    ("BECIL Careers", "https://www.becil.com/careers"),

    ("AIIMS Delhi Recruitment", "https://www.aiims.edu/index.php/en/notices/recruitment/aiims-recruitment"),
    ("AIIMS Rishikesh Jobs", "https://aiimsrishikesh.edu.in/job-new.php"),
    ("AIIMS Rishikesh Project Jobs", "https://aiimsrishikesh.edu.in/a1_1/?page_id=6279"),

    ("DSSSB Vacancies", "https://dsssb.delhi.gov.in/dsssb-vacancies"),
    ("Delhi Health Vacancies", "https://health.delhi.gov.in/vacancy"),
    ("Delhi Health Latest Vacancy", "https://health.delhi.gov.in/health/latest-vacancy"),
    ("Delhi State Health Mission", "https://dshm.delhi.gov.in/mis/frmRecruitmentNHM.html"),

    ("VMMC Safdarjung Recruitment", "https://vmmc-sjh.mohfw.gov.in/recruitment"),
    ("RML Hospital", "https://rmlh.nic.in"),
    ("LHMC", "https://lhmc-hosp.gov.in"),
    ("ESIC Recruitment", "https://www.esic.gov.in/recruitments"),

    ("NHM Haryana Jobs", "https://nhmharyana.gov.in/page?id=37"),
    ("UKMSSB Uttarakhand", "https://ukmssb.org"),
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
    "auxiliary nurse midwife",
    "health worker female",
    "health worker (female)",
    "female health worker",
    "public health nurse",
    "community health officer",
    "cho",
    "महिला स्वास्थ्य कार्यकर्ता",
    "स्वास्थ्य कार्यकर्ता",
    "नर्स",
]

VACANCY_KEYWORDS = [
    "advertisement",
    "recruitment",
    "vacancy",
    "apply",
    "apply online",
    "online application",
    "application form",
    "applications are invited",
    "walk-in",
    "walk in",
    "contractual",
    "contract basis",
    "purely contractual",
    "regular",
    "notification",
    "manpower",
    "deployment",
    "engagement",
    "विज्ञप्ति",
    "विज्ञापन",
    "भर्ती",
    "ऑनलाइन आवेदन",
]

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
    "tender",
    "auction",
]

PRIVATE_REJECT_KEYWORDS = [
    "apna",
    "indeed",
    "glassdoor",
    "naukri",
    "shine.com",
    "monster",
    "timesjobs",
    "private limited",
    "pvt ltd",
    "pvt. ltd",
    "clinic",
    "sehgal clinic",
    "jobyatra",
    "yodha publication",
    "ifanflex",
    "apollo hospitals enterprise limited",
    "fortis healthcare limited",
    "work from office",
    "monthly salary",
]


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
    try:
        response = requests.get(url, headers=HEADERS, timeout=45)
        response.raise_for_status()
        return response.content
    except requests.exceptions.SSLError:
        response = requests.get(url, headers=HEADERS, timeout=45, verify=False)
        response.raise_for_status()
        return response.content


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def html_text(content: bytes) -> str:
    soup = BeautifulSoup(content, "html.parser")
    return clean_text(soup.get_text(" ", strip=True))


def extract_pdf_text(content: bytes, max_pages: int = 6) -> str:
    try:
        reader = PdfReader(io.BytesIO(content))
        pages = []
        for page in reader.pages[:max_pages]:
            pages.append(page.extract_text() or "")
        return clean_text("\n".join(pages))
    except Exception:
        return ""


def is_pdf_url(url: str) -> bool:
    return ".pdf" in url.lower()


def get_detail_text(url: str) -> str:
    try:
        content = fetch_url(url)
        if is_pdf_url(url):
            return extract_pdf_text(content, max_pages=8)
        return html_text(content)
    except Exception:
        return ""


def has_any(text: str, keywords: list[str]) -> bool:
    text_lower = text.lower()
    return any(keyword.lower() in text_lower for keyword in keywords)


def has_nursing_keyword(text: str) -> bool:
    return has_any(text, NURSING_KEYWORDS)


def has_vacancy_keyword(text: str) -> bool:
    return has_any(text, VACANCY_KEYWORDS)


def is_ignored(text: str) -> bool:
    return has_any(text, IGNORE_KEYWORDS)


def is_private_or_job_portal(text: str) -> bool:
    return has_any(text, PRIVATE_REJECT_KEYWORDS)


def parse_date_dd_mm_yyyy(day: str, month: str, year: str) -> date | None:
    try:
        d, m, y = int(day), int(month), int(year)
        if y < 100:
            y += 2000
        return date(y, m, d)
    except Exception:
        return None


def extract_dates(text: str) -> list[date]:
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
    text = clean_text(text)
    lower = text.lower()

    # Prefer dates near deadline phrases.
    deadline_patterns = [
        r"(last date.{0,180})",
        r"(closing date.{0,180})",
        r"(last date of application.{0,180})",
        r"(last date for submission.{0,180})",
        r"(last date for receipt.{0,180})",
        r"(last date of receiving applications.{0,180})",
        r"(receiving applications.{0,180})",
        r"(online application.{0,180})",
        r"(apply online.{0,180})",
        r"(application should reach.{0,180})",
        r"(application must reach.{0,180})",
        r"(upto.{0,180})",
        r"(up to.{0,180})",
        r"(till.{0,180})",
        r"(before.{0,180})",
        r"(on or before.{0,180})",
        r"(अन्तिम तिथि.{0,180})",
        r"(अंतिम तिथि.{0,180})",
        r"(आवेदन की अंतिम तिथि.{0,180})",
        r"(ऑनलाईन आवेदन.{0,180})",
        r"(ऑनलाइन आवेदन.{0,180})",
    ]

    nearby_dates = []
    for pattern in deadline_patterns:
        for match in re.finditer(pattern, lower, flags=re.IGNORECASE):
            segment = text[match.start(): match.end()]
            nearby_dates.extend(extract_dates(segment))

    future_nearby_dates = [d for d in nearby_dates if d >= TODAY]
    if future_nearby_dates:
        return max(future_nearby_dates)

    # Fallback: latest future date in notice.
    all_dates = extract_dates(text)
    future_dates = [d for d in all_dates if d >= TODAY]
    if future_dates:
        return max(future_dates)

    return None


def validate_direct_item(item: dict) -> dict | None:
    detail_text = get_detail_text(item["url"])
    combined = clean_text(f"{item['source']} {item['title']} {item['url']} {detail_text[:10000]}")

    if is_private_or_job_portal(combined):
        return None

    if is_ignored(combined):
        return None

    deadline = extract_deadline(combined)
    if not deadline or deadline < TODAY:
        return None

    return {
        "source": item["source"],
        "title": item["title"],
        "url": item["url"],
        "deadline": deadline,
        "type": item.get("type", "Government / Government Contract"),
    }


def candidate_is_active(title: str, url: str, source_name: str) -> dict | None:
    base_text = clean_text(f"{source_name} {title} {url}")

    if is_private_or_job_portal(base_text):
        return None

    if is_ignored(base_text):
        return None

    if not has_nursing_keyword(base_text):
        return None

    if not has_vacancy_keyword(base_text):
        return None

    detail_text = get_detail_text(url)
    combined = clean_text(f"{base_text} {detail_text[:10000]}")

    if is_private_or_job_portal(combined):
        return None

    if is_ignored(combined):
        return None

    if not has_nursing_keyword(combined):
        return None

    if not has_vacancy_keyword(combined):
        return None

    deadline = extract_deadline(combined)
    if not deadline or deadline < TODAY:
        return None

    return {
        "source": source_name,
        "title": title[:220],
        "url": url,
        "deadline": deadline,
        "type": "Government / Government Contract",
    }


def extract_links_from_source(source_name: str, source_url: str) -> list[dict]:
    try:
        content = fetch_url(source_url)
    except Exception:
        return []

    soup = BeautifulSoup(content, "html.parser")
    candidates = []

    # Link-based discovery
    for a in soup.find_all("a", href=True):
        title = clean_text(a.get_text(" ", strip=True))
        href = a["href"]
        full_url = urljoin(source_url, href)
        combined = clean_text(f"{title} {full_url}")

        if (
            has_nursing_keyword(combined)
            and has_vacancy_keyword(combined)
            and not is_ignored(combined)
            and not is_private_or_job_portal(combined)
        ):
            candidates.append((title or "Nursing vacancy link found", full_url))

    results = []
    seen_urls = set()

    for title, url in candidates:
        if url in seen_urls:
            continue
        seen_urls.add(url)

        active_item = candidate_is_active(title, url, source_name)
        if active_item:
            results.append(active_item)

    return results[:10]


def format_deadline(deadline: date | None) -> str:
    return deadline.strftime("%d-%m-%Y") if deadline else "Check official page"


def format_message(results: list[dict]) -> str:
    today = datetime.now().strftime("%d-%m-%Y")

    if not results:
        return (
            f"Daily Govt Nursing Vacancy Alert - {today}\n\n"
            "No confirmed ACTIVE government/government-contract nursing vacancy found today.\n\n"
            "Private jobs are excluded.\n"
            "Rejected: private hospitals, private clinics, job portals, admissions, results, interview lists, circulars, seniority lists, and notices without a valid future last date.\n\n"
            "Checked official sources: BECIL, AIIMS, DSSSB, Delhi Health, DSHM/NHM Delhi, VMMC/Safdarjung, RML, LHMC, ESIC, NHM Haryana, UKMSSB."
        )

    lines = [
        f"Daily Govt Nursing Vacancy Alert - {today}",
        "",
        "Confirmed ACTIVE government/government-contract nursing openings:",
        "",
    ]

    for i, item in enumerate(results, start=1):
        lines.append(f"{i}. {item['title']}")
        lines.append(f"Type: {item['type']}")
        lines.append(f"Source: {item['source']}")
        lines.append(f"Last date: {format_deadline(item['deadline'])}")
        lines.append(f"Link: {item['url']}")
        lines.append("")

    lines.append("Note: Open official notification and verify eligibility, category, fee, experience and joining location before applying.")
    return "\n".join(lines)


def main():
    all_results = []

    # 1. Check direct official links first.
    for item in DIRECT_VACANCY_LINKS:
        validated = validate_direct_item(item)
        if validated:
            all_results.append(validated)

    # 2. Then discover from official listing pages.
    for source_name, source_url in SOURCE_PAGES:
        try:
            all_results.extend(extract_links_from_source(source_name, source_url))
        except Exception:
            continue

    # Deduplicate by URL.
    unique = []
    seen_urls = set()

    for item in all_results:
        if item["url"] not in seen_urls:
            unique.append(item)
            seen_urls.add(item["url"])

    unique.sort(key=lambda x: x["deadline"] or date(2099, 12, 31))

    message = format_message(unique[:25])

    for start in range(0, len(message), 3500):
        send_telegram(message[start:start + 3500])


if __name__ == "__main__":
    main()
