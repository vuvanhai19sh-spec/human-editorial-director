"""editorial_qc.py - Human Editorial Intelligence checks for documentary narration scripts (READ-ONLY).

Prints a PASS / WARN / FAIL report; writes nothing unless --json PATH is given.

  python scripts/editorial_qc.py --script my_script.md [--work build/work] [--json report.json] [--format auto|bilingual|plain]

Script formats (see docs/SCRIPT_FORMAT.md):
  bilingual   a narration line is the line directly above a "> " translation line (markdown, "## " sections)
  plain       every non-empty line that is not a heading / list / table / quote is a narration line
  auto        bilingual if the file has "> " lines, else plain (default)

Checks:
  rhythm      burstiness = stdev/mean sentence length (formula after detectext.py, MIT, scrapertweeter3-prog/ai-text-detector),
              flat 5-sentence windows, punch (<=5 w) / long (>=25 w) shares, longest sentence, opener variety
  ai-isms     banned stock phrases of documentary/AI prose (quotes in "..." are exempt), capped structures (triad closers,
              "Not X, not Y"), plus the avoid-ai-writing-detector gate (MIT, conorbronsdon/avoid-ai-writing) as a WARN signal
  retention   hook in the first 30 s (question or paradox + a number), pattern interrupts at least every 45 s of speech,
              cold-open loop paid off later
  kokoro      TTS readiness after utillayer/youtube-agent-skill scriptcheck.py (MIT): no parentheses / semicolons,
              <= 2 number groups per sentence, <= 16 words without a comma, no clock times in consecutive rows
  show/tell   narration that reads out lists or strings of numbers over a data graphic / on-screen text   (needs --work)
  cuts        picture cuts through a spoken word / sentence (needs --work: timing.json + shot_plan.json [+ words.json])
The --work files are described in docs/WORK_FORMAT.md.
Voice tags (⏸ {pause} {slow} {fast}, scripts/voice_tags.py) count as pauses / pattern interrupts and are never words.
Thresholds (TH) were hand-set on three English long-form documentary scripts; recalibrate them on your own retention data.
"""
import argparse
import json
import re
import statistics as st
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_tags as VT  # noqa: E402
import cut_snap as CS  # noqa: E402

REPO = Path(__file__).resolve().parent.parent                        # the skill / repo folder
_AIW = "node_modules/avoid-ai-writing-detector/bin/avoid-ai-writing.js"
NODE_GATE = next((d / _AIW for d in (REPO, Path.cwd()) if (d / _AIW).exists()), REPO / _AIW)   # `npm install` in the repo
GFX_KINDS = ("graphic", "data", "gfx5", "paper5")   # shot_plan "kind" values that show a data graphic / document on screen
WPM = 150   # estimate when no timing.json (Kokoro af_heart at speed 0.98 + sentence gaps measured ~152 wpm)

TH = {"burst": 0.55, "flat_share": 0.10, "punch": (0.12, 0.25), "long_share": 0.10, "max_len": 32, "opener_share": 0.18,
      "interrupt_gap_s": 45.0, "hook_s": 30.0, "num_groups": 2, "breath_w": 16, "cut_mid_share": 0.05, "aiw_findings": 2}

BANNED = {   # pattern -> why (documentary / LLM stock lines; checked outside "quotes")
    r"\bthis is the story of\b": "stock opener",
    r"\bto understand (?:the|this|why|how|what)\b": "lecture transition",
    r"\bput it this way\b": "stock quote lead-in",
    r"\bto this day\b": "stock phrase",
    r"\b(?:it(?:'s| is) worth noting|it is important to note|it's important to remember)\b": "LLM filler",
    r"\bplay(?:s|ed)? a (?:crucial|vital|key|pivotal) role\b": "LLM cliché",
    r"\b(?:a stark reminder|serves? as a reminder|a testament to|a sobering)\b": "LLM cliché",
    r"\btragic(?:ally)?\b": "telling the emotion",
    r"\bsent shockwaves\b": "news cliché",
    r"\blittle did (?:they|he|she|anyone) know\b": "melodrama",
    r"\b(?:in the end|at the end of the day|the rest is history|only time will tell|one thing is clear)\b": "stock closer",
    r"\b(?:delve|navigate the|landscape of|game[- ]changer|perfect storm|ticking time bomb|chain of events)\b": "LLM cliché",
    r"\b(?:would change everything|nothing would ever be the same|changed forever|what happened next)\b": "clickbait cliché",
    r"\bmake no mistake\b": "stock emphasis",
    r"\bthe question (?:the report|that) (?:leaves|remains)\b": "stock closer",
    r"\bmade (?:all )?the difference\b": "stock closer",
}
CAPPED = {   # structure -> max uses per episode
    "triad closer (X, Y, and Z. ending a section)": 1,
    "'Not X, (and) not Y' construction": 1,
}
INTERRUPT = re.compile(r"\?|^(?:But|Yet|Still|Instead|Except|And yet|Even)\b|\b(?:never|no one|nobody|nothing|none of|the same|again|only|wrong|until)\b", re.I)
NUMW = r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|half|\d[\d,.:]*)"
NUM_GROUP = re.compile(rf"\b{NUMW}(?:[- ](?:and[- ])?(?:{NUMW}|point|percent|feet|knots|seconds?|minutes?))*\b", re.I)
STOP = set("about after again against among around because before being below between could during every first found would there their these those which while where other under until with without into from that this they them then than were what when have been more most much over such only also just very still the and for are was not but".split())


