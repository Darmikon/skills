---
name: pr-screenshots
description: Put "before / after" screenshots into a GitHub pull request description as hosted images. Use when the user asks to attach screenshots or before/after pictures to a pull request ("attach screenshots to the PR", "add before/after pictures", "приложи скриншоты к пул-реквесту"), when the user asks to meet a ticket's screenshot criterion, or types /pr-screenshots. Takes the pictures from ~/Desktop/TICKET-screenshots/ (TICKET is the ticket key from the branch name), which pr-screenshot-maker fills while the change is checked; when that folder is empty, works out from the ticket what to show and takes "after" pictures itself. Builds labelled side-by-side sheets, uploads them through the pull request page in the user's Chrome (the gh CLI cannot upload an image) and writes the links into the description with gh pr edit. Edits a pull request only when the user asked for the pictures.
---

# Screenshots in a GitHub pull request

`gh` has no command that uploads a picture. GitHub hosts a picture only when it is dropped into a comment or description box on the site. So the pictures go in through the browser, and only the resulting links are written with `gh`.

The result: the pull request description has a `## Screenshots` section of its own, between two marker lines, with one wide picture per screen, "before" on the left and "after" on the right, each under a one-line caption. Nothing else in the description changes.

## Before you start

Check all of these before building anything. One fails → stop and say which.

