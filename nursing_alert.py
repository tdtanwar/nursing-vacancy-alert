import os
import re
import io
import time
import threading
import requests
from bs4 import BeautifulSoup
from datetime import datetime, date
from urllib.parse import urljoin, urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pypdf import PdfReader

try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass


BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

TODAY = date.today()
START_TIME = time.time()

# Keep these values practical.
# This is not a global timeout. Every source/link gets attempted.
REQUEST_TIMEOUT = (8, 25)  # connect timeout, read timeout
SOURCE_WORKERS = 10
CANDIDATE_WORKERS = 16

HEADERS = {
    "User-Agent": "Mozilla/5.0 GovernmentNursingVacancyAlert/8.0"
}

# -------------------------------------------------------------------
# Manually verified currently active official vacancies.
# These avoid misses when official PDFs are image-based or hard to parse.
# Remove/update after deadline passes.
# -------------------------------------------------------------------
PINNED_ACTIVE_VACANCIES = [
    {
        "title": "Staff Nurse (Trainee), T&S Grade C - 47 Posts",
        "source": "Northern Coalfields Limited (NCL) / Coal India",
        "type": "Government PSU / Regular Trainee",
        "deadline": date(2026, 5, 1),
        "last_time": "11:59 PM",
        "location": "Singrauli, Madhya Pradesh and Sonbhadra, Uttar Pradesh",
        "eligibility": "10+2 + B.Sc Nursing OR GNM Diploma + valid State Nursing Council registration",
        "url": "https://www.nclcil.in/media/documents/Notice-Eng.pdf",
    },
    {
        "title": "Health Worker Female / ANM - 335 Posts",
        "source": "UKMSSB Uttarakhand",
        "type": "Government Regular",
        "deadline": date(2026, 5, 4),
        "last_time": "5:00 PM",
        "location": "Uttarakhand",
        "eligibility": "ANM/Female Health Worker qualification and registration as per official notification",
        "url": "https://ukmssb.org/wp-content/uploads/2026/04/Detail-advertisment-335-Post-ANM.pdf",
    },
    {
        "title": "SSC Selection Post Phase XIV - Nursing Officer / Staff Nurse / Paramedical Posts",
        "source": "Staff Selection Commission",
        "type": "Central Government",
        "deadline": date(2026, 5, 4),
        "last_time": "11:00 PM",
        "location": "Posting depends on selected post code/user department",
        "eligibility": "Check post-code-wise qualification in SSC official post details",
        "url": "https://ssc.gov.in/rhq-selection-post/rhq-post-details",
    },
]

