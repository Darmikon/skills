---
name: pr-screenshot-maker
description: Take "before" and "after" pictures of a screen while a visible change is being checked, into ~/Desktop/TICKET-screenshots/, so pr-screenshots can put them into the pull request later. Use on your own, without being asked, on a branch where you are making the change, whenever you are about to look at a screen the branch changes in Playwright, Argent (iOS simulator or Android emulator) or Claude in Chrome — before the first code edit of that screen, and again once the change is checked. Not when reviewing someone else's pull request or branch, and not for changes nobody can see.
---

# Pictures while the change is checked

`pr-screenshots` puts "before / after" pictures into the pull request. A real "before" exists only before the code changes, so it is taken now, inside the check that is already happening, not at the end.

## When

You are making a change on this branch and are about to look at a screen it changes, to see the problem or to check the fix, in Playwright, Argent or Claude in Chrome.

- Only on a branch where you are making the change. Reviewing someone else's pull request or branch takes no pictures.
- A change nobody can see (logic, tests, a log line) takes no pictures.
- Never start a tool or the app just for a picture. Take it in the check that is already running.
- Never type a password or fill a sign-in form for a picture.
- This skill only writes into the picture folder. It uploads nothing and changes no pull request.

## The folder

Before the first edit of a screen, run this from the project root, in one Bash call:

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
REF=$(gh pr view --json baseRefName -q .baseRefName 2>/dev/null)
BASE=$(git merge-base "$REMOTE/${REF:-$DEFAULT}" HEAD 2>/dev/null)
echo "BASE=${BASE:-none}"
[ -z "$BASE" ] || { git diff --name-only "$BASE"; git -C "$(git rev-parse --show-toplevel)" ls-files --others --exclude-standard; }
```

The key is a ticket key at the start of a branch-name part (`feature/ABC-123-paywall` → `abc-123`); with none, the whole branch name with `/` and `=` turned into `-`. The remote is the branch's own (`git config branch.<branch>.remote`), else the only remote, else `origin`. The default branch is that remote's `HEAD`, else the first of its `main`, `master`, `develop` that exists (none → `main` and `master` count as default). `WHERE` is `<repo>:<branch>`, where `<repo>` is the repository's name alone from the remote's URL (no owner, so pushing the branch to a fork changes nothing), or the project folder's name when there is none. `BASE` is where this branch left its base: the pull request's base branch when there is a pull request, else the default branch, both on that remote. After it come the files this branch has changed: committed, staged, unstaged and new. It prints `STOP` (the default branch or a detached HEAD) → take no pictures: there is no branch for a pull request.

Every Bash call starts fresh: `$SHOTS` and any other value set in one call is gone in the next. In a later command, paste the printed path as a literal, or put this snippet at the top of that command. Write every path under the folder as `"${SHOTS:?}/…"`, so an empty value stops the command instead of reaching `/`. The Read and Write tools take the printed absolute path. The folder is outside the project on purpose: never put pictures into the project, commit them or add the folder to `.gitignore`.

## Before the first edit of a screen

A "before" shows the code as it is on the base branch. Take it only when the screen uses none of the files the snippet listed: the files that draw it and the shared ones it shows (theme, styles, strings, child components). Unsure whether it uses a file → it does. It uses one, or the snippet printed `BASE=none` → no `before` for this screen; take only the `after` later. Never stash, check out or revert code to get a "before". The app on screen must be this working copy (see "How to take a picture").

The screen uses none of them:

1. Bring the screen to the state the change is about (the theme, the account, the flag, the window size, the steps to get there).
2. Pick the next free two-digit number `NN` (over every `shots.md` line and every `NN-` file name in the folder: a picture with no line is the user's) and a short kebab-case name for the screen. Run `mkdir -p "${SHOTS:?}"` right before saving the first picture (no picture, no folder), then save it as `"${SHOTS:?}/NN-<screen>-before.png"`.
3. Add a line to `shots.md`: `NN | <what the screen shows, under which condition> | <how to get there> | <repo:branch>`, for example `03 | Paywall, signed out, dark | open /pricing signed out, dark theme | shop:feature/ABC-123-paywall`. The fourth column is the printed `WHERE`: one ticket's folder may also hold pictures from its other branches and repositories. A fifth column comes with the `after`. Write the caption for a reviewer, not as a file name: plain text under about 60 characters, so ` - before` and ` - after` still fit on the sheet; letters, digits and basic punctuation only (no `|`, no arrows, check marks, emoji or other symbols: the sheet font draws them as boxes), not starting with `-`. Add the line only this way, in single quotes (a single quote inside written `'\''`):

   ```bash
   f="<printed SHOTS>/shots.md"; [ -s "$f" ] && [ -n "$(tail -c1 "$f")" ] && echo >> "$f"; printf '%s\n' '<line>' >> "$f"
   ```

A screen that already has a `before` keeps it: do not take it again.

## After the change is checked

Bring the screen to the same state, the one in the `shots.md` line, and save `"${SHOTS:?}/NN-<screen>-after.png"` (`mkdir -p "${SHOTS:?}"` first when the folder is not there yet). Then note the code it shows, so `pr-screenshots` can tell when a later change makes it stale. It is a tree of the working copy, new files included (ignored ones not), and changes nothing in the working copy, the real index or the stash list:

```bash
(cd "$(git rev-parse --show-toplevel)" && I=$(mktemp) && cp "$(git rev-parse --git-path index)" "$I" && S=$(GIT_INDEX_FILE="$I" git add -A && GIT_INDEX_FILE="$I" git write-tree); rm -f "$I"; echo "$S")
```

The printed snapshot is the line's fifth column: `NN | caption | how to get there | repo:branch | snapshot`. Add it to the line, or replace the one there, with the Edit tool on the printed path. A screen with no `before` gets its number and `shots.md` line, with the `WHERE` and the snapshot, now, the same way as above. A later edit of the same screen replaces the `after` and its snapshot; the first `before` stays.

## How to take a picture

Use the tool the check is already using. The app must show this working copy as it is now: a phone build made from it after its last code change, or a dev server started from this project folder (not another copy or worktree). Anything else (an app installed earlier, a server from elsewhere) → build or start it first, or take no picture. The picture must end up as a PNG file at the path above, and nothing may be left in the project. A save that exits with an error or leaves an empty file is no picture: delete the file, run `rmdir "${SHOTS:?}" 2>/dev/null` (it refuses a folder with anything in it) and add no `shots.md` line. A later try may take that `before` only while the screen still uses none of the files the snippet lists when run again.

- **Argent** (iOS simulator, Android emulator): its `screenshot` tool shows the screen but does not take a file path. Save the file with the platform's own command, using the same device id Argent uses (from `list-devices`):
  - iOS simulator: `F="${SHOTS:?}/NN-<screen>-before.png"; xcrun simctl io <udid> screenshot "$F" && [ -s "$F" ] || { rm -f "$F"; echo "no picture"; }`
  - Android emulator: `F="${SHOTS:?}/NN-<screen>-before.png"; adb -s <serial> exec-out screencap -p > "$F" && [ -s "$F" ] || { rm -f "$F"; echo "no picture"; }`. `adb` not on `PATH` → use `"${ANDROID_HOME:-$HOME/Library/Android/sdk}/platform-tools/adb"`.
- **Playwright** from a script: only the project's own Playwright. The script lives outside the project (the session's scratchpad or a `mktemp -d` folder), never among the project's tests, so it loads Playwright through the project's `package.json`. See which one the project has, from the project root:

  ```bash
  node -e 'const r = require("module").createRequire(process.cwd() + "/package.json"); for (const n of ["playwright", "@playwright/test"]) { try { r.resolve(n); console.log(n); } catch {} }'
  ```

  Then write `shot.cjs` in that outside folder, every path written out in full (`<project>` is the project root, `<shots>` the printed `SHOTS` path; never `$SHOTS` or `~` inside JavaScript), and run it with `node <folder>/shot.cjs`:

  ```js
  const { chromium } = require('module').createRequire('<project>/package.json')('playwright'); // or '@playwright/test'
  (async () => {
    const browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    await page.goto('<url of the screen>');
    await page.screenshot({ path: '<shots>/NN-<screen>-before.png' });
    await browser.close();
  })();
  ```

  For a plain page the project's command line does the same, run from the project root: `npx --no-install playwright screenshot --viewport-size=1280,800 '<url of the screen>' '<shots>/NN-<screen>-before.png'`.

  Neither prints, or Playwright's browser is not downloaded → install nothing (no `npm i`, no `npx playwright install`): use Claude in Chrome, or take no picture and say so.
- **Playwright MCP**: its screenshot tool with a file name. It may save inside the project, in `.playwright-mcp/`: look first whether the project already has that folder. Move the file it reports to the path with `mv`, never copy it. Then, if `.playwright-mcp/` was not there before, remove it when it is empty: `rmdir '<project>/.playwright-mcp'` (it refuses a folder that still holds something; leave that one).
- **Claude in Chrome**: `computer` with `action: "screenshot"` and `save_to_disk: true`. Move the saved file it reports to the path with `mv`, never copy it.

Picture the viewport, not the full page, unless the change is below the fold. Open the saved file once with the Read tool: the right screen, in the right state.

## Done

Say nothing extra in the reply. When the user later asks to attach the pictures, `pr-screenshots` finds this folder.
