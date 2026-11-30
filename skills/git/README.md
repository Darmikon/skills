# git

Commit messages, PR descriptions, and everyday branch utilities.

## Model-invoked

Rich trigger phrasing so the agent reaches for them (also user-reachable). Safe to auto-trigger — they generate text or read state, they don't mutate anything.

- **[commit](./commit/SKILL.md)** — Conventional (Angular) commit messages generated from the real diff (shows the message before committing).
- **[show-my-branches](./show-my-branches/SKILL.md)** — The branches you've been working on: your unique commits from the last month, newest first.

## User-invoked

Reachable only when you type them (`disable-model-invocation: true`; Codex: `policy.allow_implicit_invocation: false`). These change git state or a pull request, so you invoke them deliberately.

- **[rebase](./rebase/SKILL.md)** — Rebase the current branch onto its inferred parent (fork point) or a branch you name. Previews and confirms first.
- **[merge](./merge/SKILL.md)** — Merge the parent or a named branch *into* the current branch to bring it up to date. Previews and confirms first.
- **[cleanup](./cleanup/SKILL.md)** — Delete stale local branches (gone-from-remote, squash-merged, merged) and prune remote-tracking refs. Previews and confirms first.
- **[push](./push/SKILL.md)** — Push the current branch; if rejected because the remote moved on, rebase onto it, resolve conflicts, and retry until it lands.
- **[changelog](./changelog/SKILL.md)** — Generate the PR description from the diff and write it into the open PR (or offer to open one with `pr`).
- **[pr](./pr/SKILL.md)** — Open a pull request (commit → push → generate the body), or update an existing one's description.

## Model-invoked, changes a pull request when asked

- **[pr-screenshots](./pr-screenshots/SKILL.md)** — `/pr-screenshots`, or the agent reaches for it when you ask to attach screenshots. Pairs the "before / after" pictures in `~/Desktop/<ticket>-screenshots/` (filled by `pr-screenshot-maker`) into labelled sheets, own branch only: it uses just the pictures whose `shots.md` line (`NN | caption | how to get there | repo:branch | snapshot`, the last being the code the "after" shows, noted when it is saved) names this repository and branch, and leaves everything else in the folder alone. It looks at each sheet for private data, uploads the sheets through the pull request page in your Chrome (`gh` cannot upload an image) and writes a `## Screenshots` section into the description. With an empty folder it takes "after" pictures itself and says there is no "before". Ported from a third-party skill, with its picture script fixed.