# -------------------------------------------------------------------
# Official government / PSU / government-contract source pages.
# Private job portals are intentionally excluded.
# -------------------------------------------------------------------
SOURCE_PAGES = [
    # SSC / Central
    ("SSC Main", "https://ssc.gov.in"),
    ("SSC Selection Post Details", "https://ssc.gov.in/rhq-selection-post/rhq-post-details"),

    # BECIL government contract manpower
    ("BECIL Vacancies", "https://www.becil.com/Vacancies"),
    ("BECIL Careers", "https://www.becil.com/careers"),

    # AIIMS / NORCET / central institutes
    ("AIIMS Exams", "https://aiimsexams.ac.in"),
    ("AIIMS Delhi Recruitment", "https://www.aiims.edu/index.php/en/notices/recruitment/aiims-recruitment"),
    ("AIIMS Rishikesh Jobs", "https://aiimsrishikesh.edu.in/job-new.php"),
    ("AIIMS Rishikesh New Job", "https://aiimsrishikesh.edu.in/a1_1/?page_id=2809"),
    ("AIIMS Rishikesh Project Jobs", "https://aiimsrishikesh.edu.in/a1_1/?page_id=6279"),
    ("AIIMS Raebareli Recruitment", "https://aiimsrbl.edu.in/recruitments"),
    ("AIIMS Gorakhpur Recruitment", "https://aiimsgorakhpur.edu.in/recruitment.php"),
    ("AIIMS Bathinda Recruitment", "https://aiimsbathinda.edu.in/recruitment"),
    ("AIIMS Bilaspur Recruitment", "https://www.aiimsbilaspur.edu.in/recruitment"),
    ("AIIMS Jammu Recruitment", "https://www.aiimsjammu.edu.in/recruitment"),
    ("PGIMER Chandigarh Recruitment", "https://pgimer.edu.in/PGIMER_PORTAL/PGIMERPORTAL/GlobalPages/JSP/Page_Data.jsp?dep_id=554"),
    ("JIPMER Jobs", "https://jipmer.edu.in/jobs"),

    # Delhi / NCR government health
    ("DSSSB Vacancies", "https://dsssb.delhi.gov.in/dsssb-vacancies"),
    ("DSSSB Latest Updates", "https://dsssb.delhi.gov.in/latest-updates"),
    ("DSSSB Recruitments", "https://dsssb.delhi.gov.in/recruitments"),
    ("Delhi Health Vacancies", "https://health.delhi.gov.in/vacancy"),
    ("Delhi Health Latest Vacancy", "https://health.delhi.gov.in/health/latest-vacancy"),
    ("Delhi State Health Mission", "https://dshm.delhi.gov.in/mis/frmRecruitmentNHM.html"),

    # Delhi central hospitals
    ("VMMC Safdarjung Recruitment", "https://vmmc-sjh.mohfw.gov.in/recruitment"),
    ("RML Hospital", "https://rmlh.nic.in"),
    ("LHMC", "https://lhmc-hosp.gov.in"),

    # ESIC / NHM / northern states
    ("ESIC Recruitment", "https://www.esic.gov.in/recruitments"),
    ("NHM Haryana Jobs", "https://nhmharyana.gov.in/page?id=37"),
    ("NHM UP Opportunities", "https://upnrhm.gov.in/Home/Opportunities"),
    ("NHM Punjab Careers", "https://nhm.punjab.gov.in/career1.aspx"),
    ("NHM Himachal Pradesh", "https://nrhmhp.gov.in"),
    ("UKMSSB Uttarakhand", "https://ukmssb.org"),
    ("HPRCA Himachal Notices", "https://hprca.hp.gov.in/press-note-notice"),
    ("Rajasthan Health", "https://rajswasthya.nic.in"),
    ("RSSB Rajasthan", "https://rssb.rajasthan.gov.in"),

    # PSU / central public sector where paramedical/nursing can appear
    ("NCL Recruitment", "https://www.nclcil.in/data-listing/pages/recruitment"),
    ("NCL Website", "https://www.nclcil.in"),
    ("Coal India Career", "https://www.coalindia.in/career-cil/"),
    ("SAIL Careers", "https://sailcareers.com"),
    ("BHEL Careers", "https://careers.bhel.in"),
    ("NTPC Careers", "https://careers.ntpc.co.in"),
    ("ONGC Careers", "https://ongcindia.com/web/eng/career/recruitment-notice"),
    ("IOCL Recruitment", "https://iocl.com/latest-job-opening"),
    ("GAIL Careers", "https://gailonline.com/CRApplyingGail.html"),
    ("HPCL Careers", "https://www.hindustanpetroleum.com/careers"),
    ("BPCL Careers", "https://www.bharatpetroleum.in/careers/current-openings.aspx"),
    ("DMRC Careers", "https://www.delhimetrorail.com/pages/en/career"),

    # Railways / defence / cantonment
    ("Indian Railways RRB Chandigarh", "https://www.rrbcdg.gov.in"),
    ("RRC Northern Railway", "https://www.rrcnr.org"),
    ("Northern Railway Recruitment", "https://nr.indianrailways.gov.in"),
    ("Indian Army Join", "https://joinindianarmy.nic.in"),
    ("DGAFMS", "https://dgafms24.onlineapplicationform.org/DGAFMS/"),
    ("Cantonment Board Delhi", "https://delhi.cantt.gov.in/recruitment/"),
    ("Cantonment Board Meerut", "https://meerut.cantt.gov.in/recruitment/"),
    ("Cantonment Board Ambala", "https://ambala.cantt.gov.in/recruitment/"),
]

