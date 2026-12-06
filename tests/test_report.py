"""The README must show exactly the numbers in the committed results."""
import json

import pytest

from lab import report
from lab.config import ROOT


RESULTS = ROOT / "results" / "laptop-win11" / "results.json"
REPEAT = ROOT / "results" / "laptop-win11-run2" / "results.json"



def test_write_json(tmp_path):
    p = tmp_path / "r.json"
    report.write_json({"a": 1}, str(p))
    assert json.load(open(p)) == {"a": 1}

def test_table_format():
    t = report.table(["a", "b"], [[1, 2]])
    assert t.splitlines() == ["| a | b |", "|---|---:|", "| 1 | 2 |"]


def test_update_readme_replaces_only_the_block():
    text = f"intro\n{report.START}\nold\n{report.END}\noutro"
    new = report.update_readme(text, f"{report.START}\nnew\n{report.END}")
    assert new == f"intro\n{report.START}\nnew\n{report.END}\noutro"




@pytest.fixture(scope="module")
def results():
    if not RESULTS.exists():
        pytest.skip("no committed results yet")
    return json.loads(RESULTS.read_text())




@pytest.fixture(scope="module")
def repeat():
    # the second run on the same machine (optional)
    if not REPEAT.exists():
        return None
    return json.loads(REPEAT.read_text())



def test_readme_matches_results(results, repeat):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert report.readme_block_in(readme) == report.readme_block(results, repeat), \
        "README results block is out of date: run python make_report.py"

def test_results_md_matches_results(results, repeat):
    assert (ROOT / "docs" / "RESULTS.md").read_text(encoding="utf-8") == report.full_report(results, repeat)



def test_findings_hold_in_committed_results(results):
    # the claims written in the README "Findings" section
    assert results["wrong_plan"]["is_wrong"] and results["wrong_plan"]["slowdown"] >= 1.5
    c = results["costs"]
    assert c["default_switch_pct"] < c["measured_crossover_pct"]
    assert c["innodb_costs_at_start"] == c["innodb_costs_at_end"]
    assert results["context_recorder"]["wrong_plan"]["same_plan"]
    assert results["context_recorder"]["three_table_join"]["same_plan"]
    assert results["context_recorder"]["wrong_plan"]["replay_server_rows"] == 0
    joins = {(j["state"], j["categories"]): j for j in results["histograms"]["join"]}
    assert joins[("JSON_HB", 2)]["shape"].startswith("o:ALL")
    assert joins[("eits_no_histogram", 2)]["shape"].startswith("p:")
    for t in results["plan_vs_actual"].values():
        assert t["timing"]["runs"] == results["meta"]["repeats"] >= 5
