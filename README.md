# Government Nursing Vacancy Alert Bot

An automated Python scraper that monitors official Indian government, PSU, AIIMS, NHM, DSSSB, railway, and cantonment recruitment portals for active nursing and paramedical job vacancies—and sends daily alerts directly to Telegram.

## Features

- **Official Sources Only:** Tracks 50+ verified government and PSU portals (SSC, AIIMS, DSSSB, ESIC, State NHMs, Coal India/NCL, Railways, Cantonment Boards) while strictly filtering out private job portals, clinics, and hospitals.
- **Bilingual Keyword Detection:** Matches nursing, ANM, GNM, B.Sc Nursing, CHO, and paramedical notifications in both **English and Hindi**.
- **PDF & Web Parsing:** Automatically downloads and extracts text from linked official PDF notifications (up to 12 pages) as well as HTML pages to verify eligibility and application deadlines.
- **Smart Noise Filtering:** Excludes non-vacancy notices such as admit cards, answer keys, interview schedules, seniority lists, admissions, and tenders.
- **Deadline Validation:** Parses English and Hindi deadline phrases (`last date`, `closing date`, `अंतिम तिथि`, etc.) and filters out expired openings.
- **Pinned Vacancies Support:** Includes a `PINNED_ACTIVE_VACANCIES` list for manually verified openings where official PDFs are scanned/image-based.
- **Concurrent Execution:** Uses `ThreadPoolExecutor` (`SOURCE_WORKERS = 10`, `CANDIDATE_WORKERS = 16`) with connection pooling and in-memory URL caching for fast daily runs.

## Prerequisites

- Python 3.10+
- A Telegram Bot Token (from [@BotFather](https://t.me/BotFather)) and target Chat ID

## Installation

1. Clone the repository:
   ```bash
   git clone [https://github.com/tdtanwar/nursing-vacancy-alert.git](https://github.com/tdtanwar/nursing-vacancy-alert.git)
   cd nursing-vacancy-alert
