import os
import re
import io
import requests
from bs4 import BeautifulSoup
from datetime import datetime, date
from urllib.parse import urljoin
from pypdf import PdfReader

try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

TODAY = date.today()

HEADERS = {
    "User-Agent": "Mozilla/5.0 GovernmentNursingVacancyAlert/7.0"
}

# -------------------------------------------------------------------
# Manually verified active official vacancies.
# Keep only currently open items here.
# Remove/update these after deadline passes.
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
# Add more official sites here whenever you discover them.
# -------------------------------------------------------------------
SOURCE_PAGES = [
    # SSC / central recruitment
    ("SSC Main", "https://ssc.gov.in"),
    ("SSC Apply", "https://ssc.gov.in/login"),
    ("SSC Selection Post Details", "https://ssc.gov.in/rhq-selection-post/rhq-post-details"),

    # BECIL government contract manpower
    ("BECIL Vacancies", "https://www.becil.com/Vacancies"),
    ("BECIL Careers", "https://www.becil.com/careers"),

    # AIIMS / NORCET / central medical institutes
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

    # Delhi central government hospitals
    ("VMMC Safdarjung Recruitment", "https://vmmc-sjh.mohfw.gov.in/recruitment"),
    ("RML Hospital", "https://rmlh.nic.in"),
    ("LHMC", "https://lhmc-hosp.gov.in"),
    ("Kalawati Saran Hospital", "https://lhmc-hosp.gov.in"),

    # ESIC
    ("ESIC Recruitment", "https://www.esic.gov.in/recruitments"),
    ("ESIC Delhi NCR", "https://www.esic.gov.in/recruitments"),

    # NHM / state recruitment boards in Northern India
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
    ("MCL Careers", "https://www.mahanadicoal.in/Welcome.php"),
    ("CCL Careers", "https://www.centralcoalfields.in/career"),
    ("SECL Careers", "https://www.secl-cil.in/career.php"),
    ("ECL Careers", "https://www.easterncoal.nic.in"),
    ("WCL Careers", "https://westerncoal.in"),
    ("SAIL Careers", "https://sailcareers.com"),
    ("BHEL Careers", "https://careers.bhel.in"),
    ("NTPC Careers", "https://careers.ntpc.co.in"),
    ("ONGC Careers", "https://ongcindia.com/web/eng/career/recruitment-notice"),
    ("IOCL Recruitment", "https://iocl.com/latest-job-opening"),
    ("GAIL Careers", "https://gailonline.com/CRApplyingGail.html"),
    ("HPCL Careers", "https://www.hindustanpetroleum.com/careers"),
    ("BPCL Careers", "https://www.bharatpetroleum.in/careers/current-openings.aspx"),
    ("DMRC Careers", "https://www.delhimetrorail.com/pages/en/career"),

    # Defence / cantonment / ordnance / railways can publish nursing/paramedical
    ("Indian Railways RRB", "https://www.rrbcdg.gov.in"),
    ("RRC Northern Railway", "https://www.rrcnr.org"),
    ("Northern Railway Recruitment", "https://nr.indianrailways.gov.in"),
    ("Indian Army Join", "https://joinindianarmy.nic.in"),
    ("DGAFMS", "https://dgafms24.onlineapplicationform.org/DGAFMS/"),
    ("Cantonment Board Delhi", "https://delhi.cantt.gov.in/recruitment/"),
    ("Cantonment Board Meerut", "https://meerut.cantt.gov.in/recruitment/"),
    ("Cantonment Board Ambala", "https://ambala.cantt.gov.in/recruitment/"),
]

# -------------------------------------------------------------------
# Broad nursing/paramedical keywords.
# Includes English + Hindi + common post titles.
# -------------------------------------------------------------------
NURSING_KEYWORDS = [
    # Direct nursing titles
    "nursing officer",
    "staff nurse",
    "project nurse",
    "nurse",
    "nursing",
    "nursing sister",
    "sister grade",
    "sister grade-i",
    "sister grade-ii",
    "ward sister",
    "matron",
    "assistant matron",
    "public health nurse",
    "occupational health nurse",
    "infection control nurse",
    "clinical nurse",
    "clinical nurse specialist",
    "midwife",
    "midwifery",

    # Qualifications / abbreviations
    "gnm",
    "g.n.m",
    "general nursing",
    "b.sc nursing",
    "b.sc. nursing",
    "bsc nursing",
    "b.sc. (nursing)",
    "b.sc (nursing)",
    "m.sc nursing",
    "msc nursing",
    "anm",
    "a.n.m",
    "auxiliary nurse midwife",
    "auxiliary nursing midwifery",

    # Health worker / community titles
    "health worker female",
    "health worker (female)",
    "female health worker",
    "female multipurpose health worker",
    "multi purpose health worker female",
    "multipurpose health worker female",
    "mpw female",
    "health assistant female",
    "community health officer",
    "cho",

    # Paramedical broad terms
    "paramedical staff",
    "paramedical",
    "medical attendant",
    "health attendant",
    "hospital attendant",
    "patient care",
    "patient care coordinator",

    # Related paramedical categories that may include nurse notices
    "pharmacist",
    "physiotherapist",
    "radiographer",
    "lab technician",
    "laboratory technician",
    "medical lab technician",
    "technician pathological",
    "technician radiographer",
    "technician dental",
    "optometry",
    "refraction",

    # Hindi terms
    "नर्स",
    "नर्सिंग",
    "स्टाफ नर्स",
    "नर्सिंग अधिकारी",
    "महिला स्वास्थ्य कार्यकर्ता",
    "स्वास्थ्य कार्यकर्ता महिला",
    "स्वास्थ्य कार्यकर्ता",
    "एएनएम",
    "ए.एन.एम",
    "सहायक नर्स",
    "मिडवाइफ",
    "परिचारिका",
]

