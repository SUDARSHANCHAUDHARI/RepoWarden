# RepoWarden

One repo-scanning engine, three modes. Stdlib Python (shells out to `git`; `trufflehog` for secrets).

```bash
python3 repo_warden.py                    # dashboard (terminal), default root ~/SUDARSHAN_CODE/sudarshan_repos
python3 repo_warden.py --html             # dashboard as HTML (sortable, filterable)
python3 repo_warden.py --root PATH --limit 20
python3 repo_warden.py check [REPO]       # single-repo pre-push gate (default: cwd)
python3 repo_warden.py secrets [PATH]     # trufflehog filesystem scan (default: cwd)
```

- **dashboard** — per repo: branch, dirty count, ahead/behind, last-commit age, missing README/LICENSE/.gitignore, stale (>90d). ~15s for 288 repos.
- **check** — pass/warn gate: uncommitted, .gitignore, README, LICENSE, plus a quick regex secret scan of tracked files.
- **secrets** — runs `trufflehog filesystem` and lists verified findings.

Prunes `node_modules`, `build`, `.gradle`, `DerivedData`, etc. Stops descending once a `.git` is found.
