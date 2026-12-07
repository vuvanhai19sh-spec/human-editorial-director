"""cut_snap.py - put picture cuts in the breaths, not in the words (human-editorial-director).

Splitting a multi-shot narration row by shot weight put 15-37 % of cuts mid-sentence in our tests. In a build:

    import voice_tags as VT, cut_snap as CS
    segs = VT.segments(row_text)                               # clips + pauses + speed from ⏸ {slow} {fast}
    # synthesize seg["text"] at SPEED[role] * seg["speed_factor"] -> durations
    spans, row_end = CS.clip_times(row_t0, [{"dur": d, "pause": s["pause"]} for d, s in zip(durs, segs)], gap=SENT_GAP)
    raw = [row_t0 + (row_end - row_t0) * c for c in cumulative_weight_fractions]   # the old proportional cuts
    cuts, rep = CS.snap_cuts(raw, spans, lo=row_t0, hi=row_end)

    # better: pass words=[(start, end, text), ...] from the Whisper WER pass (word_timestamps=True), shifted to the timeline

Preference: a sentence gap or ⏸ pause (moved <= 1.5 s, cut `lead` = 0.15 s before the next voice, the pipeline's
"cut leads its voice" rule), else a comma / breath between words (<= 1.0 s), else a plain word boundary (<= 0.6 s).
A shot never gets shorter than `min_shot`; a cut with no qualifying break stays and is reported.
The build writes the word timings to work/words.json ([[start, end, word], ...], timeline clock) so editorial_qc.py
can tell a cut at a breath from a cut through a word. Gate: cuts not at a break <= 5 %.
"""

TOL = 0.25   # a cut closer than this to either end of a spoken span counts as "in the breath"


def clip_times(t0, clips, gap=0.15):
    """spoken spans [(start, end)] for consecutive clips of one row. clips: [{"dur": s, "pause": extra_s}];
    gap = normal silence between clips; a clip's ⏸ pause is added after it. Returns (spans, end_of_last_voice)."""
    spans, t = [], t0
    for k, c in enumerate(clips):
        spans.append((round(t, 3), round(t + c["dur"], 3))); t += c["dur"]
        if k + 1 < len(clips): t += gap + c.get("pause", 0.0)
    return spans, round(t, 3)


def inside(c, spans, tol=TOL):
    """the span a cut falls inside (more than tol from both ends), else None"""
    return next(((a, b) for a, b in spans if a + tol < c < b - tol), None)


def mid_sentence(cuts, spans, tol=TOL):
    return [c for c in cuts if inside(c, spans, tol)]


LEVELS = (("sentence", 1.5), ("comma", 1.0), ("word", 0.6))   # preference order, max shift (s) per level


def break_points(spans, words=None, lead=0.15):
    """candidate cut points by level. spans: spoken sentence/clip spans; words: optional Whisper word timings
    [(start, end, text)] in the same clock (the build's WER pass already has them: word_timestamps=True)."""
    spans = sorted(spans); pts = {"sentence": [], "comma": [], "word": []}
    for (a, b), (c, d) in zip(spans, spans[1:]):
        if c > b: pts["sentence"].append(round(max(b, c - lead), 3))   # in the gap, leading the next voice
    for (s0, e0, w0), (s1, e1, w1) in zip(words or [], (words or [])[1:]):
        if s1 - e0 > 0.6: continue                                    # that is a sentence gap, handled above
        at = round(max(e0, s1 - 0.05), 3)                             # just before the next word starts
        pts["comma" if w0.rstrip().endswith((",", ";", ":")) or s1 - e0 >= 0.12 else "word"].append(at)
    return pts


def snap_cuts(cuts, spans, lo=None, hi=None, words=None, lead=0.15, min_shot=1.5, levels=LEVELS):
    """move each cut that falls inside a spoken span to the best break: a sentence gap (<= 1.5 s away), else a comma /
    breath between words (<= 1.0 s), else any word boundary (<= 0.6 s) - word levels need `words`. Never makes a shot
    shorter than min_shot. lo/hi = outer cut times of the row / timeline. Returns (new_cuts, report)."""
    spans = sorted(spans); pts = break_points(spans, words, lead)
    lo = spans[0][0] if lo is None else lo; hi = spans[-1][1] if hi is None else hi
    out, rep, prev = [], [], lo
    cuts = sorted(cuts)
    for i, c in enumerate(cuts):
        nxt = cuts[i + 1] if i + 1 < len(cuts) else hi
        if not inside(c, spans):
            out.append(c); prev = c; continue
        best = None
        for lv, ms in levels:
            ok = [p for p in pts[lv] if abs(p - c) <= ms and p - prev >= min_shot and nxt - p >= min_shot]
            if ok: best = (lv, min(ok, key=lambda x: abs(x - c))); break
        if best:
            out.append(best[1]); prev = best[1]; rep.append({"cut": c, "to": best[1], "level": best[0], "moved": round(best[1] - c, 3)})
        else:
            out.append(c); prev = c; rep.append({"cut": c, "to": None, "level": None, "why": f"no break that keeps shots >= {min_shot} s"})
    return out, rep


def at_break(c, spans, words=None, tol=0.1):
    """True when a cut is in a sentence gap or within tol of a comma / word break (the QC's notion of 'in the breath')"""
    if not inside(c, spans): return True
    pts = break_points(spans, words)
    return any(abs(c - p) <= tol for lv in ("comma", "word") for p in pts[lv])


if __name__ == "__main__":   # self-test: python cut_snap.py
    spans, end = clip_times(10.0, [{"dur": 2.0, "pause": 0.0}, {"dur": 3.0, "pause": 0.6}, {"dur": 2.5, "pause": 0.0}])
    assert spans == [(10.0, 12.0), (12.15, 15.15), (15.9, 18.4)] and end == 18.4, (spans, end)
    cuts, rep = snap_cuts([13.0, 16.6], spans, lo=10.0, hi=18.4)   # no words: sentence gaps only
    assert cuts == [12.0, 15.75], (cuts, rep)          # 13.0 -> gap after clip 1; 16.6 -> the ⏸ gap (lead 0.15 before 15.9)
    assert not mid_sentence(cuts, spans)
    c2, r2 = snap_cuts([17.5], spans, lo=16.2, hi=18.4)   # gap at 15.75 is outside the shot window -> left, reported
    assert c2 == [17.5] and r2[0]["to"] is None, r2
    W = [(12.15, 12.6, "Their"), (12.62, 13.1, "fuel,"), (13.3, 13.7, "comes"), (13.72, 14.2, "from"), (14.22, 15.15, "a pump.")]
    c3, r3 = snap_cuts([13.9], spans, lo=12.0, hi=15.75, words=W, min_shot=1.0)   # sentence gaps too far for min_shot -> comma
    assert c3 == [13.25] and r3[0]["level"] == "comma", r3
    assert at_break(13.25, spans, W) and not at_break(13.5, spans, W)
    print("cut_snap self-test OK")
