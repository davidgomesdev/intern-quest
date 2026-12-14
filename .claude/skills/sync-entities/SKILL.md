---
name: sync-entities
description: Use to fetch new entities from OPP's protocol list. Runs scripts/sync.py, which adds the ids missing from index.html as unfilled (⬜) rows, flags removed ones and reports renames; then opens one sync PR that CI merges by itself.
---

# Sync new entities from OPP

`scripts/sync.py` compares the set of ids on OPP's list (https://www.ordemdospsicologos.pt/pt/estagios/entidades) with the rows in `index.html`. It inserts each missing id as an empty `⬜` row in sorted position, adds `data-removed="1"` to rows that left the list (never deletes), and only reports renames (a human decides). It never fills a row. Running it twice changes nothing the second time. Details: SPEC.md §7.5.

No subagents are needed. You run the script, check the diff and open the PR.

## 1. Branch from a fresh main

The branch must start with `feat/sync-entities-`: CI auto-merges those PRs once the checks pass.

```bash
cd "$(git rev-parse --show-toplevel)"
git fetch origin main
STAMP=$(date -u +%Y-%m-%d)
git worktree add -b feat/sync-entities-$STAMP ../intern-quest-wt-sync-$STAMP origin/main
cd ../intern-quest-wt-sync-$STAMP
```

The branch is named after the day. If `feat/sync-entities-$STAMP` already exists (a second sync the same day), set `STAMP=$(date -u +%Y-%m-%d)-2` (then `-3`, …) instead of reusing it.

## 2. Run the sync

```bash
scripts/sync.py
```

When it changes any row it also sets the footer's "Última atualização" date to today (`scripts/stamp.py`). It prints the last id before/after, `+N new`, `-N removed`, `=N re-added` and `~N renamed` (with old and new name). Keep that output for the PR body.

- `no changes`: remove the worktree and branch, report "nothing new on OPP" and stop. No PR.
- `sync aborted: ...` (network failure, or fewer than 1000 rows parsed so the page layout probably changed): stop and report the exact error. Do not lower `--min-rows`. If the host is blocked, `--from FILE` takes a saved copy of the page.

## 3. Verify

```bash
git diff --stat
scripts/check.py index.html
```

Only `index.html` may change. Every added line must be a `⬜` row; the only other allowed edits are `data-removed="1"` added or removed on an existing row, and the footer date. Anything else: `git checkout index.html` and report it.

## 4. Commit, push, PR

```bash
git commit -am "feat(data): sync new entities from OPP"
scripts/check.py --diff origin/main --branch feat/sync-entities-$STAMP
git push -u origin feat/sync-entities-$STAMP
gh api repos/davidgomesdev/intern-quest/pulls -f title='feat(data): sync N new entities from OPP' -f head=feat/sync-entities-$STAMP -f base=main -f body="$BODY"
```

`$BODY` is the script's report in a code block. If there are renames, list them under `## Renamed (not applied)` so a reviewer sees them. Retry a failed `push` up to 3 times (10, 30, 60 seconds apart); if it still fails, stop and report the error.

Do not merge or enable auto-merge: the `merge` job in `.github/workflows/check.yml` rebase-merges the PR by itself once `check` and `scope` pass. A CI failure leaves it open for a human. Renames are only reported in the PR body, so read them in the report.

## 5. Clean up and report

```bash
cd "$(git rev-parse --git-common-dir)/.." && git worktree remove ../intern-quest-wt-sync-$STAMP
```

Report the counts (`+new / -removed / ~renamed`), the new ids, the PR link, and mention that the new rows can now go to `fill-batch`.