NURSING_KEYWORDS = [
    "nursing officer", "staff nurse", "project nurse", "nurse", "nursing",
    "nursing sister", "sister grade", "sister grade-i", "sister grade-ii",
    "ward sister", "matron", "assistant matron", "public health nurse",
    "occupational health nurse", "infection control nurse", "clinical nurse",
    "clinical nurse specialist", "midwife", "midwifery",

    "gnm", "g.n.m", "general nursing",
    "b.sc nursing", "b.sc. nursing", "bsc nursing",
    "b.sc. (nursing)", "b.sc (nursing)",
    "m.sc nursing", "msc nursing",
    "anm", "a.n.m", "auxiliary nurse midwife", "auxiliary nursing midwifery",

    "health worker female", "health worker (female)", "female health worker",
    "female multipurpose health worker", "multi purpose health worker female",
    "multipurpose health worker female", "mpw female", "health assistant female",
    "community health officer", "cho",

    "paramedical staff", "paramedical", "medical attendant", "health attendant",
    "hospital attendant", "patient care", "patient care coordinator",

    "pharmacist", "physiotherapist", "radiographer", "lab technician",
    "laboratory technician", "medical lab technician", "technician pathological",
    "technician radiographer", "technician dental", "optometry", "refraction",

    "नर्स", "नर्सिंग", "स्टाफ नर्स", "नर्सिंग अधिकारी",
    "महिला स्वास्थ्य कार्यकर्ता", "स्वास्थ्य कार्यकर्ता महिला",
    "स्वास्थ्य कार्यकर्ता", "एएनएम", "ए.एन.एम",
    "सहायक नर्स", "मिडवाइफ", "परिचारिका",
]

VACANCY_KEYWORDS = [
    "advertisement", "advt", "employment notice", "notice", "notification",
    "recruitment", "vacancy", "vacancies", "apply", "apply online",
    "online application", "application form", "applications are invited",
    "online registration", "registration", "walk-in", "walk in", "walkin",
    "contractual", "contract basis", "purely contractual", "temporary",
    "regular", "trainee", "apprentice", "engagement", "deployment",
    "manpower", "direct recruitment", "post code", "combined examination",
    "common eligibility test", "nor cet", "norcet", "cbt", "computer based test",

    "विज्ञप्ति", "विज्ञापन", "भर्ती", "रिक्त", "रिक्ति", "रिक्तियां",
    "ऑनलाइन आवेदन", "ऑनलाईन आवेदन", "आवेदन", "सीधी भर्ती", "संविदा", "अनुबंध",
]

IGNORE_KEYWORDS = [
    "answer key", "admit card", "hall ticket", "shortlisted",
    "selected candidates", "final result", "provisional result",
    "interview result", "interview notification", "interview schedule",
    "schedule for interview", "list of applicants", "list of eligible candidates",
    "eligible candidates list", "ineligible candidates", "document verification schedule",
    "dv schedule", "marks", "score card", "rejected",

    "seniority list", "office order", "circular for higher studies",
    "allotment", "residential complex", "higher studies", "induction training",
    "college of nursing", "b.sc. nursing admissions", "b.sc nursing admissions",
    "admission notice", "admissions", "cne department", "training programme",
    "workshop", "notice for gem bid", "procurement", "minutes of meeting",
    "roster", "charge of nursing superintendent", "tender", "auction",
    "quotation", "corrigendum only", "addendum only",

    "परिणाम", "प्रवेश पत्र", "साक्षात्कार कार्यक्रम", "वरिष्ठता सूची", "कार्यालय आदेश",
]

