---
name: human-editorial-director
description: Edit a fact-checked documentary narration script into a human voice before TTS. Covers the rhythm of punch lines against breathing lines, hooks, loops and pattern interrupts, show-don't-tell against the on-screen graphics, restrained irony, and voice-direction tags (⏸ {slow} {fast}) for engines without SSML such as Kokoro. Prove the result with scripts/editorial_qc.py. Use it whenever the user asks to write, rewrite, polish, "humanize", tighten or pace a narration or voice-over script, or when editorial QC fails. Never use it to change facts.
---

# Human Editorial Director

The narration should sound like a person who has read the report and is telling a friend what really happened. The enemy is AI prose: even sentence lengths, textbook openers, stock lines, and explaining what the picture already shows.

Useful reference styles (YouTube explainers):
- cold, fast and typographic;
- precise and honest reconstruction;
- calm and clean.

Pick the one that fits your channel.

**Facts are fixed.** This skill changes how a thing is said, never what is claimed.
- Every new number, comparison or causal word ("because", "so", "caused") must already be in your fact-check sources, claim ledger or research notes.
- If it isn't, add it there and get it approved first.
- Quotes in "..." stay verbatim.

**Scope.** Apply it to new scripts. To compare against older, published scripts, run `editorial_qc.py` on them read-only. Don't rewrite what is already published.

## What is in this skill

| File | Role |
|---|---|
| `SKILL.md` | the editorial rules (this file) |
| `scripts/editorial_qc.py` | read-only QC: rhythm, AI-isms, hook / interrupts / loops, TTS readiness, show-don't-tell, cut breaths |
| `scripts/voice_tags.py` | `⏸ {slow} {fast}` → `segments()` (clips, pauses, speed) / `strip()` / `assert_clean()` |
| `scripts/cut_snap.py` | `clip_times()`, `snap_cuts()` (sentence gap → comma → word break), `at_break()` |
| `package.json` | avoid-ai-writing-detector (MIT), optional: `npm install` in this folder; WARN-only signal |
| `docs/SCRIPT_FORMAT.md`, `docs/WORK_FORMAT.md` | what the QC reads |

Python 3.10+, standard library only. Node.js 18+ is needed only for the optional detector.

## When to run it

Run it after the facts are verified and before TTS. Run it again whenever the script changes.

1. Read the narration aloud in your head, in a flat TTS voice. Mark every place you run out of breath and every line the picture already says.
2. Edit the narration with the rules below.
3. Run `python scripts/editorial_qc.py --script path/to/script.md`. This is text-only. Rhythm, AI-isms, hook, interrupts and TTS readiness can all be fixed here.
4. After your build has timed the voice and planned the shots, run it again with `--work path/to/build`. This adds show-don't-tell and cut alignment.
5. Show the producer before and after for every changed row. Record the changed rows in the version notes.

## 1. Rhythm: punch lines against breathing lines

- **Mix:**
  - about 70 % mid sentences (8-20 words);
  - 15-25 % punch lines (≤ 5 words);
  - 5-10 % breathing lines (≤ 28 words, one idea, commas for breath).

  Never write three similar-length sentences in a row.
- **Punch lines land facts.** Put the punch after a long line, not before it: "The crew is never told." "The data existed."
- **Openers:** don't let "The" open more than 1 in 5 sentences. Start with the actor, a time, a number, "But", or the object itself.
- **Gate:** burstiness (stdev / mean sentence length) ≥ 0.55, flat 5-sentence windows ≤ 10 %.

## 2. Hook, loops, pattern interrupts

- **Hook:** the first 30 s need a paradox or a question, and a concrete number. The worst moment goes first. "Four bolts. Never fitted." beats a date line.
- **Loops:** open at least one loop in the cold open: a question, or a detail that makes no sense yet. Pay it off by name later. A loop that is never paid off trains viewers to leave.
- **Interrupts:** at least every 45 s of speech. An interrupt is one of these:
  - a question;
  - a turn ("But", "Yet", "Instead");
  - a paradox or irony ("the same pump", "never", "only");
  - a reveal;
  - a deliberate pause (⏸) after a heavy line.
