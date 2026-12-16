import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "experiments" / "e8"))
import tune_threshold as t  # noqa: E402


def test_tune_picks_largest_threshold_meeting_recall(tmp_path):
    rows = [{"group": "leaking", "ids": ["SMITHXX"], "words": [["SMITHXX", 0.8]]} for _ in range(99)]
    rows.append({"group": "leaking", "ids": ["SMITHXX"], "words": [["SMITHXX", 0.45]]})
    rows += [{"group": "clean", "ids": ["SMITHXX"], "words": []} for _ in range(10)]
    c, o = tmp_path / "c.json", tmp_path / "o.json"
    c.write_text(json.dumps(rows)); t.tune(str(c), str(o))
    res = json.loads(o.read_text())
    assert res["chosen"] == 0.8  # one low-confidence file lost from 0.5 up gives exactly 99 percent, which still meets the rule; 0.9 loses all
