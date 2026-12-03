from lab.db import split_sql
from lab.timing import summarize


def test_split_sql_ignores_comments_and_splits():
    parts = split_sql("-- c\nSELECT 1;\nSELECT 2;\n")
    assert parts == ["SELECT 1", "SELECT 2"]


def test_summarize():
    s = summarize([1.0, 2.0, 3.0])
    assert (s["median"], s["min"], s["max"]) == (2.0, 1.0, 3.0)
