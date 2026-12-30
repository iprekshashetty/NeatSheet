import json
import os
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

import requests

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except Exception:
    pass

# Typical VTU USN pattern: e.g. 4SF23AI001
USN_PATTERN = re.compile(r"^[1-4][A-Z]{2}\d{2}[A-Z]{2}\d{3}$")

CITY_NOISE = {
    "mangalore", "mangaluru", "manglore", "udupi", "mysore", "mysuru",
    "bangalore", "bengaluru", "surathkal", "adyar", "karnataka", "india",
    "nitte", "manipal", "kundapura"
}

ALIASES_PATH = Path(__file__).resolve().parent / "aliases.json"
BRANCH_ALIASES_PATH = Path(__file__).resolve().parent / "branch_aliases.json"


def load_aliases() -> Dict[str, str]:
    if ALIASES_PATH.exists():
        with open(ALIASES_PATH, "r", encoding="utf-8") as f:
            return {k.strip().lower(): v.strip() for k, v in json.load(f).items()}
    return {}


def load_branch_aliases() -> Dict[str, str]:
    if BRANCH_ALIASES_PATH.exists():
        with open(BRANCH_ALIASES_PATH, "r", encoding="utf-8") as f:
            return {k.strip().lower(): v.strip() for k, v in json.load(f).items()}
    return {}


def clean_whitespace_and_case(value: str) -> str:
    """Trim leading/trailing spaces, collapse multiple spaces, and title-case."""
    if not isinstance(value, str):
        return "" if pd.isna(value) else str(value).strip()
    cleaned = re.sub(r"\s+", " ", value.strip())
    return cleaned.title() if cleaned else ""


def simplify_college(value: str) -> str:
    """Lowercase, strip punctuation and common city/noise words for matching."""
    if not isinstance(value, str):
        return ""
    text = re.sub(r"[^a-z0-9\s]", " ", value.lower())
    tokens = [t for t in text.split() if t not in CITY_NOISE]
    return " ".join(tokens).strip()


def is_valid_usn(usn: str) -> bool:
    """Check if a string matches the standard VTU USN format."""
    if not isinstance(usn, str):
        return False
    normalized = re.sub(r"\s+", "", usn).upper()
    return bool(USN_PATTERN.match(normalized))


def match_acronym(short: str, full_name: str) -> bool:
    """Check if 'short' (e.g. 'SCEM') matches the initials of 'full_name'."""
    if not short or not full_name:
        return False
    ignore = {"of", "and", "&", "for", "the", "in"}
    initials = "".join(
        w[0].lower() for w in re.sub(r"[^a-zA-Z\s]", " ", full_name).split()
        if w.lower() not in ignore
    )
    return short.lower().strip() == initials


def find_duplicate_teams(teams: List[str], threshold: float = 0.85) -> List[Tuple[str, str]]:
    """Return pairs of distinct team names that look like near-duplicates."""
    unique = sorted({t.strip() for t in teams if isinstance(t, str) and t.strip()})
    duplicates: List[Tuple[str, str]] = []
    for i in range(len(unique)):
        for j in range(i + 1, len(unique)):
            a = re.sub(r"\s+", "", unique[i].lower())
            b = re.sub(r"\s+", "", unique[j].lower())
            ratio = SequenceMatcher(None, a, b).ratio()
            if ratio >= threshold:
                duplicates.append((unique[i], unique[j]))
    return duplicates


def normalize_branch(value: str, branch_aliases: Dict[str, str] = None) -> str:
    """Standardize common engineering branch names and abbreviations."""
    if not isinstance(value, str) or not value.strip():
        return ""
    if branch_aliases is None:
        branch_aliases = load_branch_aliases()
    key = re.sub(r"[^a-z0-9&\- ]", " ", value.lower())
    key = re.sub(r"\s+", " ", key).strip()
    if key in branch_aliases:
        return branch_aliases[key]
    return clean_whitespace_and_case(value)


