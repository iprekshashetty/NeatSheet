import pandas as pd
import pytest

import cleaner


def test_clean_whitespace_and_case():
    assert cleaner.clean_whitespace_and_case("  boomika   shetty  ") == "Boomika Shetty"
    assert cleaner.clean_whitespace_and_case("TEAM   ALPHA") == "Team Alpha"
    assert cleaner.clean_whitespace_and_case(None) == ""
    assert cleaner.clean_whitespace_and_case("") == ""


def test_simplify_college():
    assert cleaner.simplify_college("Sahyadri College, Mangaluru!!") == "sahyadri college"
    assert cleaner.simplify_college("NITK Surathkal, Karnataka, India") == "nitk"


def test_is_valid_usn():
    assert cleaner.is_valid_usn("4SF23AI001") is True
    assert cleaner.is_valid_usn(" 4sf23cs045 ") is True
    assert cleaner.is_valid_usn("4SF23AI01") is False   # only 2 trailing digits
    assert cleaner.is_valid_usn("INVALID123") is False
    assert cleaner.is_valid_usn("") is False


def test_match_acronym():
    assert cleaner.match_acronym("SCEM", "Sahyadri College of Engineering and Management") is True
    assert cleaner.match_acronym("scem", "Sahyadri College of Engineering & Management") is True
    assert cleaner.match_acronym("MIT", "Sahyadri College of Engineering and Management") is False


def test_find_duplicate_teams():
    teams = ["Code Wizards", "CodeWizard", "Alpha Devs", "Beta Squad"]
    dupes = cleaner.find_duplicate_teams(teams)
    assert len(dupes) == 1
    assert set(dupes[0]) == {"Code Wizards", "CodeWizard"}


def test_normalize_branch():
    mock_branches = {
        "aiml": "AI & ML",
        "ai-ml": "AI & ML",
        "computer science": "CSE",
    }
    assert cleaner.normalize_branch("aiml", mock_branches) == "AI & ML"
    assert cleaner.normalize_branch("AI-ML", mock_branches) == "AI & ML"
    assert cleaner.normalize_branch("  computer science ", mock_branches) == "CSE"
    assert cleaner.normalize_branch("", mock_branches) == ""


def test_normalize_year():
    assert cleaner.normalize_year("2") == "2nd Year"
    assert cleaner.normalize_year("2nd") == "2nd Year"
    assert cleaner.normalize_year("2nd year") == "2nd Year"
    assert cleaner.normalize_year("II") == "2nd Year"
    assert cleaner.normalize_year("3rd yr") == "3rd Year"
    assert cleaner.normalize_year("") == ""


def test_process_dataframe_without_ai(monkeypatch):
    # Use a controlled alias dict so the test doesn't depend on local aliases.json
    monkeypatch.setattr(
        cleaner,
        "load_aliases",
        lambda: {"scem": "Sahyadri College of Engineering & Management, Mangaluru"},
    )

    df = pd.DataFrame(
        {
            "Name": ["  boomika   shetty ", "bob   rao"],
            "USN": ["4sf23ai001", "BAD_USN"],
            "College": ["SCEM, Mangaluru", "Unknown Institute"],
            "Team": ["Byte Ninjas", "ByteNinja"],
        }
    )

    cleaned_df, report = cleaner.process_dataframe(df, use_ai=False)

    # Extra USN_Valid column should NOT be added
    assert "USN_Valid" not in cleaned_df.columns
    assert list(cleaned_df.columns) == ["Name", "USN", "College", "Team"]

    # Cleaned values
    assert cleaned_df.loc[0, "Name"] == "Boomika Shetty"
    assert cleaned_df.loc[0, "USN"] == "4SF23AI001"
    assert cleaned_df.loc[0, "College"] == "Sahyadri College of Engineering & Management, Mangaluru"
    assert cleaned_df.loc[1, "College"] == "Unknown Institute"

    # Report checks
    assert report["rows"] == 2
    assert report["colleges_standardized"] == 1
    assert report["invalid_usns"] == ["BAD_USN"]
    assert len(report["duplicate_teams"]) == 1


def test_process_dataframe_with_mocked_ai(monkeypatch):
    monkeypatch.setattr(cleaner, "load_aliases", lambda: {})
    monkeypatch.setattr(
        cleaner,
        "ai_resolve_college",
        lambda raw: "St. Aloysius Institute of Management, Mangaluru",
    )

    df = pd.DataFrame(
        {
            "Name": ["Boomika Shetty"],
            "USN": ["4SF23CS010"],
            "College": ["st aloysius mng"],
            "Team": ["Team Nova"],
        }
    )

    cleaned_df, report = cleaner.process_dataframe(df, use_ai=True)

    assert cleaned_df.loc[0, "College"] == "St. Aloysius Institute of Management, Mangaluru"
    assert report["rows"] == 1
    assert report["invalid_usns"] == []
    assert report["duplicate_teams"] == []
    assert report["colleges_standardized"] == 1