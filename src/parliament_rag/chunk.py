"""Split each business into chunks: the pieces that get embedded, indexed and retrieved.

    python -m parliament_rag.chunk

Writes data/chunks.parquet. A chunk never mixes sections, so a retrieved chunk is either
what parliament asked for or what the Federal Council answered.
"""

import re
from pathlib import Path

import pandas as pd

from parliament_rag import data

CHUNKS_PATH = Path("data/chunks.parquet")

# The submitter's reasons (Begründung) are left out to fit the free search tier: they argue
# for the request, while the text says what is asked and the answer what the government thinks.
SECTIONS = {
    "text": "Eingereichter Text",
    "answer": "Stellungnahme des Bundesrates",
}
# About 500 tokens of German: most sections fit in one chunk, long answers split in 2-3.
MAX_CHARS = 2000


def split(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Pack whole paragraphs into pieces of at most max_chars, without overlap.

    Paragraph breaks are natural topic breaks, so no overlap is needed to keep a thought
    together. A paragraph that is too long on its own is split between sentences.
    """
    units = []
    for paragraph in text.split("\n\n"):
        if len(paragraph) <= max_chars:
            units.append(paragraph)
        else:
            units += pack(re.split(r"(?<=[.!?])\s+", paragraph), " ", max_chars)
    return pack(units, "\n\n", max_chars)


def pack(units: list[str], sep: str, max_chars: int) -> list[str]:
    """Greedily join units with sep into pieces of at most max_chars."""
    pieces, current = [], ""
    for unit in units:
        if current and len(current) + len(sep) + len(unit) > max_chars:
            pieces.append(current)
            current = unit
        else:
            current = f"{current}{sep}{unit}" if current else unit
    if current:
        pieces.append(current)
    return pieces


def header(row: pd.Series, section: str) -> str:
    """Context every chunk carries, so it stands on its own in the index and the prompt."""
    lines = [f"{row['type']} {row['number']}: {row['title']}", f"Eingereicht von {row['author']}"]
    if section == "answer" and row["proposal"]:
        lines.append(f"Antrag des Bundesrates: {row['proposal']}")
    lines.append(f"Abschnitt: {SECTIONS[section]}")
    return "\n".join(lines)


def chunk(businesses: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, business in businesses.iterrows():
        for section in SECTIONS:
            for i, piece in enumerate(split(business[section])):
                rows.append(
                    {
                        # Search keys allow letters, digits, "_", "-" and "=", not ".".
                        "id": f"{business['number'].replace('.', '_')}-{section}-{i}",
                        "number": business["number"],
                        "section": section,
                        "title": business["title"],
                        "url": business["url"],
                        "content": f"{header(business, section)}\n\n{piece}",
                    }
                )
    return pd.DataFrame(rows)


def load(path: Path = CHUNKS_PATH) -> pd.DataFrame:
    return pd.read_parquet(path)


if __name__ == "__main__":
    chunks = chunk(data.load())
    chunks.to_parquet(CHUNKS_PATH, index=False)
    sizes = chunks["content"].str.len()
    print(f"{len(chunks)} chunks, median {sizes.median():.0f} chars, max {sizes.max()}")
    print(chunks["section"].value_counts().to_string())
