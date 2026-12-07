# human-editorial-director

A Claude Code skill and a small Python toolkit for documentary voice-over scripts. It edits a fact-checked narration into a human voice before TTS, then **measures** the result:
- rhythm;
- AI-isms;
- hook and pattern interrupts;
- TTS readiness;
- show-don't-tell;
- whether picture cuts land in a breath.

It was built for English long-form explainer videos voiced by a neural TTS without SSML (Kokoro-82M), with Whisper as the ASR check. The rules are engine-agnostic.

> **Tiếng Việt:** xem [phần hướng dẫn tiếng Việt](#hướng-dẫn-tiếng-việt) ở cuối trang.

## What you get

| Part | What it does |
|---|---|
| [`SKILL.md`](SKILL.md) | The editorial rules Claude follows when it writes or rewrites a narration, with before → after examples |
| [`scripts/editorial_qc.py`](scripts/editorial_qc.py) | Read-only QC. Prints PASS / WARN / FAIL and exits 1 on any FAIL, so it can gate a pipeline |
| [`scripts/voice_tags.py`](scripts/voice_tags.py) | Voice direction for TTS without SSML: `⏸` pause, `{slow}`, `{fast}` → per-clip text, pause and speed. Strips the tags so they are never spoken or scored |
| [`scripts/cut_snap.py`](scripts/cut_snap.py) | Moves picture cuts out of words into breaths: sentence gap first, then comma, then word boundary. Shots keep a minimum length |

It needs Python 3.10+ and only the standard library. Node.js 18+ is needed only for the optional [avoid-ai-writing-detector](https://www.npmjs.com/package/avoid-ai-writing-detector) signal.

## Install

### As a Claude Code skill (per project)

```bash
git clone <this-repo-url> .claude/skills/human-editorial-director
cd .claude/skills/human-editorial-director && npm install   # optional detector
```

For every project instead, clone it into `~/.claude/skills/human-editorial-director`. Claude Code picks the skill up automatically. Ask it to "humanize / tighten / pace this narration", or invoke `/human-editorial-director`.

### As a plain toolkit

```bash
git clone <this-repo-url> human-editorial-director
python human-editorial-director/scripts/editorial_qc.py --script my_script.md --no-node
```

### Other AI products (ChatGPT, Gemini, Cursor, Codex, Copilot, ...)

- **Chat AIs:** paste [`PROMPT.md`](PROMPT.md) into the custom instructions. For the measured QC, also upload `scripts/*.py`.
- **Coding agents:** they read [`AGENTS.md`](AGENTS.md).
- **Claude.ai Skills:** upload `human-editorial-director.zip` from [Releases](../../releases).

[docs/USE_WITH_OTHER_AI.md](docs/USE_WITH_OTHER_AI.md) has the step-by-step for each product.

## Quick start

```bash
python scripts/editorial_qc.py --script examples/before.md --no-node   # 6 FAIL: stock lines, flat rhythm, no hook...
python scripts/editorial_qc.py --script examples/after.md  --no-node   # EDITORIAL PASS
python tests/test_all.py                                               # or: python -m pytest tests
```

Options:
- `--work DIR`: add the timing-based checks (docs/WORK_FORMAT.md);
- `--json report.json`: save the report;
- `--format plain|bilingual`: force the script format (docs/SCRIPT_FORMAT.md).

## Use it in a TTS / edit pipeline

```python
import sys; sys.path.insert(0, ".claude/skills/human-editorial-director/scripts")
import voice_tags as VT, cut_snap as CS

for seg in VT.segments(row_text):            # one clip per sentence; <= 3-word sentences joined (Whisper mishears tiny clips)
    wav = tts(VT.assert_clean(seg["text"]), speed=base_speed * seg["speed_factor"])
    silence_after = seg["pause"]              # ⏸ = 0.6 s
subtitle_text = VT.strip(row_text)            # never show tags in SRT / translations

spans, row_end = CS.clip_times(row_t0, [{"dur": d, "pause": s["pause"]} for d, s in zip(durs, segs)], gap=0.15)
cuts, report = CS.snap_cuts(raw_cuts, spans, lo=row_t0, hi=row_end, words=whisper_words)   # [(start, end, word)]
```

The full recipe is in [SKILL.md → Build integration](SKILL.md#build-integration).

## Gates

| Check | Gate |
|---|---|
| Burstiness | ≥ 0.55 |
| Flat 5-sentence windows | ≤ 10 % |
| Punch lines (≤ 5 words) | 12–25 % |
| Long lines (≥ 25 words) | ≤ 10 % |
| Longest sentence | ≤ 32 words |
| Banned stock phrases | 0 |
| Capped structures | ≤ 1 each |
| Hook in the first 30 s | question or paradox, plus a number |
| Interrupt gap | ≤ 45 s |
| TTS readiness | no `()` or `;`, ≤ 2 number groups, ≤ 16 words per breath |
| Cuts not at a break | ≤ 5 % |

Some checks only WARN and never block:
- opener variety;
- whether the cold-open loop is paid off;
- show-don't-tell;
- the Node detector.

The thresholds (`TH` in `editorial_qc.py`) were hand-set on three scripts. Calibrate them on your own retention data. Extend `BANNED` with your channel's tics.

## Limits

- **English only.** The sentence, number-word and stock-phrase rules are English. Translations in bilingual scripts are ignored.
- **Style, not truth.** The QC checks style, not facts. Keep a separate fact-check step. The skill forbids changing claims.
- **Not a detector bypass.** The aim is narration people want to listen to, not dodging AI detectors.

## Credits

The project is MIT licensed (see [LICENSE](LICENSE)). It builds on ideas from these MIT projects:
- burstiness formula after [scrapertweeter3-prog/ai-text-detector](https://github.com/scrapertweeter3-prog/ai-text-detector);
- TTS-readiness rules after [utillayer/youtube-agent-skill](https://github.com/utillayer/youtube-agent-skill) `scriptcheck.py`;
- optional detector [conorbronsdon/avoid-ai-writing](https://github.com/conorbronsdon/avoid-ai-writing) (npm `avoid-ai-writing-detector`), installed by `npm install` and not vendored.

---

## Hướng dẫn tiếng Việt

Đây là bộ biên tập lời dẫn phim tài liệu (tiếng Anh). Nó gồm:
- **skill cho Claude Code** để viết lại lời dẫn cho giống giọng người kể;
- **bộ QC chỉ đọc** để chấm điểm kịch bản trước khi đưa vào TTS.

**Cài làm skill cho Claude Code** (trong thư mục dự án):

```bash
git clone <url-repo> .claude/skills/human-editorial-director
cd .claude/skills/human-editorial-director && npm install   # tuỳ chọn, cần Node.js 18+
```

Sau đó nhờ Claude "humanize / biên tập lại lời dẫn này". Skill tự áp các luật trong `SKILL.md`:
- nhịp câu ngắn xen câu dài;
- hook ở 30 s đầu;
- ngắt nhịp ít nhất mỗi 45 s;
- không đọc lại những gì hình đã hiện;
- cấm các câu sáo;
- thẻ giọng `⏸ {slow} {fast}`.

**Dùng với AI khác:**
- ChatGPT, Gemini, Claude Projects: dán `PROMPT.md` vào phần hướng dẫn.
- Cursor, Codex, Copilot: các công cụ này tự đọc `AGENTS.md`.
- Claude.ai: tải file zip ở mục Releases rồi upload vào Skills.

Chi tiết từng sản phẩm xem `docs/USE_WITH_OTHER_AI.md`.

**Chấm một kịch bản:**

```bash
python scripts/editorial_qc.py --script kich_ban.md --no-node
```

Lệnh trả mã lỗi 1 nếu có mục FAIL, nên có thể gắn vào pipeline làm cổng chặn. Thêm `--work` để chấm thêm điểm cắt hình và show-don't-tell. Cấu trúc file cho `--work` xem trong `docs/WORK_FORMAT.md`.

**Định dạng kịch bản:**
- mỗi dòng là một câu dẫn (`--format plain`);
- hoặc dòng tiếng Anh nằm ngay trên dòng dịch `> ` (`--format bilingual`).

Xem `docs/SCRIPT_FORMAT.md`.

**Lưu ý:**
- Skill chỉ đổi *cách nói*, không đổi dữ kiện. Kiểm chứng dữ kiện là bước riêng.
- Các ngưỡng chấm đặt tay. Hãy chỉnh `TH` theo dữ liệu giữ chân người xem (retention) của kênh bạn.
