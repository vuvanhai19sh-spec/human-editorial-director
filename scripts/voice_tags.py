"""Voice-direction tags for narration scripts (human-editorial-director).

Tags written inside narration lines:
  ⏸  (or {pause})   extra silence after the sentence it follows: 0.6 s each (⏸⏸ = 1.2 s)
  {slow}            what follows, up to the next ⏸ (or the end of the row), at speed x0.94 (narrator 0.98 -> 0.92)
  {fast}            what follows, up to the next ⏸ (or the end of the row), at speed x1.08 (narrator 0.98 -> 1.06)
A sentence of <= 3 words is never synthesized alone (Whisper mishears short clips: 'In port.' -> 'Import'); it is joined
to its neighbour in the same pause/speed run. Put a ⏸ before a punch line to give it its own beat.

Tags are DIRECTION, never words. Every text that goes to Kokoro or is compared with Whisper must pass through
strip() / segments(). Call strip() again inside your TTS wrapper and your ASR/WER normaliser as a safety net;
assert_clean() fails loudly if a tag character would still reach the engine.
Scripts without tags pass through unchanged.
"""
import re

PAUSE_S = 0.6
SPEED_FACTOR = {"slow": 0.94, "fast": 1.08}
_PAUSE = r"(?:⏸|\{pause\})"
TAG_RE = re.compile(rf"{_PAUSE}|\{{(?:slow|fast|pause)\}}")
_SENT = re.compile(r"(?<=[.?!…])\s+")


def strip(text: str) -> str:
    """remove every control tag; collapse the whitespace they leave behind"""
    t = TAG_RE.sub(" ", text)
    return re.sub(r"\s+([,.?!;:])", r"\1", re.sub(r"[ \t]{2,}", " ", t)).strip()


def has_tags(text: str) -> bool:
    return bool(TAG_RE.search(text))


def assert_clean(text: str) -> str:
    """raise if a tag (or a stray tag character) would be spoken"""
    if TAG_RE.search(text) or "⏸" in text or re.search(r"\{[a-z]*\}", text):
        raise ValueError(f"voice tag left in TTS/ASR text: {text!r}")
    return text


SHORT_W = 3


def segments(text: str):
    """[{text, pause, speed_factor}] per synthesized clip (one sentence, or a <= 3-word sentence joined to its neighbour),
    tags resolved. pause: extra seconds after the clip; speed_factor: 1.0 / 0.94 / 1.08 (multiply the role's base speed)."""
    t = re.sub(rf"\s*({_PAUSE})", r" \1", text.strip())          # "it. ⏸⏸ So" / "it.⏸ So" -> tokens
    toks = re.split(rf"({_PAUSE}|\{{(?:slow|fast)\}})", t)
    out, pend = [], 1.0
    for tok in toks:
        tok = tok.strip()
        if not tok: continue
        if re.fullmatch(_PAUSE, tok):
            if out: out[-1]["pause"] = round(out[-1]["pause"] + PAUSE_S, 3); out[-1]["_end"] = True
            pend = 1.0; continue
        m = re.fullmatch(r"\{(slow|fast)\}", tok)
        if m:
            if out: out[-1]["_end"] = True
            pend = SPEED_FACTOR[m.group(1)]; continue
        for s in (x.strip() for x in _SENT.split(tok)):
            if not s: continue
            prev = out[-1] if out else None
            joinable = prev and not prev.get("_end") and prev["speed_factor"] == pend
            if joinable and (len(s.split()) <= SHORT_W or len(prev["text"].split()) <= SHORT_W):
                prev["text"] = assert_clean(prev["text"] + " " + s)
            else:
                out.append({"text": assert_clean(s), "pause": 0.0, "speed_factor": pend})
    for o in out: o.pop("_end", None)
    return out


if __name__ == "__main__":   # self-test: python scripts/voice_tags.py
    s = "Not on this flight. Not on any flight before it. ⏸ So how did it get out? {slow} The day before. In port.⏸⏸ {fast}Six seconds left. Five."
    seg = segments(s)
    assert [x["text"] for x in seg] == ["Not on this flight.", "Not on any flight before it.", "So how did it get out?", "The day before. In port.", "Six seconds left. Five."], seg
    assert seg[1]["pause"] == 0.6 and seg[3]["pause"] == 1.2 and seg[2]["speed_factor"] == 1.0 and seg[3]["speed_factor"] == 0.94 and seg[4]["speed_factor"] == 1.08, seg
    assert [x["text"] for x in segments("This pump had done this before. ⏸ {slow} The day before. In port.")] == ["This pump had done this before.", "The day before. In port."]
    assert strip(s) == "Not on this flight. Not on any flight before it. So how did it get out? The day before. In port. Six seconds left. Five.", strip(s)
    assert strip("Plain {pause} text.") == "Plain text." and not has_tags(strip(s))
    try: assert_clean("left ⏸"); raise SystemExit("assert_clean missed a tag")
    except ValueError: pass
    print("voice_tags self-test OK")
