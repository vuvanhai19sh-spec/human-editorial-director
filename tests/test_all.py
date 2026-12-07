"""Tests: `python -m pytest tests` or plain `python tests/test_all.py` (no dependencies)."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import cut_snap as CS  # noqa: E402
import editorial_qc as E  # noqa: E402
import voice_tags as VT  # noqa: E402

QC = [sys.executable, str(REPO / "scripts/editorial_qc.py"), "--no-node"]


def _res(r, name):
    return next(x["result"] for x in r if name in x["check"])


def test_self_tests():
    for f in ("voice_tags.py", "cut_snap.py"):
        out = subprocess.run([sys.executable, str(REPO / "scripts" / f)], capture_output=True, text=True)
        assert out.returncode == 0 and "OK" in out.stdout, out.stderr


def test_tags_never_reach_tts():
    row = "Four bolts. ⏸ Never fitted. {slow} The day before. In port. {fast} Six seconds. Five."
    for seg in VT.segments(row):
        VT.assert_clean(seg["text"])
    assert not VT.has_tags(VT.strip(row))


def test_before_fails_after_passes():
    b = subprocess.run(QC + ["--script", str(REPO / "examples/before.md")], capture_output=True, text=True, encoding="utf-8")
    a = subprocess.run(QC + ["--script", str(REPO / "examples/after.md")], capture_output=True, text=True, encoding="utf-8")
    assert b.returncode == 1 and "EDITORIAL FAIL" in b.stdout
    assert a.returncode == 0 and "EDITORIAL PASS" in a.stdout, a.stdout
    r = E.run(REPO / "examples/before.md", use_node=False)
    assert _res(r, "banned stock phrases") == "FAIL"
    assert _res(r, "TTS-ready") == "FAIL"


def test_formats():
    assert len(E.rows(REPO / "examples/bilingual.md")) == 2
    assert len(E.rows(REPO / "examples/bilingual.md", "plain")) == 2 + 0   # "> " lines are never narration
    assert len(E.rows(REPO / "examples/after.md")) == 11


def test_mid_sentence_tag_is_one_sentence():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "s.md"; p.write_text("Eleven hours of work came down to {slow} one signature.\n", encoding="utf-8")
        S = E.sentences(E.rows(p))
        assert len(S) == 1 and S[0][4] == 9, S


def test_cut_check_with_work_folder():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "s.md").write_text("Their fuel, it turns out, comes from a pump. It was never meant for this job.\n", encoding="utf-8")
        spans, end = CS.clip_times(0.0, [{"dur": 3.0, "pause": 0.0}, {"dur": 2.5, "pause": 0.0}])
        W = [(0.0, 0.3, "Their"), (0.32, 0.7, "fuel,"), (0.9, 1.1, "it"), (1.12, 1.4, "turns"), (1.42, 1.7, "out,"),
             (1.9, 2.2, "comes"), (2.22, 2.4, "from"), (2.42, 2.5, "a"), (2.52, 3.0, "pump."),
             (3.15, 3.3, "It"), (3.32, 3.5, "was"), (3.52, 3.8, "never"), (3.82, 4.1, "meant"), (4.12, 4.3, "for"),
             (4.32, 4.6, "this"), (4.62, 5.65, "job.")]
        (d / "timing.json").write_text(json.dumps({"total_sec": end, "items": [{"kind": "say", "cut": 0.0}],
                                                   "scenes": [{"sentences": [{"start": a, "end": b} for a, b in spans]}]}))
        (d / "words.json").write_text(json.dumps([list(w) for w in W]))

        def cut_result(cut):
            (d / "shot_plan.json").write_text(json.dumps({"shots": [{"t0": 0.0, "t1": cut, "kind": "3d"}, {"t0": cut, "t1": end, "kind": "3d"}]}))
            return _res(E.run(d / "s.md", d, use_node=False), "cuts:")

        assert cut_result(1.0) == "FAIL"                     # through the word "it"
        snapped, rep = CS.snap_cuts([1.0], spans, lo=0.0, hi=end, words=W, min_shot=0.5)
        assert rep[0]["level"] == "comma", rep               # moved to the comma breath before "it"
        assert cut_result(snapped[0]) == "PASS"
        assert cut_result(3.0) == "PASS"                     # in the sentence gap


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f(); print("ok  ", f.__name__)
    print(f"{len(fns)} tests passed")
