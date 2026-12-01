"""Download Motionen and Postulate with the Federal Council's answers from the parliament's API.

    PARL_API_KEY=... python -m parliament_rag.data

Writes data/businesses.parquet: one row per Motion or Postulat with its text, the reasons
and, once it has answered, the Federal Council's answer (Stellungnahme).
"""

import html
import os
import re
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

DATA_PATH = Path("data/businesses.parquet")

BASE_URL = "https://ws.parl.ch/api/v1/"
PAGE = 1000  # the service returns at most 1000 rows per request
TYPES = {"MOTION": "Motion", "POSTULAT": "Postulat"}
FIELDS = "id,number,type,submission,title,texts,response,authors,currentStatus"
# Recent years only: the free Azure AI Search tier holds 50 MB, text and vectors together.
# 2020-26 with all sections made a 77 MB index before any vectors.
SINCE = "2023-01-01"
# Each business has a public page on parlament.ch, which the answers cite.
URL = "https://www.parlament.ch/de/ratsbetrieb/suche-curia-vista/geschaeft?AffairId={}"

# Retry only errors that may pass on their own (rate limit, server trouble).
RETRY = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
HTTP = requests.Session()
HTTP.mount("https://", HTTPAdapter(max_retries=RETRY))


def fetch(business_type: str, since: str = SINCE) -> list[dict]:
    """All records of one business type submitted since a date, page by page."""
    rows = []
    while True:
        params = {
            "q": f'and(eq(type.key,"{business_type}"),ge(submission.date,"{since}"))',
            "sort": "id:asc",  # a fixed order, so pages neither overlap nor skip rows
            "page": len(rows) // PAGE,
            "size": PAGE,
            "lang": "de",  # texts submitted in French or Italian come translated
            "include": FIELDS,
        }
        headers = {"X-API-KEY": os.environ["PARL_API_KEY"]}
        response = HTTP.get(BASE_URL + "businesses", params=params, headers=headers, timeout=300)
        response.raise_for_status()
        body = response.json()
        rows += body["content"]
        if not body["page"]["hasNext"]:
            return rows


def clean_html(text: str | None) -> str:
    """HTML snippets to plain text, keeping paragraphs as blank lines for the chunker."""
    if not isinstance(text, str):
        return ""
    text = re.sub(r"</(p|li|div|h\d)>|<br\s*/?>", "\n\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    paragraphs = (re.sub(r"\s+", " ", p).strip() for p in text.split("\n\n"))
    return "\n\n".join(p for p in paragraphs if p)


def author(authors: dict) -> str:
    """Who submitted it: a member with their party, or a group or committee."""
    members = authors.get("assemblyMembers") or []
    organs = authors.get("organ") or []
    if members:
        m = members[0]
        party = (m.get("party") or {}).get("shortName")
        name = f"{m['firstName']} {m['lastName']}"
        return f"{name} ({party})" if party not in (None, "-") else name
    if organs:
        return organs[0]["name"]
    return ""


def build(rows: list[dict]) -> pd.DataFrame:
    """One clean row per Motion or Postulat, from the raw records."""
    raw = pd.json_normalize(rows)
    df = pd.DataFrame(
        {
            "number": raw["number"],
            "type": raw["type.key"].map(TYPES),
            "submitted": raw["submission.date"],
            "author": [author(row["authors"]) for row in rows],
            "title": raw["title"],
            "status": raw["currentStatus.name"],
            "proposal": raw["response.proposal.name"],
            "url": raw["id"].map(URL.format),
            "text": raw["texts.submittedText"].map(clean_html),
            "reason": raw["texts.statementOfReasons"].map(clean_html),
            "answer": raw["response.text"].map(clean_html),
        }
    )
    # The service can return the same business twice.
    return df.drop_duplicates("number", ignore_index=True)


def validate(df: pd.DataFrame) -> None:
    """Fail loudly instead of silently storing bad data."""
    problems = []
    if df["number"].duplicated().any():
        problems.append("duplicate numbers")
    for column in ["number", "type", "submitted", "title"]:
        if df[column].isna().any():
            problems.append(f"{column} missing")
    if (df["text"] == "").mean() > 0.01:
        problems.append("more than 1% without text")
    if problems:
        raise ValueError("; ".join(problems))


def update(path: Path = DATA_PATH) -> None:
    df = build(fetch("MOTION") + fetch("POSTULAT"))
    validate(df)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    answered = (df["answer"] != "").sum()
    print(f"{len(df)} Motionen and Postulate since {SINCE}, {answered} answered")


def load(path: Path = DATA_PATH) -> pd.DataFrame:
    return pd.read_parquet(path)


if __name__ == "__main__":
    update()