PRIVATE_REJECT_KEYWORDS = [
    "apna", "indeed", "glassdoor", "naukri", "shine.com", "monster",
    "timesjobs", "private limited", "pvt ltd", "pvt. ltd", "clinic",
    "sehgal clinic", "jobyatra", "yodha publication", "ifanflex",
    "apollo hospitals enterprise limited", "fortis healthcare limited",
    "max healthcare", "work from office", "monthly salary",
]

fetch_cache = {}
fetch_cache_lock = threading.Lock()
source_errors = []


def log(message: str) -> None:
    elapsed = round(time.time() - START_TIME, 1)
    print(f"[{elapsed}s] {message}", flush=True)


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)
    adapter = requests.adapters.HTTPAdapter(
        pool_connections=50,
        pool_maxsize=50,
        max_retries=1,
    )
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


thread_local = threading.local()


def get_session() -> requests.Session:
    if not hasattr(thread_local, "session"):
        thread_local.session = make_session()
    return thread_local.session


def fetch_url(url: str) -> bytes:
    with fetch_cache_lock:
        if url in fetch_cache:
            return fetch_cache[url]

    session = get_session()

    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        content = response.content
    except requests.exceptions.SSLError:
        response = session.get(url, timeout=REQUEST_TIMEOUT, verify=False)
        response.raise_for_status()
        content = response.content

    with fetch_cache_lock:
        fetch_cache[url] = content

    return content


