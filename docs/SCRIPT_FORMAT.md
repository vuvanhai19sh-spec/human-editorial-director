# Script format

`editorial_qc.py` reads a UTF-8 Markdown or text file. Each narration **row** is one line. A row can hold several sentences.

## Plain (`--format plain`)

Every non-empty line is a narration row, except:

- headings (`#`);
- list items (`- `, `*`);
- tables (`|`);
- quotes (`> `);
- HTML comments.

`## ` headings are sections. The first section counts as the cold open for the loop check.

```markdown
## Cold open
Two hundred and forty passengers were asleep below a door that had already failed twice. ⏸
Nobody on board knew. So why did it sail?
```

## Bilingual (`--format bilingual`)

A narration row is the line directly above a `> ` translation line. Every other line is ignored. This lets one file carry the script and its subtitles.

```markdown
Nobody on board knew. So why did it sail?
> Không ai trên tàu biết. Vậy tại sao nó vẫn rời bến?
```

`--format auto` (the default) picks bilingual when the file has any `> ` line, and plain otherwise.

## Inside a row

| Mark | Meaning |
|---|---|
| `⏸` / `{pause}` | 0.6 s pause after the sentence. Not a word. |
| `{slow}` / `{fast}` | speed ×0.94 / ×1.08 until the next ⏸ or the end of the row. Not words. |
| `` `[C12]`  `` | inline claim / source tag in backticks. Removed before checks. |
| `"..."` | a verbatim quote. It is exempt from the banned-phrase and TTS-readiness rules. |
| `★ ` / `✚ ` / `✎ ` at the start | version marks. Removed. |

These sections are skipped:

- any `## ` section whose title contains `Open points`, `New claims`, `QC ` or `Notes`;
- any other title you add to `SKIP_SECTIONS`.