# ---------------------------------------------------------------- parsing
SKIP_SECTIONS = ("Open points", "New claims", "QC ", "Notes")   # "## " sections that hold no narration


def rows(script, fmt="auto"):
    """[(section, narration_line_with_tags)] in script order (`[claim tags]` / version marks removed, voice tags kept)"""
    L = Path(script).read_text(encoding="utf-8").splitlines(); out = []; sec = ""
    if fmt == "auto": fmt = "bilingual" if any(l.startswith("> ") for l in L) else "plain"
    for i, l in enumerate(L):
        if l.startswith("## "): sec = l[3:]
        if any(k in sec for k in SKIP_SECTIONS): continue
        if not l.strip() or l.startswith(("> ", "#", "*", "|", "- ", "<!--")): continue
        if fmt == "bilingual" and not (i + 1 < len(L) and L[i + 1].startswith("> ")): continue
        t = re.sub(r" ?`\[[^`]*\]`", "", l); t = re.sub(r"^[★✚✎] ", "", t).strip()
        if t: out.append((sec, t))
    return out


def _numnorm(s):
    """number groups as the ear hears them: designators (Boeing 737-9, flight 1282, UH-60L, PAT25) are names, and
    "fourteen thousand, eight hundred" is one number"""
    s = re.sub(r"\b(?:[A-Z][\w-]*|[Ff]light|[Rr]oute|[Rr]unway|[Ww]ire|[Pp]ier) \d[\w-]*", "NAME", s)
    s = re.sub(r"\b[A-Z]+-?\d+[A-Z]?\b", "NAME", s)
    return re.sub(r"\b(thousand|million|billion), (?=(?:one|two|three|four|five|six|seven|eight|nine)\b)", r"\1 ", s, flags=re.I)


def unquote(s):   # quotes of real people / documents are exempt from style rules
    return re.sub(r"[\"“][^\"”]{1,300}[\"”]", " QUOTE ", s)


def sentences(rs):
    """[(row_index, section, sentence_clean, pause_after, n_words)]"""
    out = []
    for i, (sec, t) in enumerate(rs):
        parts = []   # (text, pause_after); segments join <= 3-word sentences into one TTS clip, rhythm counts real sentences
        for sg in VT.segments(t):
            ps = [x.strip() for x in VT._SENT.split(sg["text"]) if x.strip()]
            parts += [(x, sg["pause"] if k == len(ps) - 1 else 0.0) for k, x in enumerate(ps)]
        merged = []   # a tag in mid-sentence ("and {slow} one signature.") splits a clip, not a sentence
        for x, pz in parts:
            if merged and not re.search(r"[.?!…][\"”’)]*$", merged[-1][0]):
                merged[-1] = (merged[-1][0] + " " + x, merged[-1][1] + pz)
            else:
                merged.append((x, pz))
        for x, pz in merged:
            out.append((i, sec, x, pz, len(re.findall(r"[\w'’-]+", x))))
    return out


def row_times(rs, work):
    """[(t_start, t_end)] per script row: timing.json when available, else words at WPM"""
    if work and (Path(work) / "timing.json").exists():
        T = json.loads((Path(work) / "timing.json").read_text(encoding="utf-8"))
        says = [it for it in T["items"] if it["kind"] == "say"]
        if len(says) == len(rs):
            ends = [it["cut"] for it in T["items"][1:]] + [T["total_sec"]]
            nxt = {id(it): e for it, e in zip(T["items"], ends)}
            return [(it["cut"], nxt[id(it)]) for it in says], "timing.json"
    t, out = 0.0, []
    for _, s in rs:
        d = len(VT.strip(s).split()) / WPM * 60 + 0.3 + VT.PAUSE_S * len(re.findall(r"⏸|\{pause\}", s)); out.append((t, t + d)); t += d
    return out, f"estimated at {WPM} wpm"


