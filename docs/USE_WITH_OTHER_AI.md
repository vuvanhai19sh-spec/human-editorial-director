# Using it with other AI products

| Product | How |
|---|---|
| **Claude Code** | `git clone <repo> .claude/skills/human-editorial-director`, or `~/.claude/skills/...` for every project. Loaded automatically. |
| **Claude.ai / Claude desktop** (Skills) | Download `human-editorial-director.zip` from the Releases page, then upload it in Settings → Capabilities → Skills. |
| **Claude Projects** | Paste [`PROMPT.md`](../PROMPT.md) into the project instructions. Add the three `scripts/*.py` files as project knowledge. |
| **ChatGPT** (Custom GPT or Project) | Paste [`PROMPT.md`](../PROMPT.md) into Instructions. Upload `scripts/*.py` as Knowledge and turn on Code Interpreter. Then ask it to "run editorial_qc.py on my script". |
| **Gemini** (Gems) | Paste [`PROMPT.md`](../PROMPT.md) into the Gem's instructions. Upload the scripts as files. |
| **OpenAI Codex, Cursor, Windsurf, Aider, Zed, Gemini CLI, GitHub Copilot** | Clone the repo into your project (or add it as a git submodule). They read [`AGENTS.md`](../AGENTS.md). Copies are kept for tools that look elsewhere: `.github/copilot-instructions.md`, `.cursor/rules/`, `GEMINI.md`, `CLAUDE.md`. |
| **Any pipeline / CI** | `python scripts/editorial_qc.py --script <file>` exits 1 on FAIL. `--json report.json` writes a machine-readable report. |
| **Local LLMs** (Ollama, LM Studio, Open WebUI) | Use [`PROMPT.md`](../PROMPT.md) as the system prompt. Run the QC yourself after each draft. |

## Add it to an existing project as a submodule

```bash
git submodule add <repo-url> .claude/skills/human-editorial-director
```

This keeps the rules in one place. Run `git submodule update --remote` to pull new versions.

## Private repo access

While the repo is private, every person or AI tool that clones it needs one of these:
- an invitation (Settings → Collaborators);
- membership in the organization that owns it.

Chat products (ChatGPT, Gemini, Claude.ai) never need repo access. You upload the files or paste the prompt yourself.
