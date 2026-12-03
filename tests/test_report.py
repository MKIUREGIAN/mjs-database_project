import json
from lab import report


def test_write_json(tmp_path):
    p = tmp_path / "r.json"
    report.write_json({"a": 1}, str(p))
    assert json.load(open(p)) == {"a": 1}
