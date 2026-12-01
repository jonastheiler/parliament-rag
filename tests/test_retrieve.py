import numpy as np

from parliament_rag.evaluate import first_hit, scores
from parliament_rag.retrieve import shorten


def test_shorten_truncates_and_normalizes():
    vectors = np.array([[3.0, 4.0, 12.0]])
    short = shorten(vectors, dims=2)
    assert np.allclose(short, [[0.6, 0.8]])


def test_first_hit_counts_distinct_businesses():
    # Two chunks of 20.1000 come first; 21.2000 is the second distinct business.
    assert first_hit(["20.1000", "20.1000", "21.2000"], gold=["21.2000"]) == 2
    assert first_hit(["20.1000"], gold=["21.2000"]) is None


def test_scores():
    s = scores([1, 2, None, 10])
    assert s["hit@1"] == 0.25
    assert s["hit@5"] == 0.5
    assert np.isclose(s["MRR"], (1 + 0.5 + 0.1) / 4)