def send_telegram(message: str) -> None:
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": True,
    }
    response = requests.post(api_url, json=payload, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def html_text(content: bytes) -> str:
    soup = BeautifulSoup(content, "lxml")
    return clean_text(soup.get_text(" ", strip=True))


def extract_pdf_text(content: bytes, max_pages: int = 12) -> str:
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
    content = fetch_url(url)
    if is_pdf_url(url):
        return extract_pdf_text(content, max_pages=12)
    return html_text(content)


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

    for match in re.finditer(r"\b([0-3]?\d)[./-]([01]?\d)[./-](20\d{2}|\d{2})\b", text):
        dt = parse_date_dd_mm_yyyy(match.group(1), match.group(2), match.group(3))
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

    pattern = r"\b([0-3]?\d)(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s+(20\d{2})\b"
    for match in re.finditer(pattern, text, flags=re.IGNORECASE):
        day = int(match.group(1))
        mon_name = match.group(2).lower()
        year = int(match.group(3))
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

    deadline_patterns = [
        r"(last date.{0,350})",
        r"(closing date.{0,350})",
        r"(last date of application.{0,350})",
        r"(last date for submission.{0,350})",
        r"(last date for receipt.{0,350})",
        r"(last date of online submission.{0,350})",
        r"(last date of online registration.{0,350})",
        r"(online submission.{0,350})",
        r"(online registration.{0,350})",
        r"(receiving applications.{0,350})",
        r"(apply online.{0,350})",
        r"(application should reach.{0,350})",
        r"(application must reach.{0,350})",
        r"(upto.{0,350})",
        r"(up to.{0,350})",
        r"(till.{0,350})",
        r"(before.{0,350})",
        r"(on or before.{0,350})",
        r"(cut-off date.{0,350})",
        r"(cut off date.{0,350})",
        r"(अन्तिम तिथि.{0,350})",
        r"(अंतिम तिथि.{0,350})",
        r"(आवेदन की अंतिम तिथि.{0,350})",
        r"(ऑनलाईन आवेदन.{0,350})",
        r"(ऑनलाइन आवेदन.{0,350})",
        r"(अंतिम दिनांक.{0,350})",
        r"(दिनांक.{0,350})",
    ]

    nearby_dates = []
    for pattern in deadline_patterns:
        for match in re.finditer(pattern, lower, flags=re.IGNORECASE):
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


def active_pinned_items() -> list[dict]:
    results = []

    for item in PINNED_ACTIVE_VACANCIES:
        if item["deadline"] >= TODAY:
            results.append({
                "title": item["title"],
                "source": item["source"],
                "type": item["type"],
                "deadline": item["deadline"],
                "last_time": item.get("last_time", ""),
                "location": item.get("location", "Check official notice"),
                "eligibility": item.get("eligibility", "Check official notice"),
                "url": item["url"],
                "mode": "Verified pinned official link",
            })

    return results


def source_link_should_be_checked(source_name: str, title: str, url: str) -> bool:
    combined = clean_text(f"{source_name} {title} {url}")
    source_lower = source_name.lower()
    url_lower = url.lower()

    if is_private_or_job_portal(combined):
        return False

    if is_ignored(combined):
        return False

    broad_sources = [
        "becil", "ncl", "coal", "ssc", "dsssb", "esic", "nhm", "aiims",
        "pgimer", "jipmer", "sail", "bhel", "ntpc", "ongc", "iocl",
        "gail", "hpcl", "bpcl", "railway", "rrb", "rrc", "cantonment",
        "ukmssb", "hprca", "rajasthan", "delhi health", "vmmc", "rml", "lhmc",
    ]

    if any(src in source_lower for src in broad_sources):
        if ".pdf" in url_lower:
            return True
        if has_vacancy_keyword(combined):
            return True
        if has_nursing_keyword(combined):
            return True
        if any(x in url_lower for x in ["recruit", "career", "vacancy", "job", "advt", "advertisement", "notice"]):
            return True

    return has_nursing_keyword(combined) and has_vacancy_keyword(combined)


def collect_candidates_from_source(source: tuple[str, str]) -> list[tuple[str, str, str]]:
    source_name, source_url = source
    candidates = []

    try:
        content = fetch_url(source_url)
        soup = BeautifulSoup(content, "lxml")

        for link in soup.find_all("a", href=True):
            title = clean_text(link.get_text(" ", strip=True))
            href = link["href"]
            full_url = urljoin(source_url, href)

            if source_link_should_be_checked(source_name, title, full_url):
                candidates.append((source_name, title or "Vacancy link found", full_url))

        page_text = html_text(content)
        if (
            not is_private_or_job_portal(page_text)
            and not is_ignored(page_text)
            and has_nursing_keyword(page_text)
            and has_vacancy_keyword(page_text)
        ):
            candidates.append((source_name, f"{source_name} page contains nursing vacancy text", source_url))

        log(f"SOURCE OK: {source_name} | candidates={len(candidates)}")
        return candidates

    except Exception as error:
        source_errors.append(f"{source_name}: {type(error).__name__}")
        log(f"SOURCE ERROR: {source_name} | {type(error).__name__}: {str(error)[:120]}")
        return []


def candidate_is_active(candidate: tuple[str, str, str]) -> dict | None:
    source_name, title, url = candidate
    base_text = clean_text(f"{source_name} {title} {url}")

    if is_private_or_job_portal(base_text):
        return None

    if is_ignored(base_text):
        return None

    try:
        detail_text = get_detail_text(url)
    except Exception as error:
        log(f"CANDIDATE FETCH ERROR: {source_name} | {title[:80]} | {type(error).__name__}")
        return None

    combined = clean_text(f"{base_text} {detail_text[:30000]}")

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

    log(f"ACTIVE FOUND: {source_name} | {title[:100]} | deadline={deadline}")

    return {
        "source": source_name,
        "title": title[:260],
        "url": url,
        "deadline": deadline,
        "last_time": "",
        "location": "Check official notice",
        "eligibility": "Check official notice",
        "type": "Government / Government Contract / PSU",
        "mode": "Discovered from official source",
    }


def format_deadline(deadline: date | None, last_time: str = "") -> str:
    if not deadline:
        return "Check official page"

    value = deadline.strftime("%d-%m-%Y")
    if last_time:
        value += f", {last_time}"
    return value


def format_message(results: list[dict]) -> str:
    today = datetime.now().strftime("%d-%m-%Y")
    runtime = round(time.time() - START_TIME, 1)

    if not results:
        return (
            f"Daily Govt Nursing Vacancy Alert - {today}\n\n"
            "No confirmed ACTIVE government/government-contract nursing vacancy found today.\n\n"
            "Private jobs are excluded.\n"
            "Rejected: private hospitals, private clinics, job portals, admissions, results, interview lists, circulars, seniority lists, and notices without a valid future last date.\n\n"
            f"Runtime: {runtime}s\n"
            f"Sources with fetch errors: {len(source_errors)}"
        )

    lines = [
        f"Daily Govt Nursing Vacancy Alert - {today}",
        "",
        "Confirmed ACTIVE government/government-contract/PSU nursing openings:",
        "",
    ]

    for index, item in enumerate(results, start=1):
        lines.append(f"{index}. {item['title']}")
        lines.append(f"Type: {item['type']}")
        lines.append(f"Source: {item['source']}")
        lines.append(f"Location: {item.get('location', 'Check official notice')}")
        lines.append(f"Eligibility: {item.get('eligibility', 'Check official notice')}")
        lines.append(f"Last date: {format_deadline(item['deadline'], item.get('last_time', ''))}")
        lines.append(f"Link: {item['url']}")
        lines.append(f"Check mode: {item.get('mode', 'Official source')}")
        lines.append("")

    lines.append("Note: Open official notification and verify eligibility, category, fee, experience and joining location before applying.")
    lines.append(f"Runtime: {runtime}s")
    lines.append(f"Sources with fetch errors: {len(source_errors)}")
    return "\n".join(lines)


def main() -> None:
    log("SCRIPT START")

    all_results = active_pinned_items()
    log(f"PINNED ACTIVE COUNT: {len(all_results)}")

    all_candidates = []

    # Step 1: Fetch all source pages concurrently.
    with ThreadPoolExecutor(max_workers=SOURCE_WORKERS) as executor:
        future_to_source = {
            executor.submit(collect_candidates_from_source, source): source
            for source in SOURCE_PAGES
        }

        for future in as_completed(future_to_source):
            candidates = future.result()
            all_candidates.extend(candidates)

    # Deduplicate candidates by URL.
    unique_candidates = []
    seen_candidate_urls = set()

    for source_name, title, url in all_candidates:
        normalized_url = url.split("#")[0].strip()
        if normalized_url not in seen_candidate_urls:
            unique_candidates.append((source_name, title, normalized_url))
            seen_candidate_urls.add(normalized_url)

    log(f"TOTAL UNIQUE CANDIDATES: {len(unique_candidates)}")

    # Step 2: Fetch and validate candidate PDFs/pages concurrently.
    with ThreadPoolExecutor(max_workers=CANDIDATE_WORKERS) as executor:
        future_to_candidate = {
            executor.submit(candidate_is_active, candidate): candidate
            for candidate in unique_candidates
        }

        for future in as_completed(future_to_candidate):
            item = future.result()
            if item:
                all_results.append(item)

    # Deduplicate final results by URL.
    unique_results = []
    seen_urls = set()

    for item in all_results:
        normalized_url = item["url"].split("#")[0].strip()
        if normalized_url not in seen_urls:
            unique_results.append(item)
            seen_urls.add(normalized_url)

    unique_results.sort(key=lambda item: item["deadline"] or date(2099, 12, 31))

    message = format_message(unique_results[:50])

    # Telegram safe split.
    for start in range(0, len(message), 3500):
        send_telegram(message[start:start + 3500])

    log(f"SCRIPT END | results={len(unique_results)} | runtime={round(time.time() - START_TIME, 1)}s")


if __name__ == "__main__":
    main()
