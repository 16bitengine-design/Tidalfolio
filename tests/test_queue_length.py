"""A script whose narration is outside the 90 to 210 s rule must not stall the queue: --next sets it aside and renders the next one."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import puppet_render as PR            # noqa: E402
from puppet import render as R        # noqa: E402


def _setup(tmp_path, monkeypatch, names):
    (tmp_path / "scripts").mkdir()
    for n in names:
        (tmp_path / "scripts" / n).write_text(json.dumps({"engine": "puppet", "look": "noir", "scenes": []}))
    (tmp_path / "queue-puppet.txt").write_text("\n".join(names) + "\n")
    monkeypatch.setattr(PR, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["puppet_render.py", "--next"])


def test_length_error_is_a_system_exit():
    assert issubclass(R.LengthError, SystemExit)         # a direct render still stops with the same message


def test_next_skips_a_script_with_the_wrong_length(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, ["a.json", "b.json"])
    rendered = []

    def fake_render(path, dry=False, workers=None):
        rendered.append(Path(path).name)
        if Path(path).name == "a.json":
            raise R.LengthError("Video would be 69.1s but every video must run 90 to 210 s. Nothing was rendered.")

    monkeypatch.setattr(R, "render_script", fake_render)
    PR.main()
    assert rendered == ["a.json", "b.json"]
    assert (tmp_path / "done-puppet.txt").read_text().split() == ["b.json"]       # only the one that rendered is done
    assert (tmp_path / "blocked-puppet.txt").read_text().startswith("a.json")     # the short one is set aside, with the reason


def test_blocked_script_is_not_tried_again(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, ["a.json", "b.json"])
    (tmp_path / "blocked-puppet.txt").write_text("a.json  # length: too short\n")
    rendered = []
    monkeypatch.setattr(R, "render_script", lambda path, dry=False, workers=None: rendered.append(Path(path).name))
    PR.main()
    assert rendered == ["b.json"]


def test_all_scripts_blocked_is_a_failure(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, ["a.json"])

    def fake_render(path, dry=False, workers=None):
        raise R.LengthError("Video would be 300.0s but every video must run 90 to 210 s.")

    monkeypatch.setattr(R, "render_script", fake_render)
    assert PR.main() == 4                       # nothing went out: the workflow raises its failure issue