- Editing a pull request's text is a write other people see. Do it only when the user asked for the pictures in this conversation.
- `gh auth status --hostname github.com`. Not signed in → say so and stop.
- `gh pr view --json number,url,state,body`. No pull request → stop and say so; `pr` opens one. The user named a pull request (a number or a URL) whose number is not this one → stop and ask them to check out that pull request's branch. Go on only when `state` is `OPEN`: a merged or closed pull request is never edited.
- Chrome: load the Chrome tools in one call (`tabs_context_mcp`, `tabs_create_mcp`, `navigate`, `find`, `file_upload`, `javascript_tool`, `tabs_close_mcp`, `computer`) and call `tabs_context_mcp`. No answer → Chrome is not connected; say so and stop.
- Pillow: `python3 -E '<skill-dir>/scripts/make_sheet.py' -h >/dev/null`, where `<skill-dir>` is this skill's base directory, the folder this SKILL.md is in, given when the skill loads, written out as a literal path. Fails → stop and pass on the line it printed: `brew install pillow` for Homebrew's Python, else (Apple's `/usr/bin/python3` and others) `python3 -m pip install --user pillow`.
- Install nothing yourself: not Pillow, not any picture tool (no `npx playwright install`, no `npm i`).
- A `user-attachments` link of a private repository is visible only to people who can see the repository. That is fine for a pull request; say so if the user means to share the pictures elsewhere.

## 1. The picture folder

1. Find the folder:

   ```bash
   BRANCH=$(git symbolic-ref --quiet --short HEAD)
   KEY=$(printf '%s\n' "$BRANCH" | tr '/' '\n' | sed -nE 's/^([A-Za-z]+-[0-9]+)($|_.*|-[A-Za-z].*)/\1/p' | head -1 | tr '[:upper:]' '[:lower:]')
   [ -n "$KEY" ] || KEY=$(printf '%s' "$BRANCH" | tr '/=' '--')
   SHOTS="$HOME/Desktop/$KEY-screenshots"
   REMOTE=$(git config "branch.$BRANCH.remote" 2>/dev/null)
   [ -n "$REMOTE" ] && [ "$REMOTE" != . ] || REMOTE=$(git remote | awk 'NR == 1 { r = $0 } END { if (NR == 1) print r }')
   [ -n "$REMOTE" ] || REMOTE=origin
   REPO=$(git remote get-url "$REMOTE" 2>/dev/null | sed -E 's#/+$##; s#\.git$##; s#^.*[/:]##')
   [ -n "$REPO" ] || REPO=$(basename "$(git rev-parse --show-toplevel)")
   WHERE="$REPO:$BRANCH"
   DEFAULT=$(git symbolic-ref -q --short "refs/remotes/$REMOTE/HEAD" || for b in main master develop; do git rev-parse -q --verify "refs/remotes/$REMOTE/$b" >/dev/null && echo "$REMOTE/$b" && break; done)
   DEFAULT=${DEFAULT#"$REMOTE/"}
   case "$BRANCH" in ""|"${DEFAULT:-main}"|"${DEFAULT:-master}") echo "STOP: detached HEAD or the default branch" ;; *) ls "${SHOTS:?}" 2>/dev/null; cat "${SHOTS:?}/shots.md" 2>/dev/null ;; esac
   echo "SHOTS=$SHOTS"
   echo "WHERE=$WHERE"
   ```

   The key is a ticket key at the start of a branch-name part (`feature/ABC-123-paywall` → `abc-123`); with none, the whole branch name with `/` and `=` turned into `-`. The remote is the branch's own (`git config branch.<branch>.remote`), else the only remote, else `origin`. The default branch is that remote's `HEAD`, else the first of its `main`, `master`, `develop` that exists (none → `main` and `master` count as default). `WHERE` is `<repo>:<branch>`, where `<repo>` is the repository's name alone from the remote's URL (no owner, so pushing the branch to a fork changes nothing), or the project folder's name when there is none. It prints `STOP` → stop: a pull request needs a branch.

   Every Bash call starts fresh: `$SHOTS` and any other value set in one call is gone in the next. In a later command, paste the printed path as a literal, or put this snippet at the top of that command. Write every path under the folder as `"${SHOTS:?}/…"`, so an empty value stops the command instead of reaching `/`. The Read and Write tools take the printed absolute path. The folder is outside the project on purpose: never copy pictures into the project, commit them or add the folder to `.gitignore`.
2. Check that the pictures show the pull request: no change to a tracked file, and the pull request's last commit checked out.

   ```bash
   [ -z "$(git status --porcelain --untracked-files=no)" ] && [ "$(git rev-parse HEAD)" = "$(gh pr view --json headRefOid -q .headRefOid 2>/dev/null)" ] && echo "pictures show the pull request" || echo "local changes not in the pull request"
   ```

   `local changes not in the pull request` → go on, and say plainly in the description ("Taken from local changes not yet in this pull request.") and in the report. Never push or commit for this.
3. What is in the folder: `NN-<screen>-before.png` and `NN-<screen>-after.png` pairs, an `after` may stand alone, and `shots.md` with one line per number: `NN | caption | how to get there | repo:branch | snapshot`, the `WHERE` the picture was taken in and the code the `after` shows. One folder per ticket may hold pictures from another branch or repository of the same ticket, and pictures of the user's own. Use only the lines whose fourth column is the printed `WHERE`. Everything else is the user's or another branch's: lines with another fourth column, lines with none (made by hand) and pictures with no `shots.md` line are never used and never deleted; name them in the report.
4. A number of this `WHERE` with an `after`: has the code changed under it since? With the line's fifth column as `<snapshot>`:

   ```bash
   S=$(git rev-parse -q --verify '<snapshot>^{tree}') && git diff --name-only "$S" HEAD || echo "SNAPSHOT MISSING"
   ```

   The screen uses a listed file (the files that draw it and the shared ones it shows; unsure → it does), it prints `SNAPSHOT MISSING`, or the line has no fifth column → the `after` is stale. A stale `after`, or a `before` with no `after`: take the `after` now, the way its `shots.md` line says ("how to get there"), by "Taking a picture" below. Cannot → leave that number out and say so in the description.

No folder, or none of this `WHERE`'s numbers has an `-after.png` → step 2. Otherwise → step 3.

## 2. No pictures: take them

1. Read the ticket with whatever is connected: the Atlassian MCP, `gh issue view`, a Linear tool. Nothing connected or no ticket key → use the pull request description. Read what the pull request changes: `gh pr diff --name-only`, and the changed UI files.
2. Decide which screens show the change and under which conditions (theme, signed in or out, a flag, a window size). Do not ask; the user looks at the result. No screen shows the change → say so and stop.
3. Take an `after` of each screen by "Taking a picture" below.

There is no "before" now: the old code is gone from the working copy. Never fake one.

## Taking a picture (steps 1 and 2)

- Reach the app with what is available: Argent for an iOS simulator or Android emulator, the project's own Playwright run from a script outside the project, or Claude in Chrome for a web page; how to save a picture with each is in `pr-screenshot-maker`'s "How to take a picture". The project has no Playwright → do not install it: use Claude in Chrome, or stop and say so. No tool can reach the app → stop and say exactly what is missing.
- The app must show this working copy as it is now (the rule is in that same "How to take a picture"): an app already running from an older build or another copy does not count. Not running, or not this copy → build or start it with the project's own run command (its README or `package.json` scripts), and stop it once its pictures are taken. It does not start → stop and say so.
- Never type a password or fill a sign-in form anywhere, the app's own login included. Take only the states already reachable, and name the missing ones in the description.
- The file is `"${SHOTS:?}/NN-<screen>-after.png"` (`mkdir -p "${SHOTS:?}"` first; a new screen takes the next free `NN` over every `shots.md` line and every `NN-` file name in the folder), never in the project. A save that fails or leaves an empty file is deleted: no picture, no `shots.md` line.
- Picture the viewport, not the full page, unless the change is below the fold.
- A tool that saved the file inside the project (Playwright MCP's `.playwright-mcp/`, Chrome's `save_to_disk`): move it with `mv`, never copy it. Look first whether the project has a `.playwright-mcp/` folder; it was not there before → after the move, remove it if it is empty (`rmdir '<project>/.playwright-mcp'`).
- Open the saved file once with the Read tool: the right screen, in the right state.
- Right after saving an `after`, note the code it shows: a tree of the working copy, new files included (ignored ones not); it changes nothing in the working copy, the real index or the stash list: `(cd "$(git rev-parse --show-toplevel)" && I=$(mktemp) && cp "$(git rev-parse --git-path index)" "$I" && S=$(GIT_INDEX_FILE="$I" git add -A && GIT_INDEX_FILE="$I" git write-tree); rm -f "$I"; echo "$S")`. A retaken `after` puts it into its line's fifth column (the Edit tool on the printed path).
- A new number gets its `shots.md` line, with the printed `WHERE` as the fourth column and that snapshot as the fifth, only this way (the line in single quotes, a single quote inside written `'\''`):

  ```bash
  f="<printed SHOTS>/shots.md"; [ -s "$f" ] && [ -n "$(tail -c1 "$f")" ] && echo >> "$f"; printf '%s\n' '<line>' >> "$f"
  ```

## 3. Build the sheets

A marked block already in the description (a second run, see step 7) shows a caption with a "before", one without ` (no "before")`, and this run has no `before` for it → stop and ask the user before replacing the block.

The sheets go to `pr-sheets/`, a folder only this skill writes. An old run may have left sheets in it; delete those, and nothing else:

```bash
mkdir -p "${SHOTS:?}/pr-sheets" && find "${SHOTS:?}/pr-sheets" -maxdepth 1 -type f -name '*.png' -delete
```

One sheet per number of this `WHERE`, "before" then "after", or the "after" alone, `<skill-dir>` written out as in "Before you start".

```bash
python3 -E '<skill-dir>/scripts/make_sheet.py' --out "${SHOTS:?}/pr-sheets/01-<screen>.png" -- '<caption> - before'"=${SHOTS:?}/01-<screen>-before.png" '<caption> - after'"=${SHOTS:?}/01-<screen>-after.png"
```

- `<caption>` is the `shots.md` caption: what the reader looks at and under which condition ("Paywall, signed out, dark"), never a file name.
- Captions go in single quotes, so a `$` or a backtick stays text. A single quote inside a caption is written `'\''` (`'Today'\''s plan - after'`). Keep the `--` before the cells.
- A caption is plain text under about 60 characters, so ` - before` and ` - after` still fit: letters, digits and basic punctuation only (no `|`, no arrows, check marks, emoji or other symbols: the font draws them as boxes), not starting with `-`. The same goes for a caption written into `shots.md`.
- Number the sheets with two digits, `01-`, `02-`, …, in `shots.md` order, so ten or more keep their order.
- Phone screens: keep the default `--height 900`. Wide desktop pages: `--height 600`.
- `sheet too large` → a smaller `--height`, or fewer cells in that sheet.
- It prints each sheet's size in KB. 10 MB (10240 KB) or more → build it again with a smaller `--height`; still too big → split its cells over two sheets.
- `cannot read picture` → leave that number out, and name it in the report and the description.

## 4. Look at every sheet

Open each sheet with the Read tool. Check: the right pictures, readable labels, nothing private. A sheet wider than about 1500 px is shown scaled down, too small to spot private details: open its source pictures too, at full size. An email address, a phone number, a token, other people's messages, a notification shade or share sheet: crop the source picture, take it again, or leave it out. Never upload a picture nobody looked at.

## 5. Show the sheets

List the sheets to the user in one message (path and caption each) and go on to the upload: the user asked for the pictures, this is a report, not a question.

## 6. Upload through the pull request page

The Chrome tools are loaded (see "Before you start"). Then:

1. `tabs_create_mcp`: work in a new tab, never in one of the user's.
2. `navigate` to the pull request URL. Take one screenshot to confirm the page loaded and is signed in. A sign-in page → stop and tell the user; never type a password.
3. Keep the user's unsent comment. GitHub puts a saved draft back into the new comment box, and the upload writes into that box. Read it and keep it before anything else:

   ```js
   (() => { const t = document.getElementById('new_comment_field'); window.prShotsDraft = t.value; window.prShotsSeen = new Set([...t.value.split('\n'), ...(t.value.match(/<img\b[^>]*>/g) || [])]); return JSON.stringify(t.value); })()
   ```

   Keep the text it returns too. It throws or returns no string → close the tab and stop before uploading; say so.
4. Find the file input of the NEW comment box. It is hidden; do not click the "attach files" button, which opens a system file dialog nobody can see. This lists the inputs:

   ```js
   JSON.stringify([...document.querySelectorAll('input[type=file]')].map(i => ({id: i.id, form: (i.closest('form') || {}).id})))
   ```

   The one to use has the id `fc-new_comment_field` (form `new_comment_form`). Get its reference with `find` ("file input fc-new_comment_field").
5. Upload in groups under 10 MB in total each, in sheet order. For each group: pass the absolute paths of its sheets to `file_upload` in one call, then wait and collect the lines this group added:

   ```js
   await new Promise(r => setTimeout(r, 6000)); (() => { const t = document.getElementById('new_comment_field'); const seen = window.prShotsSeen; const fresh = t.value.split('\n').filter(l => !seen.has(l)); if (fresh.some(l => l.includes('[Uploading '))) return 'STILL UPLOADING: read again'; const tags = fresh.flatMap(l => l.match(/<img\b[^>]*user-attachments\/assets[^>]*>/g) || []).filter(x => !seen.has(x)); fresh.concat(tags).forEach(x => seen.add(x)); return tags.join('\n'); })()
   ```

   It looks only at lines the box did not hold before, so a stuck `[Uploading` line in the user's draft does not hold it up, and returns only the tags, so a draft that GitHub put on the same line never leaks. One `<img width=… height=… alt=… src="https://github.com/user-attachments/assets/…" />` tag per file; its `alt` is the file name, which tells which sheet it is. Collect a group's tags before the next group. If `file_upload` refuses the paths, copy the sheets into the session's scratchpad folder and pass those paths.
6. **Do not submit the comment.** Put the user's draft back, so the box holds exactly what it held before (an empty draft leaves it empty):

   ```js
   (() => { const t = document.getElementById('new_comment_field'); if (typeof window.prShotsDraft !== 'string') return 'NO SAVED DRAFT'; t.value = window.prShotsDraft; t.dispatchEvent(new Event('input', {bubbles: true})); return t.value === window.prShotsDraft; })()
   ```

   `NO SAVED DRAFT` (the page reloaded) → set `t.value` to the text kept in step 3 the same way, then dispatch the same `input` event.
7. Close the tab. From the first `file_upload` on, whatever happens (a tool call fails, the extension drops and has to reconnect), step 6 comes before this.

## 7. Write the links into the description

```bash
gh pr view --json body --jq .body > "${SHOTS:?}/body.md"
```

The skill's own section sits between two marker lines, with its heading inside them:

```markdown
<!-- pr-screenshots -->
## Screenshots

Pixel 8 emulator, debug build of this branch.

**Paywall, signed out, dark**
<img width="…" height="…" alt="01-paywall" src="https://github.com/user-attachments/assets/…" />

<!-- /pr-screenshots -->
```

Edit `$SHOTS/body.md`:

- A marked block already there (a second run) → replace it, from `<!-- pr-screenshots -->` to `<!-- /pr-screenshots -->`, and nothing else.
- No marked block → add one. An unmarked `## Screenshots` section (a template's, or someone's own pictures) stays as it is; the marked block goes right after it, before the next `## ` heading or at the end. With no such section, put the block before a "how to verify", "test plan" or "known issues" section, or at the end.
- Never change anything outside the markers.
- Inside: a line naming the device or browser and the build, only when it is known from this session or a `shots.md` "how to get there" column; never guess one, leave the line out. Then for each sheet a bold caption from `shots.md` and its `<img …>` line, an empty line between them and an empty line before the closing marker. Escape the caption for Markdown: a backslash before each `\`, `$`, `` ` ``, `*`, `_`, `<`, `[` and `]`. Keep the `width` and `height` GitHub wrote.
- Say plainly what is missing: ` (no "before")` after the bold caption of a sheet with no "before", a number left out (a picture that could not be read included), a state that needed a sign-in, "Taken from local changes not yet in this pull request." when the check in step 1.2 said so.

```bash
printf '%s' "$(cat "${SHOTS:?}/body.md")" | gh pr edit "$(gh pr view --json number -q .number)" --body-file -
gh pr view --json body --jq .body | awk '/<!-- pr-screenshots -->/{on=1} on{n+=gsub(/user-attachments\/assets/,"")} /<!-- \/pr-screenshots -->/{on=0} END{print n+0}'
```

The body goes back without trailing newlines, so it does not grow a line per run. The read-back counts the links inside the marked block only, and must equal the number of sheets uploaded in step 6 (a sheet left out in step 4 is not counted). Report the pull request URL, the count, the numbers left out, and what was left alone: `shots.md` lines of another `WHERE` or with none, and pictures with no line.

## What goes wrong

| Symptom | Cause and fix |
|---|---|
| `find` says it cannot interact with the page | It ran before the page finished loading. Take a screenshot, then call it again. |
| The comment box gets no new lines after the upload | The files went to the wrong input (the description's edit form has its own). Use `fc-new_comment_field`. |
| No `fc-new_comment_field` on the page | GitHub changed the page. List the inputs with the snippet in step 6.4 and use the one inside the new comment form; say in the report that the id changed. |
| A stray half-written comment appears later | The draft was not put back in step 6.6; GitHub restores the box on the next visit. |
| The read-back count is 0 | The markers were changed or lost an empty line. Check them in `body.md` and write the body again. |

## Do not

- Do not commit screenshots into the repository to link them.
- Do not post the pictures as a comment when the description is where the ticket or the team expects them.
