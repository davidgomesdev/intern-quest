---
name: refill-batch
description: Use when given a list of OPP protocol numbers of 🔄 rows (a count N, or nothing for 5 random ones) to re-research in index.html. Subagents research in parallel; the orchestrator commits one entity per commit and opens one PR.
---

# Re-research a batch of 🔄 entities

Two phases. Subagents (running `refill-entity`) only research and write `OUT/eID.json`; they never touch git, `gh` or `index.html`. You, the orchestrator, are the only one who edits `index.html`, commits, pushes and talks to GitHub: one branch, one commit per entity, one PR. Nothing writes the same file, so there is nothing to race on.

## 1. Build the id list

First list the ids already in an open refill PR (a held review PR waits for the user, its rows are still 🔄 on `main`), so this run never researches them again:

```bash
gh pr list --state open --limit 200 --json headRefName,body \
  --jq '.[] | select(.headRefName | startswith("feat/refill-batch-")) | .body' \
  | grep -o 'e[0-9]\{4,\}' | cut -c2- | sort -u > "$BUSY"   # BUSY=<scratchpad>/busy.txt
```

Given ids: zero-pad each to at least 4 digits (`7` → `0007`), then drop any listed in `$BUSY` (report them as `in an open PR`).
Given a count N instead: take the first N pending (🔄) rows not in an open PR.

```bash
grep -o '^<tr id="e[0-9]*"[^>]*><td>🔄' index.html | grep -o '[0-9]\{4,\}' | grep -vxF -f "$BUSY" | head -N
```

Given nothing: take 5 random pending rows not in an open PR.

```bash
grep -o '^<tr id="e[0-9]*"[^>]*><td>🔄' index.html | grep -o '[0-9]\{4,\}' | grep -vxF -f "$BUSY" | sort -R | head -5
```

## 2. Keep only dispatchable ids

```bash
grep '^<tr id="eID"[ >]' index.html | cut -c1-80
```

Drop, and report why, any id that has no match (unknown or `data-removed`) or is not `🔄` (the first 80 chars show it: `⬜` belongs to `fill-batch`, `✅` and `🔒` are done and never re-queried). Adjacent rows are fine: commits are applied one after another on one branch.

## 3. Research (parallel)

Pick the output directory from the scratchpad directory in your system prompt (never `/tmp`):

```bash
OUT=<scratchpad>/rows-$(date -u +%Y%m%d-%H%M%S); mkdir -p "$OUT"
```

One Agent call per id, all in the same message so they run in parallel, at most 10 per message (send further messages for the rest). Every call uses exactly:

- `model`: `haiku` (Haiku 5.5)
- `effort`: `medium`
- `description`: `Re-research eID`
- `prompt`: `Use the refill-entity skill for entity ID. Repo: <absolute path of this repo>. OUT: <absolute OUT>. Final reply: exactly one line, ok, private or FAILED: <reason>.`

Give only those things. The subagent reads the name itself.

## 4. Apply (sequential, you)

Worktree and branch, once. `<stamp>` is the `OUT` timestamp:

```bash
cd "$(git rev-parse --show-toplevel)"
git fetch origin main
git worktree add -b feat/refill-batch-<stamp> ../intern-quest-wt-refill-<stamp> origin/main
cd ../intern-quest-wt-refill-<stamp>
```

One call applies every id, in ascending order:

```bash
scripts/apply_batch.py --refill "$OUT" 0001 0002 0003:"web search unavailable" ...
```

Pass each dispatched id: bare if its subagent replied `ok` or `private`, `ID:reason` if it replied `FAILED: reason`. The script does the whole per-entity routine and prints one line per id (`eID ok` / `eID private` / `eID held ⚠️ …` / `eID FAILED: reason`):

- an entity whose research leaves out an old location is **held**: not applied here, its id written to `OUT/held.txt`. It gets its own review PR in step 5b, so it never holds back the clean ones,

- merges the JSON's `flags` into `adicional` as `Revisar: …` (review notes; they do not stop the commit),
- `apply_row.py`, checks `git diff --numstat` is exactly `1  1  index.html`, `check.py index.html`, commit `feat(data): refill eID`, `check.py --diff HEAD~1`,
- on any failure `git reset --hard HEAD` (keeps earlier commits) and goes on.
- after the last id, if at least one entity was committed, sets the footer's "Última atualização" date to today (`scripts/stamp.py`) in one more commit, `chore(data): update footer date` (skipped if it already reads today).