- Chapter openers are plot beats, not encyclopedia entries:
  - Bad: "Every wire in the switchboard carries a small printed sleeve."
  - Good: "Somewhere in the switchboard, one wire is wearing its label in the wrong place."

## 3. Show, don't tell

The 3D, the graphics and the kinetic text carry the numbers. The voice carries the meaning.

- If a graphic shows a list, don't read the list. Name the one item that matters, or say why the list matters.
- If a graphic shows dimensions, say what they mean: "two hundred feet of water on each side", not "1,100 feet apart, 700 feet wide".
- Echo at most **one** number from the on-screen text per row. That is the reinforcement beat.
- Never describe what the picture plainly shows ("the ship moves toward the bridge"). Say what the viewer can't see: intent, time pressure, what someone knew or didn't know.

## 4. Banned and capped

**Banned outside quotes.** The full list is `BANNED` in `scripts/editorial_qc.py`; extend it for your channel. It includes:
- "This is the story of"
- "To understand X, we have to…"
- "put it this way"
- "To this day"
- "It's worth noting"
- "plays a crucial role"
- "a stark reminder"
- "a testament to"
- "tragically"
- "sent shockwaves"
- "little did they know"
- "in the end"
- "the rest is history"
- "what happened next"
- "nothing would ever be the same"
- "made the difference"
- "The question the report leaves…"

**Capped at 1 per script:**
- a triad closer ("X, Y, and Z." ending a section);
- "Not X, (and) not Y".

## 5. Restrained irony

Documentary irony points at systems, never at victims or survivors.
- Use it at most once per chapter, and only when the fact itself is ironic.
- Examples:
  - "The paperwork existed. It just wasn't for this pump."
  - "The bridge was clear of traffic forty-eight seconds early. The road crew is never told."
- Never:
  - jokes about death;
  - sarcasm about named people;
  - adjectives that tell the viewer how to feel ("shocking", "horrifying").

## 6. Voice direction for TTS without SSML

Many neural TTS engines (Kokoro-82M, for example) have no SSML. So direction is written as tags inside the narration line. `scripts/voice_tags.py` turns them into timing and speed, and strips them before TTS and before the ASR/WER check, so they are never spoken or scored.

| Tag | Effect | Use |
|---|---|---|
| `⏸` (or `{pause}`) | +0.6 s silence after the sentence it follows; `⏸⏸` = 1.2 s | after a punch line, before a reveal, at a turn |
| `{slow}` | what follows, up to the next ⏸ or the end of the row, at speed ×0.94 | memorial lines, the heaviest fact of a chapter |
| `{fast}` | what follows, up to the next ⏸ or the end of the row, at speed ×1.08 | countdowns, rapid sequences |

**Short punch lines:**
- A sentence of ≤ 3 words is never synthesized on its own, because Whisper mishears tiny clips ("In port." came back as "Import"). `VT.segments()` joins it to its neighbour in the same pause/speed run.
- To give a punch line its own beat, put ⏸ before it, not around it.
- **Emphasis:** the engine can't stress a word, so isolate it instead: "This pump had done this before. ⏸ The day before. In port."

**Ear rules (gated):**
- no parentheses or semicolons;
- ≤ 2 number groups per sentence;
- ≤ 16 words without a comma;
- no clock times in back-to-back rows (write one as "Two seconds later");
- write numbers the way they should be heard.

### Build integration

1. **Script parser:** keep the tags in each row's text. Subtitles, translations and any verbatim check use `VT.strip(row)`.
2. **TTS:**
   - Build one clip per `seg in VT.segments(row)`.
   - Synthesize `seg["text"]` at `base_speed * seg["speed_factor"]`.
   - Add `seg["pause"]` seconds of silence after it.
   - Call `VT.assert_clean()` inside your TTS wrapper as a safety net.
3. **ASR / WER check:** run Whisper with `word_timestamps=True`. Strip tags in the normaliser. Keep each word as `(start, end, word)`, offset to the clip's start on the timeline.
4. **Timing:**
   - `CS.clip_times(row_t0, [{"dur": d, "pause": seg["pause"]} ...], gap=SENT_GAP)` gives the row's spoken spans.
   - Write all words to `work/words.json` (see `docs/WORK_FORMAT.md`).