VACANCY_KEYWORDS = [
    "advertisement",
    "advt",
    "employment notice",
    "notice",
    "notification",
    "recruitment",
    "vacancy",
    "vacancies",
    "apply",
    "apply online",
    "online application",
    "application form",
    "applications are invited",
    "online registration",
    "registration",
    "walk-in",
    "walk in",
    "walkin",
    "contractual",
    "contract basis",
    "purely contractual",
    "temporary",
    "regular",
    "trainee",
    "apprentice",
    "engagement",
    "deployment",
    "manpower",
    "direct recruitment",
    "post code",
    "combined examination",
    "common eligibility test",
    "nor cet",
    "norcet",
    "cbt",
    "computer based test",

    # Hindi
    "विज्ञप्ति",
    "विज्ञापन",
    "भर्ती",
    "रिक्त",
    "रिक्ति",
    "रिक्तियां",
    "ऑनलाइन आवेदन",
    "ऑनलाईन आवेदन",
    "आवेदन",
    "सीधी भर्ती",
    "संविदा",
    "अनुबंध",
]

IGNORE_KEYWORDS = [
    # Result / exam stage
    "answer key",
    "admit card",
    "hall ticket",
    "shortlisted",
    "selected candidates",
    "final result",
    "provisional result",
    "interview result",
    "interview notification",
    "interview schedule",
    "schedule for interview",
    "list of applicants",
    "list of eligible candidates",
    "eligible candidates list",
    "ineligible candidates",
    "document verification schedule",
    "dv schedule",
    "marks",
    "score card",
    "rejected",

    # Non-recruitment notices
    "seniority list",
    "office order",
    "circular for higher studies",
    "allotment",
    "residential complex",
    "higher studies",
    "induction training",
    "college of nursing",
    "b.sc. nursing admissions",
    "b.sc nursing admissions",
    "admission notice",
    "admissions",
    "cne department",
    "training programme",
    "workshop",
    "notice for gem bid",
    "procurement",
    "minutes of meeting",
    "roster",
    "charge of nursing superintendent",
    "tender",
    "auction",
    "quotation",
    "corrigendum only",
    "addendum only",

    # Hindi non-recruitment
    "परिणाम",
    "प्रवेश पत्र",
    "साक्षात्कार कार्यक्रम",
    "वरिष्ठता सूची",
    "कार्यालय आदेश",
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
    "max healthcare",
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
    try:
        content = fetch_url(url)
        if is_pdf_url(url):
            return extract_pdf_text(content, max_pages=12)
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

    deadline_patterns = [
        r"(last date.{0,300})",
        r"(closing date.{0,300})",
        r"(last date of application.{0,300})",
        r"(last date for submission.{0,300})",
        r"(last date for receipt.{0,300})",
        r"(last date of online submission.{0,300})",
        r"(last date of online registration.{0,300})",
        r"(online submission.{0,300})",
        r"(online registration.{0,300})",
        r"(receiving applications.{0,300})",
        r"(apply online.{0,300})",
        r"(application should reach.{0,300})",
        r"(application must reach.{0,300})",
        r"(upto.{0,300})",
        r"(up to.{0,300})",
        r"(till.{0,300})",
        r"(before.{0,300})",
        r"(on or before.{0,300})",
        r"(cut-off date.{0,300})",
        r"(cut off date.{0,300})",

        # Hindi deadline phrases
        r"(अन्तिम तिथि.{0,300})",
        r"(अंतिम तिथि.{0,300})",
        r"(आवेदन की अंतिम तिथि.{0,300})",
        r"(ऑनलाईन आवेदन.{0,300})",
        r"(ऑनलाइन आवेदन.{0,300})",
        r"(अंतिम दिनांक.{0,300})",
        r"(दिनांक.{0,300})",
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


def candidate_is_active(title: str, url: str, source_name: str) -> dict | None:
    base_text = clean_text(f"{source_name} {title} {url}")

    if is_private_or_job_portal(base_text):
        return None

    if is_ignored(base_text):
        return None

    detail_text = get_detail_text(url)
    combined = clean_text(f"{base_text} {detail_text[:25000]}")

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
        "title": title[:240],
        "url": url,
        "deadline": deadline,
        "last_time": "",
        "location": "Check official notice",
        "eligibility": "Check official notice",
        "type": "Government / Government Contract / PSU",
        "mode": "Discovered from official source",
    }


def source_link_should_be_checked(source_name: str, title: str, url: str) -> bool:
    combined = clean_text(f"{source_name} {title} {url}")
    source_lower = source_name.lower()

    if is_private_or_job_portal(combined):
        return False

    if is_ignored(combined):
        return False

    # For these sources, the link title may be generic, so inspect PDFs and recruitment links.
    broad_sources = [
        "becil", "ncl", "coal", "ssc", "dsssb", "esic", "nhm", "aiims",
        "pgimer", "jipmer", "sail", "bhel", "ntpc", "ongc", "iocl",
        "gail", "hpcl", "bpcl", "railway", "rrb", "rrc", "cantonment",
        "ukmssb", "hprca", "rajasthan", "delhi health", "vmmc", "rml", "lhmc",
    ]

    if any(src in source_lower for src in broad_sources):
        if ".pdf" in url.lower():
            return True
        if has_vacancy_keyword(combined):
            return True
        if has_nursing_keyword(combined):
            return True

    if has_nursing_keyword(combined) and has_vacancy_keyword(combined):
        return True

    return False


def extract_links_from_source(source_name: str, source_url: str) -> list[dict]:
    try:
        content = fetch_url(source_url)
    except Exception:
        return []

    soup = BeautifulSoup(content, "html.parser")
    candidates = []

    for a in soup.find_all("a", href=True):
        title = clean_text(a.get_text(" ", strip=True))
        href = a["href"]
        full_url = urljoin(source_url, href)

        if source_link_should_be_checked(source_name, title, full_url):
            candidates.append((title or "Vacancy link found", full_url))

    # Also inspect the source page itself if it appears to contain a vacancy.
    page_text = html_text(content)
    if (
        not is_private_or_job_portal(page_text)
        and not is_ignored(page_text)
        and has_nursing_keyword(page_text)
        and has_vacancy_keyword(page_text)
    ):
        candidates.append((f"{source_name} page contains nursing vacancy text", source_url))

    results = []
    seen_urls = set()

    for title, url in candidates[:120]:
        if url in seen_urls:
            continue
        seen_urls.add(url)

        active_item = candidate_is_active(title, url, source_name)
        if active_item:
            results.append(active_item)

    return results[:20]


def format_deadline(deadline: date | None, last_time: str = "") -> str:
    if not deadline:
        return "Check official page"

    value = deadline.strftime("%d-%m-%Y")
    if last_time:
        value += f", {last_time}"
    return value


def format_message(results: list[dict]) -> str:
    today = datetime.now().strftime("%d-%m-%Y")

    if not results:
        return (
            f"Daily Govt Nursing Vacancy Alert - {today}\n\n"
            "No confirmed ACTIVE government/government-contract nursing vacancy found today.\n\n"
            "Private jobs are excluded.\n"
            "Rejected: private hospitals, private clinics, job portals, admissions, results, interview lists, circulars, seniority lists, and notices without a valid future last date.\n\n"
            "Checked official sources: SSC, BECIL, AIIMS, PGIMER, JIPMER, DSSSB, Delhi Health, DSHM/NHM Delhi, VMMC/Safdarjung, RML, LHMC, ESIC, NHM Haryana, NHM UP, UKMSSB, HPRCA, NCL/Coal India, SAIL, BHEL, NTPC, ONGC, IOCL, GAIL, HPCL, BPCL, Railways, Cantonment Boards."
        )

    lines = [
        f"Daily Govt Nursing Vacancy Alert - {today}",
        "",
        "Confirmed ACTIVE government/government-contract/PSU nursing openings:",
        "",
    ]

    for i, item in enumerate(results, start=1):
        lines.append(f"{i}. {item['title']}")
        lines.append(f"Type: {item['type']}")
        lines.append(f"Source: {item['source']}")
        lines.append(f"Location: {item.get('location', 'Check official notice')}")
        lines.append(f"Eligibility: {item.get('eligibility', 'Check official notice')}")
        lines.append(f"Last date: {format_deadline(item['deadline'], item.get('last_time', ''))}")
        lines.append(f"Link: {item['url']}")
        lines.append(f"Check mode: {item.get('mode', 'Official source')}")
        lines.append("")

    lines.append("Note: Open official notification and verify eligibility, category, fee, experience and joining location before applying.")
    return "\n".join(lines)


def main():
    all_results = []

    # 1. Known verified active items.
    all_results.extend(active_pinned_items())

    # 2. Discover from official source pages.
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

    message = format_message(unique[:35])

    # Telegram safe split
    for start in range(0, len(message), 3500):
        send_telegram(message[start:start + 3500])


if __name__ == "__main__":
    main()
