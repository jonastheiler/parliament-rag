import json
from pathlib import Path

import pandas as pd

from parliament_rag.chunk import chunk, split


def test_split_packs_whole_paragraphs():
    text = "a" * 30 + "\n\n" + "b" * 30 + "\n\n" + "c" * 30
    assert split(text, max_chars=70) == ["a" * 30 + "\n\n" + "b" * 30, "c" * 30]


def test_split_breaks_long_paragraph_between_sentences():
    text = "Erster Satz. " * 10
    pieces = split(text.strip(), max_chars=40)
    assert all(len(p) <= 40 for p in pieces)
    assert " ".join(pieces) == text.strip()


def test_split_empty_section_gives_no_chunks():
    assert split("") == []


def test_chunk_ids_are_unique_search_keys():
    business = {
        "number": "24.3206",
        "type": "Motion",
        "title": "Titel",
        "author": "Hans Muster (SVP)",
        "proposal": "Ablehnung",
        "url": "https://example.org",
        "text": "Text",
        "reason": "",
        "answer": "Antwort",
    }
    chunks = chunk(pd.DataFrame([business]))
    assert list(chunks["id"]) == ["24_3206-text-0", "24_3206-answer-0"]
    assert "Antrag des Bundesrates: Ablehnung" in chunks.loc[1, "content"]


def test_eval_questions_are_well_formed():
    lines = Path("eval/questions.jsonl").read_text(encoding="utf-8").splitlines()
    questions = [json.loads(line) for line in lines]
    assert len(questions) >= 30
    assert all(q["question"].endswith("?") for q in questions)
    assert any(q["numbers"] == [] for q in questions)  # some have no answer in the corpus