5. **Shot plan:**
   - After computing the cuts inside a multi-shot row, call `CS.snap_cuts(raw_cuts, spans, lo=row_t0, hi=row_end, words=row_words)`.
   - Use the returned cuts and log the report.
   - On real narration, this took cuts through a word from 7 → 0 and from 27 → 0 in two 12-minute films. Shots stayed ≥ 1.85 s, and the largest move was 1.48 s.
6. **Kinetic text:** start it at the snapped cut, which is the start of the sentence it echoes.

## 7. Picture timing

- **Cuts:** a cut inside a row lands in a breath, never through a word. Preference order:
  1. a sentence gap or ⏸ (moved ≤ 1.5 s, 0.15 s before the next voice);
  2. a comma or breath between words (≤ 1.0 s);
  3. a word boundary (≤ 0.6 s).

  `cut_snap.snap_cuts()` does this. Write sentences short enough that level 1 usually wins.
- **Kinetic text:** appears with the first word of the sentence it echoes.
- **Silences:** a ⏸ of 1.2 s or more carries picture motion or an ambience change, never a frozen frame.
- **Gate:** cuts not at a break ≤ 5 % of all cuts. The check uses `words.json`. Without it, it falls back to counting mid-sentence cuts.

## Before → after (aviation / maritime accident explainers)

**Cold open.** Stock opener plus a triad, and no question.
> Before: "Not on this flight, and not on any flight before it. This is the story of a missing piece of paper, a factory under pressure, and the fourteen minutes that followed."
> After: "Not on this flight. Not on any flight before it. ⏸ So how does a brand-new airliner leave the factory with nothing bolting a door shut? The answer is a piece of paper. One that was never written."

The new version opens a loop that is paid off later, when the removal record appears.

**Reading the graphic aloud.** The bridge graphic already shows the dimensions.
> Before: "Ships pass between two main piers, seventeen and eighteen, eleven hundred feet apart. The channel itself is seven hundred feet wide. So from the edge of the channel to each pier there are only two hundred feet."
> After: "Ships pass through one gap. On paper, it's generous. ⏸ But the channel fills most of it, and that leaves two hundred feet of water on each side."

**Irony read like a footnote.**
> Before: "Their fuel was coming from a flushing pump, a pump meant for cleaning fuel lines. … The day before, in port, the same pump had caused a blackout."
> After: "This time it's the generators. Their fuel comes from a pump meant for cleaning fuel lines. ⏸ This pump had done this before. {slow} The day before. In port."

**A 38-word sentence with a parenthesis the TTS reads flat.**
> Before: "For Black Hawks like this one, the Army calculated that small allowed errors (the instrument, where the air is measured, the temperature) could add up to more than a hundred feet, with every part still within its specifications."
> After: "The Army did the math. The instrument, where the air is measured, the temperature: each could be slightly off and still within spec. ⏸ Together, more than a hundred feet. On a route with seventy-five feet of margin, that's all of it."

## QC reference

`scripts/editorial_qc.py` is read-only. It prints PASS / WARN / FAIL and exits with code 1 on any FAIL.

| Check | Gate |
|---|---|
| Burstiness | ≥ 0.55 |
| Flat 5-sentence windows | ≤ 10 % |
| Punch lines | 12-25 % |
| Long lines (≥ 25 words) | ≤ 10 % |
| Longest sentence | ≤ 32 words |
| Opener variety | WARN if one word opens > 18 % of sentences |
| Banned phrases | 0 |
| Capped structures | ≤ 1 each |
| avoid-ai-writing-detector | ≤ 2 findings (WARN only) |
| Hook in the first 30 s | required |
| Interrupt gap | ≤ 45 s |
| Loop paid off | WARN if not |
| TTS readiness | 0 issues |
| Show-don't-tell | WARN |
| Cuts not at a break | ≤ 5 % |

The thresholds (`TH` in the script) were hand-set on three English long-form documentary scripts. Recalibrate them against your own audience-retention curves.

Tool credits (MIT):
- burstiness formula after scrapertweeter3-prog/ai-text-detector;
- TTS readiness rules after utillayer/youtube-agent-skill `scriptcheck.py`;
- detector conorbronsdon/avoid-ai-writing (npm `avoid-ai-writing-detector`).
