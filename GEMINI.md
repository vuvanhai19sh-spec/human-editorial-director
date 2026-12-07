# AGENTS.md

Instructions for AI coding agents that read `AGENTS.md`, such as OpenAI Codex, Cursor, GitHub Copilot, Gemini CLI, Windsurf, Aider and Zed.

When the user asks you to write, rewrite, "humanize", tighten or pace a documentary or voice-over narration script:

1. Read [`SKILL.md`](SKILL.md) and follow its rules. Never change facts, numbers or quotes. Change only how things are said.
2. Check your draft:
   ```bash
   python scripts/editorial_qc.py --script <script.md> --no-node
   ```
   Fix every FAIL and re-run until it prints `EDITORIAL PASS`. WARN results are advisory.
3. Show the user before → after for every changed line.

The voice tags `⏸`, `{slow}` and `{fast}` are directions for the TTS step, not words. `scripts/voice_tags.py` explains them.

## Development

- `python tests/test_all.py` must pass before a commit.
- Use only the Python standard library. Node.js is used only for the optional `npm install` detector.
- Gates live in `TH` and `BANNED` in `scripts/editorial_qc.py`. If you change one, update the tables in `SKILL.md` and `README.md` too.
