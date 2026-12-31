# NeatSheet

**NeatSheet** is a Flask-based web application that automatically cleans messy college event registration spreadsheets (CSV/Excel). It combines fast, deterministic **Pandas** rules with a **Gemini API** fallback to standardize unstructured fields—saving event organizers hours of manual cleanup.

**Live Demo:** [https://neatsheet-pf1z.onrender.com/](https://neatsheet-pf1z.onrender.com/)  
**Repository:** [https://github.com/iprekshashetty/NeatSheet](https://github.com/iprekshashetty/NeatSheet)

---

## Problem Statement

College club, hackathon, and event registration sheets exported from Google Forms are almost always messy—filled with duplicate entries, inconsistent capitalization, extra whitespace, varied phone number formats, messy branch names (`aiml`, `AI & ML`, `ai-ml`), and abbreviated college names. **NeatSheet** cleans and standardizes these files in seconds with a single upload.

## Features

- **Name Cleaning:** Trims extra whitespace, collapses repeated spaces, and applies consistent title casing.
- **USN Validation:** Strips whitespace, uppercases entries, validates against the standard VTU format (`^[1-4][A-Z]{2}\d{2}[A-Z]{2}\d{3}$`), and flags invalid USNs.
- **College Standardization:** Resolves messy college names using a three-tier pipeline:
  1. Local alias lookup (`aliases.json`)
  2. Acronym matching (e.g., `SCEM` → full official name)
  3. Optional Gemini REST API fallback (`gemini-3.5-flash-lite`) with in-memory caching to avoid duplicate API calls
- **Branch & Year Normalization:**
  - Maps engineering branch abbreviations and variations using `branch_aliases.json` (e.g., `aiml`, `ai-ml` → `AI & ML`; `computer science` → `CSE`).
  - Standardizes academic years (e.g., `2`, `2nd`, `2nd year`, `II` → `2nd Year`).
- **Phone & Email Cleanup:**
  - Reads files as strings (`dtype=str`) and safely handles float or scientific-notation values.
  - Normalizes Indian phone numbers by stripping spaces, dashes, and `+91`/`0` prefixes into 10-digit strings.
  - Lowercases and trims emails while flagging malformed addresses.
- **Deduplication:**
  - Drops exact duplicate participant rows by `USN` (falling back to `Email` when `USN` is absent).
  - Detects near-duplicate team names using fuzzy string matching (`difflib.SequenceMatcher`).
- **Flexible Column Header Mapping:** Automatically recognizes common form header variations (e.g., `Full Name`, `Student College`, `Mobile`, `Ph No`, `WhatsApp`, `Cell`, `Mail`, `Dept`, `Academic Year`).

## Approach

I built NeatSheet to fix messy participant data using simple rules first, and AI only when really needed. That keeps it fast, accurate, and avoids extra API calls.

1. **Read files safely:** Every CSV or Excel file is read as text (`dtype=str`) so Pandas doesn't mess up phone numbers or USNs by turning them into decimals.
2. **Match different column names:** It handles common header variations like `Mobile`, `Ph No`, `WhatsApp`, `Mail`, or `Dept`, so it works even if the form columns are named differently.
3. **Clean the basic fields with rules:**
   - **Names:** Removes extra spaces and fixes capitalization.
   - **USNs & Emails:** Checks if they follow the right format and flags invalid ones without deleting the row.
   - **Phone Numbers:** Removes symbols, fixes accidental float/scientific-notation values, and strips `+91` or leading `0` to give clean 10-digit numbers.
   - **Branches & Years:** Standardizes them using my local alias list (`branch_aliases.json`).
4. **Fix college names in steps:**
   - First checks my local alias file (`aliases.json`) and acronyms (like `SCEM`).
   - Only if it still doesn't recognize a college, it asks **Gemini** and saves the result in memory so it doesn't ask twice.
5. **Find duplicates:** Removes exact duplicate rows (by USN or Email) and warns about similar team names that might be the same team spelled differently.
6. **Test everything:** A 14-test `pytest` suite runs automatically on GitHub Actions every time I push, making sure the cleaning logic stays solid.

## Tech Stack

- **Backend:** Python, Flask, Gunicorn
- **Data Processing:** Pandas
- **AI Fallback:** Google Gemini API (`GEMINI_API_KEY`)
- **Testing & CI:** `pytest`, GitHub Actions
- **Deployment:** Render

## How It Works

1. Open [NeatSheet](https://neatsheet-pf1z.onrender.com/) in your browser.
2. Upload a messy CSV or Excel registration sheet.
3. Click clean to run the Pandas cleaning pipeline and Gemini API fallback.
4. Review the output summary and download the cleaned CSV file.

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/iprekshashetty/NeatSheet.git
cd NeatSheet
```

### 2.Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a .env file in the project root and add your Gemini API key:

```bash

GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Run the application

Then open http://127.0.0.1:5000 in your browser.

```bash
python app.py
```

### Running Tests & CI

NeatSheet includes automated unit tests built with pytest to ensure the cleaning logic behaves reliably.
To run the test suite locally:

```bash

pytest

```

For a more detailed output showing each test case:

```bash
pytest -v
```

## Screenshots

### Home / Upload Screen

![NeatSheet Upload Screen](assets/demo1.png)

### Cleaned Output Screen

![NeatSheet Cleaned Output](assets/demo2.png)
