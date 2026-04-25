import os
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from urllib.parse import urljoin

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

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
    "bsc nursing",
    "anm",
    "nursing",
]

IGNORE_KEYWORDS = [
    "result",
    "answer key",
    "admit card",
    "selected candidates",
    "shortlisted",
    "final result",
    "rejected",
    "interview result",
]

def fetch_page(url):
    try:
        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 NursingVacancyAlert/1.0"},
            timeout=25,
        )
        response.raise_for_status()
        return response.text
    except Exception as e:
        return f"ERROR: {e}"

def is_relevant(text):
    text = text.lower()
    has_nursing = any(k in text for k in NURSING_KEYWORDS)
    ignored = any(k in text for k in IGNORE_KEYWORDS)
    return has_nursing and not ignored

def extract_matches(source_name, source_url, html):
    matches = []

    if html.startswith("ERROR:"):
        return matches

    soup = BeautifulSoup(html, "html.parser")

    for a in soup.find_all("a", href=True):
        title = a.get_text(" ", strip=True)
        href = a["href"]
        combined = f"{title} {href}"

        if is_relevant(combined):
            matches.append({
                "source": source_name,
                "title": title or "Nursing vacancy link found",
                "url": urljoin(source_url, href)
            })

    page_text = soup.get_text(" ", strip=True)
    if not matches and is_relevant(page_text):
        matches.append({
            "source": source_name,
            "title": "Nursing keyword found on page. Check manually.",
            "url": source_url
        })

    return matches[:5]

def send_telegram(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "disable_web_page_preview": True
    }
    response = requests.post(url, json=payload, timeout=25)
    response.raise_for_status()

def main():
    today = datetime.now().strftime("%d-%m-%Y")
    results = []

    for source_name, source_url in SOURCES:
        html = fetch_page(source_url)
        results.extend(extract_matches(source_name, source_url, html))

    unique = []
    seen = set()

    for item in results:
        if item["url"] not in seen:
            unique.append(item)
            seen.add(item["url"])

    if unique:
        lines = [
            f"Daily Nursing Vacancy Alert - {today}",
            "",
            "Possible active nursing openings found:",
            ""
        ]

        for i, item in enumerate(unique[:20], start=1):
            lines.append(f"{i}. {item['source']}")
            lines.append(f"Post/Notice: {item['title'][:180]}")
            lines.append(f"Link: {item['url']}")
            lines.append("")

        lines.append("Important: Open official link and confirm last date before applying.")
    else:
        lines = [
            f"Daily Nursing Vacancy Alert - {today}",
            "",
            "No nursing vacancy link found today from configured sources.",
            "",
            "Checked AIIMS, DSSSB, Delhi Health, VMMC/Safdarjung, RML, LHMC, ESIC, NHM Haryana, UKMSSB, Fortis, Apna, Indeed."
        ]

    message = "\n".join(lines)

    for start in range(0, len(message), 3500):
        send_telegram(message[start:start + 3500])

if __name__ == "__main__":
    main()
