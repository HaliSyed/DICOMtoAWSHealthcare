import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
import check_numbers as c  # noqa: E402


def test_check_numbers(tmp_path):
    (tmp_path / "r.json").write_text(json.dumps({"a": {"b": [1.5, 20]}}))
    (tmp_path / "c.csv").write_text("id,value,source,path,tolerance\nok,20,r.json,a.b.1,0\nbad,1.6,r.json,a.b.0,0.01\nmiss,1,nofile.json,x,0\n")
    out = c.check(tmp_path / "c.csv", tmp_path)
    assert len(out) == 2 and out[0].startswith("bad") and out[1].startswith("miss")
