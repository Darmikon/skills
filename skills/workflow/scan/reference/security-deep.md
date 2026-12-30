# scan security deep · all-deep

What `deep` and `all-deep` add to [security.md](security.md): Cloudflare's `security-audit` skill as a second, independent reader. Read this file only when the user wrote one of the two. The scan itself runs as `security.md` says; this file says what to start next to it and how to join the results.

## 1. The skill

`<audit>` is the first of these folders that has `diff-review/build-packet.cjs`: `<skills folder>/security-audit`, `~/.claude/skills/security-audit`, `~/.agents/skills/security-audit`. When none has it, ask before anything else and wait:

> The second reader is not installed: `security-audit` from Cloudflare (free; the scan takes about twice the time and tokens with it). Install it?

- Yes: `npx -y skills add cloudflare/security-audit-skill --skill security-audit -g -a claude-code -y`, then look for the folder again.
- No, or nobody to ask: scan without it, say so on the page, and do not ask again in this conversation.

## 2. `deep`: the branch's changes

One extra agent, the review of one change. Never start the rest of that skill here. With a folder named, say in one line that `deep` reads only a branch's changes and that `all-deep <folder>` reads a folder, and scan without it. With no branch changes, ask the question of the `scan` skill for that case first.

1. From the project root, before the tools, so it works while they run. `<base>` is the scan's base:

   ```bash
   OUT=$(mktemp -d "${TMPDIR:-/tmp}/scan-security-audit-XXXXXX"); echo "$OUT"
   node "<audit>/diff-review/build-packet.cjs" --repo . --base <base> --head WORKTREE --out "$OUT/review-packet.md" --meta "$OUT/review-meta.json"
   ```

   Exit code 10: nothing in the change to review, skip the rest. Exit code 2: it did not run; say why on the page and go on.
2. Start one subagent in the background: "Read `<OUT>/review-packet.md` in full and follow it as your whole task; the checkout is `<project root>`. Only read and search files: no writes, no network, no other skills, no subagents. Your final reply is only the JSON object it asks for." Do your own reading without waiting for it, and do not tell it what you found.
3. Write its reply unchanged to `<OUT>/review-output.txt` and check it:

   ```bash
   node "<audit>/diff-review/gate.cjs" --input "$OUT/review-output.txt" --meta "$OUT/review-meta.json" --repo . --fail-on never --json "$OUT/review-result.json"
   ```

   Exit code 2: the reply is unusable, so it did not run, which is not "nothing found". Exit code 4: it saw only part of the change; name the files from `not_reviewed` and `coverage` on the page.
4. Join the results (section 4), then delete `$OUT`: the packet holds the whole change, a leaked key included.

## 3. `all-deep`: the whole project

That skill's full audit: from a handful of agents to hundreds, and real money. It never starts without a yes to the price given in this conversation.

1. The estimate, which starts no agent: `node "<audit>/advise.cjs" --repo .`, with `--scope <folder>` when a folder was named. Exit code 11: the project tracks links to other places; show the list, ask whether to follow or skip them, and run again with the flag it names.
2. Show the price and stop:

   > The full audit reads the whole project with about <agents> agents, about <hours>. By Cloudflare's own measurements that is about $<units × 0.3> to $<units × 0.55> (<units> parts); on a subscription it comes out of your limits.
   > 1. Run it.
   > 2. Only `/scan security all`: this skill alone, without the audit.

   Nobody to ask: take 2 and say so. The yes covers the agents named; ask again before going more than a quarter over. Pass on `advise.cjs`'s warning about a container when the code is not the user's own. Its other questions (a second pass, a threat model file) are not asked: the answer is no unless the user raises them.
3. Run `/scan security all` as usual, and the audit next to it: follow `Quick start`, `Steps` and `In an agent session` of `<audit>/UNIT-REVIEW.md` for the steps `advise.cjs` listed, with these fixed:
   - `OUT` is a new `mktemp -d "${TMPDIR:-/tmp}/scan-security-audit-XXXXXX"`; nothing is written into the project.
   - Subagents of type `general-purpose`, the session's model, effort `medium`, in groups of four.
   - Steps that use the network (the dependency check sends the names and versions of public packages, dependency sources are downloads) each need their own yes; without it they are skipped and named on the page.
   - Never the six-phase audit, and never run the project's code for it.
4. Join the results from `$OUT/final.json` and `$OUT/FINAL-REPORT.md` (section 4). Its gaps go on the page. Keep `$OUT`, since it was paid for: give the path of `FINAL-REPORT.md` in the chat, and say that it lists open holes, does not belong in the repository, and that the system clears the temp folder.

## 4. Joining the results

- A finding of the second reader is a claim, not a fact: judge it as section 6 of `security.md` says. After `all-deep`, whose findings had a second check already, open the code yourself for every `Critical` and `High` and take the checker's verdict for the rest.
- One cause found by both is one card with both sources (`reading`, `security-audit`); keep the more precise place. Its severity stands unless the code shows otherwise.
- Refuted by its own checker: likely false alarms, with the reason. A weakness that needs another hole to matter ("primitive"): one folded `lines` section, "Harmless alone".
- The findings file gets `second_reader`: `"ran"` or `"not run"`. The page's `facts` say the same, and why when it did not.