It writes `OUT/body.md` (the PR `## Entities` list) and `OUT/report.tsv` (id, nome, result). On a 🔄 row `apply_row.py` keeps any old value the JSON leaves empty (unless the JSON names it in `cleared`) and adds the JSON's `sources` to the row's `data-src`. Do not hand-edit a bad row; `apply_row.py` is the only thing that writes one. No co-author trailers, never `--no-verify` or skip signing. If a hook or signing fails the script exits 3 with the exact error: stop the whole batch and report it.

Do not read the JSONs or `index.html` yourself.

If no commit was made, remove the worktree and report; do not open a PR.

## 5. Push, PR (once)

```bash
git push -u origin feat/refill-batch-<stamp>
gh pr create --title "feat(data): refill N entities" --body-file "$OUT/body.md"
```

Body: `OUT/body.md`, as written by step 4 (`--body-file "$OUT/body.md"`). One line per dispatched entity (a 🔒 one reads `🔒 private individual, not published`), nothing else: no research notes, no skipped ids (those only go in the final report).
 GitHub calls can time out: retry a failed `push` or `gh` up to 3 times, waiting 10, 30, 60 seconds. If it still fails, stop and report the exact error; the worktree and branch stay for a human.

Skip this step if every id was held (no commit on this branch); remove the worktree.

## 5b. Review PR for held entities (only if `OUT/held.txt` is not empty)

A second worktree and branch from `origin/main`, the same way as step 4, then apply only the held ids with `--review` (implies `--refill`; the old locations stay on the row and every line is marked ⚠️):

```bash
cd "$(git rev-parse --git-common-dir)/.."
git worktree add -b feat/refill-batch-<stamp>-review ../intern-quest-wt-refill-<stamp>-review origin/main
cd ../intern-quest-wt-refill-<stamp>-review
scripts/apply_batch.py --review "$OUT" $(cat "$OUT/held.txt")
git push -u origin feat/refill-batch-<stamp>-review
gh pr create --title "⚠️ feat(data): refill M entities (review)" --body-file "$OUT/body-review.md"
```

M = the number of held ids. Same retry rule for `push` / `gh`. Report rows for held ids come from `OUT/report-review.tsv`.

## 6. Merge (CI does it)

Do not merge, and do not enable auto-merge. The `merge` job in `.github/workflows/check.yml` rebase-merges the PR by itself once `check` passes (it covers `feat/fill-batch-*` and `feat/refill-batch-*`). A CI failure leaves the PR open for a human. The review PR from 5b never merges by itself: the `merge` job skips any PR with ⚠️ in its title or body, so the user reviews it and merges it.

Then clean up both worktrees: `cd "$(git rev-parse --git-common-dir)/.." && git worktree remove ../intern-quest-wt-refill-<stamp>` (and `…-review` if made).

## 7. Report

One table, then the counts. Rows come from `OUT/report.tsv`; a committed entity's result is `PR opened <URL>`, the rest are the reasons recorded above:

```
| id    | nome                          | result                                  |
|-------|-------------------------------|-----------------------------------------|
| e0001 | Centro Doutor João dos Santos | PR opened https://github.com/…/pull/12 |
| e0002 | Clínica Exemplo, Lda.         | FAILED: check.py: Telefone invalid      |
| e0003 | Escola Exemplo                | skipped: not 🔄 (⬜: use fill-batch)    |
| e0004 | Fulano de Tal                 | 🔒 private individual, not published (PR opened https://github.com/…/pull/12) |
| e0009 | —                             | skipped: no row                         |
```

Nome is in `report.tsv` (copied exactly from the row); ids dropped in step 2 use `—` when they have no row, else the third `<td>`.

A 🔒 row counts as done, not as a failure; list it as above and do not count it under FAILED.

Then: `Remaining 🔄: ` + output of `grep -c '^<tr id="e[0-9]*"[^>]*><td>🔄' index.html` run on the updated `main` checkout (open PRs are not merged yet, so they still count).

Do not retry failures automatically.