# ---------------------------------------------------------------- checks
def run(script, work=None, use_node=True, fmt="auto"):
    rs = rows(script, fmt); S = sentences(rs); res = []
    add = lambda name, level, detail: res.append({"check": "editorial: " + name, "result": level, "detail": detail})
    if not S:
        add("narration lines found", "FAIL", "0 narration lines parsed"); return res
    n = [s[4] for s in S]; m = st.mean(n); sd = st.pstdev(n); burst = sd / m
    add(f"rhythm: burstiness (stdev/mean sentence length) >= {TH['burst']}", "PASS" if burst >= TH["burst"] else "FAIL",
        {"burstiness": round(burst, 2), "mean_words": round(m, 1), "stdev": round(sd, 1), "sentences": len(n)})
    flat = [i for i in range(len(n) - 4) if st.pstdev(n[i:i + 5]) / max(1e-9, st.mean(n[i:i + 5])) < 0.30]
    fs = len(flat) / max(1, len(n) - 4)
    add(f"rhythm: flat 5-sentence windows (CV < 0.30) <= {TH['flat_share']:.0%}", "PASS" if fs <= TH["flat_share"] else "FAIL",
        {"share": round(fs, 3), "flat_windows": len(flat), "examples": [S[i][2][:60] + " ..." for i in flat[::max(1, len(flat) // 3)][:3]]})
    punch = sum(x <= 5 for x in n) / len(n); lng = sum(x >= 25 for x in n) / len(n); mx = max(n)
    lo, hi = TH["punch"]
    ok = lo <= punch <= hi and lng <= TH["long_share"] and mx <= TH["max_len"]
    add(f"rhythm: punch lines (<=5 w) {lo:.0%}-{hi:.0%}, long (>=25 w) <= {TH['long_share']:.0%}, max <= {TH['max_len']} w", "PASS" if ok else "FAIL",
        {"punch": round(punch, 3), "long": round(lng, 3), "max": mx, "longest": [s[2][:70] for s in sorted(S, key=lambda s: -s[4])[:2] if s[4] >= 25]})
    first = [re.sub(r"[^\w']", "", s[2].split()[0]).lower() for s in S]
    top = max(set(first), key=first.count); share = first.count(top) / len(first)
    run3 = [S[i][2][:40] for i in range(len(first) - 2) if first[i] == first[i + 1] == first[i + 2]]
    add(f"rhythm: no opener word > {TH['opener_share']:.0%} of sentences, no 3 in a row", "PASS" if share <= TH["opener_share"] and not run3 else "WARN",
        {"top_opener": top, "share": round(share, 3), "three_in_a_row": run3[:3]})

    # ai-isms
    hits = []
    for i, (sec, t) in enumerate(rs):
        u = unquote(VT.strip(t))
        for p, why in BANNED.items():
            for mm in re.finditer(p, u, re.I): hits.append(f"row {i + 1}: '{mm.group(0)}' ({why})")
    add("ai-isms: banned stock phrases (quotes exempt)", "PASS" if not hits else "FAIL", hits[:12] or "0 hits")
    caps = {k: [] for k in CAPPED}
    last_of_sec = {i for i in range(len(rs)) if i + 1 == len(rs) or rs[i + 1][0] != rs[i][0]}
    for i, (sec, t) in enumerate(rs):
        u = unquote(VT.strip(t))
        if i in last_of_sec and re.search(r"(?:^|[.?!]\s)[^.?!]*\b[\w' -]+, [\w' -]+,? and [\w' -]+\.\s*$", u): caps["triad closer (X, Y, and Z. ending a section)"].append(f"row {i + 1}")
        if re.search(r"\bNot [^.?!]{2,60}[,.] (?:and )?not\b", u): caps["'Not X, (and) not Y' construction"].append(f"row {i + 1}")
    over = {k: v for k, v in caps.items() if len(v) > CAPPED[k]}
    add("ai-isms: capped structures (triad closer <= 1, 'Not X, not Y' <= 1)", "PASS" if not over else "FAIL", over or {k: len(v) for k, v in caps.items()})
    if use_node: res.extend(_node_gate(rs, add))

    # retention
    tm, src = row_times(rs, work)
    stimes = []
    for (i, sec, txt, pause, w) in S:   # sentence start time: spread a row's sentences over its span by words
        stimes.append(None)
    for i in range(len(rs)):
        idx = [k for k, s in enumerate(S) if s[0] == i]; a, b = tm[i]; tot = sum(S[k][4] for k in idx) or 1; acc = 0
        for k in idx: stimes[k] = a + (b - a) * acc / tot; acc += S[k][4]
    hook = " ".join(S[k][2] for k in range(len(S)) if stimes[k] < TH["hook_s"])
    hook_q = bool(re.search(r"\?", hook)) or bool(INTERRUPT.search(hook) and re.search(r"\b(?:but|yet|never|no one|only|the same|still)\b", hook, re.I))
    hook_n = bool(NUM_GROUP.search(hook))
    add(f"retention: hook in the first {TH['hook_s']:.0f} s (question or paradox + a number)", "PASS" if hook_q and hook_n else "FAIL",
        {"question_or_paradox": hook_q, "number": hook_n, "questions_total": sum("?" in s[2] for s in S), "time_base": src})
    marks = [stimes[k] for k, s in enumerate(S) if INTERRUPT.search(s[2]) or s[3] > 0 or (s[4] <= 4 and k and S[k - 1][4] >= 12)]
    end = tm[-1][1]; pts = [0.0] + sorted(marks) + [end]
    gaps = [(round(a), round(b - a)) for a, b in zip(pts, pts[1:]) if b - a > TH["interrupt_gap_s"]]
    add(f"retention: pattern interrupt (question / turn / paradox / pause / punch after a long line) every <= {TH['interrupt_gap_s']:.0f} s",
        "PASS" if not gaps else "FAIL", {"gaps_over_limit (start_s, length_s)": gaps[:8], "interrupts": len(marks), "time_base": src})
    cold = [S[k][2] for k in range(len(S)) if S[k][1] == S[0][1]]
    seeds = {w.lower() for s in cold if "?" in s or re.search(r"\b(?:would find|later|why|how|what)\b", s, re.I) for w in re.findall(r"[A-Za-z]{5,}", s)} - STOP
    later = " ".join(s[2] for k, s in enumerate(S) if k > len(S) * 0.4).lower()
    paid = sorted(w for w in seeds if re.search(rf"\b{w}", later))
    add("retention: a cold-open question / loop is paid off after 40 % of the film", "PASS" if paid else "WARN",
        {"loop_words": sorted(seeds)[:10], "paid_off": paid[:10]})

    # kokoro readiness
    bad = []
    for (i, sec, txt, pause, w) in S:
        u = unquote(txt)
        if re.search(r"[()\[\];]", u): bad.append(f"row {i + 1}: parentheses/semicolon: '{txt[:50]}'")
        g = len(NUM_GROUP.findall(_numnorm(u)))
        if g > TH["num_groups"]: bad.append(f"row {i + 1}: {g} number groups in one sentence: '{txt[:50]}'")
        longest = max(len(x.split()) for x in re.split(r"[,:.?!]", u))
        if longest > TH["breath_w"]: bad.append(f"row {i + 1}: {longest} words without a breath (comma): '{txt[:50]}'")
    clock = [i for i, (_, t) in enumerate(rs) if re.search(r"\b\d{1,2}:\d{2}", t)]
    cc = [f"rows {a + 1}-{b + 1}" for a, b in zip(clock, clock[1:]) if b == a + 1]
    if cc: bad.append("clock times in consecutive rows: " + ", ".join(cc[:6]))
    add(f"kokoro: TTS-ready (no ()/;, <= {TH['num_groups']} number groups, <= {TH['breath_w']} w per breath, no back-to-back clock times)",
        "PASS" if not bad else "FAIL", {"issues": len(bad), "first": bad[:10]})

    # show, don't tell + cut alignment (need the built plan)
    if work and (Path(work) / "shot_plan.json").exists() and src == "timing.json":
        P = json.loads((Path(work) / "shot_plan.json").read_text(encoding="utf-8")); shots = P["shots"]
        dup = []
        for i, (sec, t) in enumerate(rs):
            a, b = tm[i]; on = [s for s in shots if s["t0"] < b - 0.2 and s["t1"] > a + 0.2]
            gfx = any(s["kind"] in GFX_KINDS for s in on)
            scr = " ".join(json.dumps(s.get("overlay") or {}, ensure_ascii=False) + " " + " ".join(map(str, s.get("lines") or [])) for s in on).lower()
            u = unquote(VT.strip(t)); nums = NUM_GROUP.findall(u)
            items = max((len(re.findall(r",", x)) + 1 for x in re.split(r"[.?!:]", u) if re.search(r",[^,]+,[^,]+(?:,| and )", x)), default=0)
            same = [x for x in nums if x.lower() in scr or x.lower().split("-")[0] in re.findall(r"\[([^\]]+)\]", scr)]
            if gfx and (len(nums) >= 3 or items >= 3): dup.append(f"row {i + 1}: reads {len(nums)} numbers / {items}-item list over a graphic")
            elif len(same) > 1: dup.append(f"row {i + 1}: repeats {len(same)} on-screen numbers")
        shown = sum(1 for i in range(len(rs)) if any(s["kind"] in GFX_KINDS or s.get("overlay") for s in shots if s["t0"] < tm[i][1] - 0.2 and s["t1"] > tm[i][0] + 0.2))
        add("show-don't-tell: no lists / number strings read over graphics, <= 1 repeated on-screen number per row", "PASS" if not dup else "WARN",
            {"rows_with_on_screen_info": shown, "duplicating_rows": len(dup), "ratio_tell": round(len(dup) / max(1, shown), 2), "first": dup[:8]})
        T = json.loads((Path(work) / "timing.json").read_text(encoding="utf-8"))
        segs = sorted((se["start"], se["end"]) for sc in T["scenes"] for se in sc.get("sentences", []))
        cuts = sorted({round(s["t0"], 3) for s in shots})[1:]
        wf = Path(work) / "words.json"   # Whisper word timings on the timeline clock (see cut_snap.py)
        words = [tuple(x) for x in json.loads(wf.read_text(encoding="utf-8"))] if wf.exists() else None
        mid = [round(c, 1) for c in cuts if not CS.at_break(c, segs, words)]
        sh = len(mid) / max(1, len(cuts))
        what = "cuts through a word (not at a sentence gap / comma / word break)" if words else "cuts inside a spoken sentence (no words.json)"
        add(f"cuts: {what} <= {TH['cut_mid_share']:.0%}", "PASS" if sh <= TH["cut_mid_share"] else "FAIL",
            {"bad_cuts": len(mid), "cuts": len(cuts), "share": round(sh, 3), "at_s": mid[:10], "fix": "cut_snap.snap_cuts() in the build plan step"})
    else:
        add("show-don't-tell + cut alignment", "WARN", "skipped: pass --work with timing.json + shot_plan.json (docs/WORK_FORMAT.md)")
    return res


def _node_gate(rs, add):
    """avoid-ai-writing-detector (MIT) on the narration only; WARN signal, never blocks on its own"""
    if not NODE_GATE.exists():
        add("avoid-ai-writing detector", "WARN", "not installed - run `npm install` in the repo folder (or pass --no-node)"); return []
    txt = "\n\n".join(VT.strip(t) for _, t in rs)
    try:
        r = subprocess.run(["node", str(NODE_GATE), "--context", "general"], input=txt, capture_output=True, text=True, encoding="utf-8", timeout=120)
        d = json.loads(r.stdout)
    except Exception as e:   # noqa: BLE001
        add("avoid-ai-writing detector", "WARN", f"could not run: {e}"); return []
    iss = d.get("issues", [])
    add(f"avoid-ai-writing detector: <= {TH['aiw_findings']} findings", "PASS" if len(iss) <= TH["aiw_findings"] else "WARN",
        {"findings": len(iss), "score": d.get("score"), "label": d.get("label"), "class": d.get("document_classification"),
         "types": [f"{i.get('type')}: {str(i.get('text') or i.get('message') or '')[:70]}" for i in iss[:6]]})
    return []


def main():
    ap = argparse.ArgumentParser(description="Human Editorial Intelligence checks (read-only)")
    ap.add_argument("--script", required=True, help="narration script (.md / .txt)")
    ap.add_argument("--work", help="build folder with timing.json + shot_plan.json [+ words.json] (docs/WORK_FORMAT.md)")
    ap.add_argument("--json", help="also write the report as JSON")
    ap.add_argument("--format", default="auto", choices=("auto", "bilingual", "plain"))
    ap.add_argument("--no-node", action="store_true", help="skip the avoid-ai-writing-detector (Node.js) check")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")   # same bytes on every OS / console
    res = run(Path(a.script), Path(a.work) if a.work else None, not a.no_node, a.format)
    for r in res: print(f"{r['result']:<4} {r['check']} · {json.dumps(r['detail'], ensure_ascii=False)[:420]}")
    nf = sum(r["result"] == "FAIL" for r in res); nw = sum(r["result"] == "WARN" for r in res)
    print(f"EDITORIAL {'PASS' if not nf else 'FAIL'}  ({len(res) - nf - nw} pass, {nw} warn, {nf} fail)")
    if a.json: Path(a.json).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    sys.exit(1 if nf else 0)


if __name__ == "__main__":
    main()
