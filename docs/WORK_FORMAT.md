# `--work` folder format

The text-only checks need just the script. Three more checks need data from your build:

- real speech timing;
- show-don't-tell;
- cut alignment.

For those, pass `--work DIR` with these files. Times are in seconds on the final timeline.

## `timing.json` (required)

```json
{
  "total_sec": 742.3,
  "items": [
    {"kind": "say", "cut": 0.0},
    {"kind": "gap", "cut": 6.4},
    {"kind": "say", "cut": 7.1}
  ],
  "scenes": [
    {"sentences": [{"start": 0.15, "end": 2.9}, {"start": 3.05, "end": 6.2}]}
  ]
}
```

- **`items`:** the timeline in order. Each `kind: "say"` item is one narration row, in script order, and the count must match the script's rows. `cut` is when the item starts. Other kinds (cards, music beats) only mark where the previous row ends.
- **`scenes[].sentences[]`:** the spoken span of every TTS clip. `cut_snap.clip_times()` produces these.

## `shot_plan.json` (required)

```json
{"shots": [
  {"t0": 0.0, "t1": 4.2, "kind": "3d", "overlay": {"text": "1,100 ft"}, "lines": []},
  {"t0": 4.2, "t1": 9.0, "kind": "graphic", "lines": ["Pump A", "Pump B", "Pump C"]}
]}
```

- `kind` values listed in `GFX_KINDS` (default `graphic`, `data`) count as a data graphic on screen.
- `overlay` and `lines` hold on-screen text. The show-don't-tell check compares the narration against them.
- Every `t0` except the first is a picture cut.

## `words.json` (optional, recommended)

```json
[[0.15, 0.42, "Two"], [0.44, 0.80, "hundred"], [0.82, 1.10, "and"]]
```

Whisper word timestamps, shifted to the timeline clock. Collect them in your ASR/WER pass with `word_timestamps=True`.

- **With this file:** the cut check knows commas and word boundaries. It fails only cuts that go *through* a word.
- **Without it:** every cut inside a sentence counts against the 5 % gate.
