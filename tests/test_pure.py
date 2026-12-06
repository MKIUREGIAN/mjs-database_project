"""Tests that need no database."""
import pytest
from lab.db import split_sql
from lab.plans import plan_shape, find_key
from lab.queries import QUERIES, WRONG_PLAN_ALTERNATIVES
from lab.recorder import describe_context, record
from lab.timing import summarize


def test_split_sql_ignores_comments_and_splits():
    parts = split_sql("-- c\nSELECT 1;\nSELECT 2;\n")
    assert parts == ["SELECT 1", "SELECT 2"]


def test_split_sql_handles_last_statement_without_semicolon():
    assert split_sql("SELECT 1;\nSELECT 2") == ["SELECT 1", "SELECT 2"]


def test_summarize():
    s = summarize([1.0, 2.0, 3.0])
    assert (s["median_ms"], s["min_ms"], s["max_ms"], s["runs"]) == (2.0, 1.0, 3.0, 3)
    assert abs(s["stdev_ms"] - 1.0) < 1e-9
    assert abs(s["cv"] - 0.5) < 1e-9


def test_summarize_single_run_has_zero_stdev():
    assert summarize([5.0])["stdev_ms"] == 0.0


def test_plan_shape():
    plan = [{"table": "o", "type": "ALL", "key": None}, {"table": "i", "type": "ref", "key": "idx_order"}]
    assert plan_shape(plan) == "o:ALL > i:ref(idx_order)"


def test_find_key_nested():
    doc = {"a": [{"subquery_cache": {"r_hit_ratio": 99}}, {"b": {"subquery_cache": 1}}]}
    assert find_key(doc, "subquery_cache") == [{"r_hit_ratio": 99}, 1]


def test_describe_context_counts_parts():
    script = ("SET GLOBAL InnoDB.OPTIMIZER_DISK_READ_COST=10.24;\nSET GLOBAL x=1;\n"
              "## version='13.1.2-MariaDB';\nCREATE TABLE IF NOT EXISTS `orders` (id int);\n"
              "REPLACE INTO mysql.table_stats VALUES ('shop', 'orders', 500000);\n"
              "REPLACE INTO mysql.column_stats VALUES (1);\nREPLACE INTO mysql.column_stats VALUES (2);\n"
              "set @opt_context='{\"ranges\": []}';")
    d = describe_context(script)
    assert d["set_global"] == 2
    assert d["create_table"] == 1
    assert d["column_stats_rows"] == 2
    assert d["version_line"] == "13.1.2-MariaDB"


def test_every_query_has_a_note():
    for name, q in QUERIES.items():
        assert q["sql"].upper().startswith("SELECT"), name
        assert len(q["look_for"]) > 20, name


def test_wrong_plan_alternatives_only_add_hints():
    base = WRONG_PLAN_ALTERNATIVES["optimizer's choice"]
    for label, sql in WRONG_PLAN_ALTERNATIVES.items():
        assert sql.replace(" FORCE INDEX (idx_status)", "").replace(
            " IGNORE INDEX FOR ORDER BY (idx_created)", "") == base, label
        
def test_record_disables_context_after_explain_error(monkeypatch):
    calls = []

    def fake_execute(conn, sql):
        calls.append(sql)
        if sql.startswith("EXPLAIN"):
            raise RuntimeError("simulated EXPLAIN failure")

    monkeypatch.setattr("lab.recorder.execute", fake_execute)

    with pytest.raises(RuntimeError, match="simulated EXPLAIN failure"):
        record(None, "SELECT 1")

    assert calls == [
        "SET SESSION optimizer_record_context = ON",
        "EXPLAIN SELECT 1",
        "SET SESSION optimizer_record_context = OFF",
    ]