def normalize_year(value: str) -> str:
    """Standardize year values like '2', '2nd', '2nd Year', 'II' -> '2nd Year'."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip().lower()
    if not text:
        return ""

    year_map = {
        "1": "1st Year", "1st": "1st Year", "first": "1st Year", "i": "1st Year",
        "2": "2nd Year", "2nd": "2nd Year", "second": "2nd Year", "ii": "2nd Year",
        "3": "3rd Year", "3rd": "3rd Year", "third": "3rd Year", "iii": "3rd Year",
        "4": "4th Year", "4th": "4th Year", "fourth": "4th Year", "iv": "4th Year",
    }

    if text in year_map:
        return year_map[text]
    m = re.match(r"^([1-4])\s*(st|nd|rd|th)?\s*(yr|year)?$", text)
    if m:
        return year_map[m.group(1)]

    return clean_whitespace_and_case(text)


def ai_resolve_college(raw_name: str) -> str:
    """Resolve an unknown college name via Gemini REST API (no pydantic/SDK dependency)."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return clean_whitespace_and_case(raw_name)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Return ONLY the official full name (and city, if commonly included) "
                            f"of this college/university, with no explanation or extra text: {raw_name}"
                        )
                    }
                ]
            }
        ]
    }

    try:
        resp = requests.post(url, json=payload, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        return text if text else clean_whitespace_and_case(raw_name)
    except Exception as e:
        print(f"Gemini API error for '{raw_name}': {e}")
        return clean_whitespace_and_case(raw_name)


def process_dataframe(df: pd.DataFrame, use_ai: bool = True) -> Tuple[pd.DataFrame, Dict]:
    """Clean a registration DataFrame and return (cleaned_df, report)."""
    cleaned = df.copy()
    aliases = load_aliases()
    branch_aliases = load_branch_aliases()

    report = {
        "rows": len(cleaned),
        "invalid_usns": [],
        "duplicate_teams": [],
        "colleges_standardized": 0,
    }

    # Normalize column headers for flexible matching
    col_map = {c.lower().strip(): c for c in cleaned.columns}

    # 1. Clean Name column
    if "name" in col_map:
        col = col_map["name"]
        cleaned[col] = cleaned[col].apply(clean_whitespace_and_case)

    # 2. Clean & validate USN column
    if "usn" in col_map:
        col = col_map["usn"]
        cleaned[col] = cleaned[col].apply(
            lambda x: re.sub(r"\s+", "", str(x)).upper() if pd.notna(x) else ""
        )
        invalid_mask = ~cleaned[col].apply(is_valid_usn)
        report["invalid_usns"] = cleaned.loc[invalid_mask, col].tolist()

    # 3. Standardize College column (aliases -> acronym -> optional AI)
    if "college" in col_map:
        col = col_map["college"]
        cache: Dict[str, str] = {}
        new_colleges = []

        for val in cleaned[col]:
            raw = "" if pd.isna(val) else str(val).strip()
            simple = simplify_college(raw)

            if simple in cache:
                resolved = cache[simple]
            elif simple in aliases:
                resolved = aliases[simple]
                report["colleges_standardized"] += 1
            else:
                matched = None
                for _, full_name in aliases.items():
                    if match_acronym(simple, full_name):
                        matched = full_name
                        break
                if matched:
                    resolved = matched
                    report["colleges_standardized"] += 1
                elif use_ai and raw:
                    resolved = ai_resolve_college(raw)
                    report["colleges_standardized"] += 1
                else:
                    resolved = clean_whitespace_and_case(raw)
            cache[simple] = resolved
            new_colleges.append(resolved)

        cleaned[col] = new_colleges

    # 4. Clean Team column & flag fuzzy duplicates
    for team_key in ("team", "team name", "team_name"):
        if team_key in col_map:
            col = col_map[team_key]
            cleaned[col] = cleaned[col].apply(clean_whitespace_and_case)
            report["duplicate_teams"] = find_duplicate_teams(cleaned[col].tolist())
            break

    # 5. Clean & standardize Branch column
    for branch_key in ("branch", "department", "dept"):
        if branch_key in col_map:
            col = col_map[branch_key]
            cleaned[col] = cleaned[col].apply(
                lambda x: normalize_branch(x, branch_aliases)
            )
            break

    # 6. Clean & standardize Year column
    for year_key in ("year", "academic year", "yr"):
        if year_key in col_map:
            col = col_map[year_key]
            cleaned[col] = cleaned[col].apply(normalize_year)
            break

    return cleaned, report