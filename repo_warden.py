#!/usr/bin/env python3
"""
repo_warden.py — RepoWarden (SudarshanTechLabs)

One repo-scanning engine, three modes:
  dashboard : HTML + terminal overview of every repo (branch, dirty, ahead/behind,
              last commit, missing README/LICENSE/.gitignore)
  check     : single-repo pre-push gate (uncommitted, gitignore/README/LICENSE, quick secrets)
  secrets   : trufflehog scan of a path (repo or root)

Stdlib only (shells out to git; trufflehog for secrets mode if present).

Usage:
  python3 repo_warden.py                       # dashboard (terminal) of default root
  python3 repo_warden.py --html                # dashboard HTML
  python3 repo_warden.py --root PATH --limit N
  python3 repo_warden.py check [REPO_PATH]     # default: cwd
  python3 repo_warden.py secrets [PATH]        # trufflehog; default: cwd
"""
import os
import re
import sys
import html
import json
import argparse
import subprocess
from pathlib import Path
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path.home() / "SUDARSHAN_CODE" / "sudarshan_repos"
PRUNE = {"node_modules", "build", ".gradle", "DerivedData", "graphify-out",
         "Pods", ".venv", "venv", "dist", ".next", "vendor"}

SECRET_PATTERNS = [
    (re.compile(r'AKIA[0-9A-Z]{16}'), "AWS access key"),
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'), "private key"),
    (re.compile(r'gh[pousr]_[A-Za-z0-9]{36,}'), "GitHub token"),
    (re.compile(r'sk-[A-Za-z0-9]{20,}'), "OpenAI-style key"),
    (re.compile(r'sk-ant-[A-Za-z0-9\-]{20,}'), "Anthropic key"),
    (re.compile(r'AIza[0-9A-Za-z\-_]{35}'), "Google API key"),
]

G, Y, R, W, B, DIM, CY = "\033[32m", "\033[33m", "\033[31m", "\033[0m", "\033[1m", "\033[90m", "\033[36m"


def git(repo: Path, args: list) -> str:
    # Scanned repos are untrusted: their .git/config must not make us run commands
    # (core.fsmonitor runs on every `git status`) or rewrite their index.
    try:
        return subprocess.run(["git", "-c", "core.fsmonitor=false", "--no-optional-locks",
                               "-C", str(repo)] + args,
                              capture_output=True, text=True, timeout=15).stdout.strip()
    except (subprocess.TimeoutExpired, OSError):
        return ""


_CTRL = re.compile(r'[\x00-\x1f\x7f-\x9f]')


def tty_safe(s: str) -> str:
    """Drop control chars (ANSI escapes, newlines) from repo/file names before printing."""
    return _CTRL.sub("?", s)


def script_json(obj) -> str:
    """JSON safe to embed inside an HTML <script> block (no </script> breakout)."""
    return (json.dumps(obj).replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026"))


def parse_status_v2(status: str):
    """Parse `git status --porcelain=v2 --branch` into (branch, ahead, behind, dirty)."""
    branch, ahead, behind, dirty = "?", 0, 0, 0
    for l in status.splitlines():
        if l.startswith("# branch.head "):
            head = l[len("# branch.head "):]
            branch = head if head != "(detached)" else "?"
        elif l.startswith("# branch.ab "):
            m = re.match(r'# branch\.ab \+(\d+) -(\d+)$', l)
            if m:
                ahead, behind = int(m.group(1)), int(m.group(2))
        elif l.strip() and not l.startswith("#"):
            dirty += 1
    return branch, ahead, behind, dirty


def find_repos(root: Path, limit: int = 0) -> list:
    repos = []
    for dirpath, dirnames, _ in os.walk(root):
        if (Path(dirpath) / ".git").exists():
            repos.append(Path(dirpath))
            dirnames[:] = []  # don't descend into a repo
            continue
        dirnames[:] = [d for d in dirnames if d not in PRUNE and not d.startswith(".")]
        if limit and len(repos) >= limit:
            break
    repos.sort()
    return repos[:limit] if limit else repos


def scan_repo(repo: Path, root: Path) -> dict:
    name = str(repo.relative_to(root)) if str(repo).startswith(str(root)) else repo.name
    branch, ahead, behind, dirty = parse_status_v2(
        git(repo, ["status", "--porcelain=v2", "--branch"]))
    ct = git(repo, ["log", "-1", "--format=%ct"])
    days = None
    if ct.isdigit():
        days = int((datetime.now(timezone.utc).timestamp() - int(ct)) // 86400)
    files = {p.name.lower() for p in repo.iterdir() if p.is_file()}
    readme = any(f.startswith("readme") for f in files)
    license_ = any(f.startswith("license") or f.startswith("licence") for f in files)
    gitignore = (repo / ".gitignore").exists()

    flags = []
    if dirty:
        flags.append("dirty")
    if ahead:
        flags.append("unpushed")
    if not readme:
        flags.append("no-readme")
    if not license_:
        flags.append("no-license")
    if not gitignore:
        flags.append("no-gitignore")
    if days is not None and days > 90:
        flags.append("stale")
    return {"name": name, "branch": branch, "dirty": dirty, "ahead": ahead, "behind": behind,
            "days": days, "readme": readme, "license": license_, "gitignore": gitignore,
            "flags": flags}


# ---------- dashboard ----------

def dashboard(root: Path, limit: int, as_html: bool, no_open: bool):
    repos = find_repos(root, limit)
    rows = [scan_repo(r, root) for r in repos]
    if as_html:
        write_dashboard_html(rows, root, no_open)
        return
    dirty = sum(1 for r in rows if r["dirty"])
    unpushed = sum(1 for r in rows if r["ahead"])
    no_readme = sum(1 for r in rows if not r["readme"])
    no_lic = sum(1 for r in rows if not r["license"])
    stale = sum(1 for r in rows if "stale" in r["flags"])
    print(f"\n{B}  RepoWarden — {len(rows)} repos under {root.name}{W}")
    print(f"  {R}{dirty} dirty{W} · {Y}{unpushed} unpushed{W} · {no_readme} no-README · "
          f"{no_lic} no-LICENSE · {stale} stale(>90d)\n")
    flagged = sorted([r for r in rows if r["flags"]], key=lambda r: -len(r["flags"]))
    for r in flagged[:40]:
        tags = " ".join(r["flags"])
        d = f"{r['days']}d" if r["days"] is not None else "?"
        print(f"  {tty_safe(r['name'])[:44]:<44} {DIM}{d:>5}{W}  {Y}{tags}{W}")
    if len(flagged) > 40:
        print(f"  {DIM}... +{len(flagged)-40} more flagged{W}")
    clean = len(rows) - len(flagged)
    print(f"\n  {G}{clean} clean{W} · {len(flagged)} need attention\n")


def write_dashboard_html(rows: list, root: Path, no_open: bool):
    gen = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    data = script_json(rows)
    out = HERE / "repo-report.html"
    out.write_text("""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0"><title>RepoWarden</title><style>
*{box-sizing:border-box;margin:0;padding:0}body{background:#0d0d0d;color:#e0e0e0;font-family:-apple-system,BlinkMacSystemFont,sans-serif;font-size:13px}
.header{background:#161616;border-bottom:1px solid #252525;padding:18px 28px}.header h1{font-size:18px;color:#fff}
.header .sub{font-size:12px;color:#666;margin-top:3px}.controls{margin-top:12px}
input{background:#1a1a1a;border:1px solid #2a2a2a;color:#e0e0e0;border-radius:8px;padding:8px 12px;width:280px;font-size:13px}
.cards{display:flex;gap:12px;padding:16px 28px;flex-wrap:wrap}
.stat{background:#161616;border:1px solid #222;border-radius:10px;padding:12px 18px}.stat .v{font-size:22px;font-weight:700}.stat .l{font-size:11px;color:#666;text-transform:uppercase}
.main{padding:0 28px 28px}table{width:100%;border-collapse:collapse}
th{text-align:left;font-size:11px;color:#666;text-transform:uppercase;padding:8px;border-bottom:1px solid #252525;cursor:pointer}
td{padding:8px;border-bottom:1px solid #1a1a1a}tr:hover td{background:#141414}
.tag{font-size:10px;padding:2px 6px;border-radius:4px;margin-right:4px;font-weight:600}
.dirty{background:#7f1d1d;color:#fca5a5}.unpushed{background:#78350f;color:#fcd34d}
.stale{background:#3730a3;color:#c7d2fe}.no-readme,.no-license,.no-gitignore{background:#1e1e1e;color:#888}
.ok{color:#4ade80}.name{color:#ddd;font-weight:500}
</style></head><body>
<div class="header"><h1>RepoWarden</h1><div class="sub">""" + html.escape(f"{len(rows)} repos under {root} · {gen}") + """</div>
<div class="controls"><input id="q" placeholder="Filter repos…" oninput="render()"></div></div>
<div class="cards" id="stats"></div>
<div class="main"><table><thead><tr>
<th onclick="sort('name')">Repo</th><th onclick="sort('branch')">Branch</th>
<th onclick="sort('dirty')">Dirty</th><th onclick="sort('ahead')">Ahead</th>
<th onclick="sort('days')">Last commit</th><th>Flags</th></tr></thead>
<tbody id="rows"></tbody></table></div>
<script>
const DATA=""" + data + """;let sortKey='flags',asc=false;
function esc(s){const d=document.createElement('div');d.textContent=s;return d.innerHTML}
function sort(k){if(sortKey===k)asc=!asc;else{sortKey=k;asc=true}render()}
function render(){
const q=document.getElementById('q').value.toLowerCase();
let rows=DATA.filter(r=>r.name.toLowerCase().includes(q));
rows.sort((a,b)=>{let x=sortKey==='flags'?a.flags.length:a[sortKey],y=sortKey==='flags'?b.flags.length:b[sortKey];
if(x==null)x=-1;if(y==null)y=-1;if(typeof x==='string')return asc?x.localeCompare(y):y.localeCompare(x);return asc?x-y:y-x;});
const dirty=DATA.filter(r=>r.dirty).length,unp=DATA.filter(r=>r.ahead).length,nr=DATA.filter(r=>!r.readme).length,st=DATA.filter(r=>r.flags.includes('stale')).length,clean=DATA.filter(r=>!r.flags.length).length;
document.getElementById('stats').innerHTML=`
<div class="stat"><div class="v">${DATA.length}</div><div class="l">Repos</div></div>
<div class="stat"><div class="v" style="color:#4ade80">${clean}</div><div class="l">Clean</div></div>
<div class="stat"><div class="v" style="color:#f87171">${dirty}</div><div class="l">Dirty</div></div>
<div class="stat"><div class="v" style="color:#fbbf24">${unp}</div><div class="l">Unpushed</div></div>
<div class="stat"><div class="v">${nr}</div><div class="l">No README</div></div>
<div class="stat"><div class="v" style="color:#a5b4fc">${st}</div><div class="l">Stale &gt;90d</div></div>`;
document.getElementById('rows').innerHTML=rows.map(r=>`<tr>
<td class="name">${esc(r.name)}</td><td style="color:#888">${esc(r.branch)}</td>
<td>${r.dirty?'<span style="color:#f87171">'+r.dirty+'</span>':'<span class="ok">0</span>'}</td>
<td>${r.ahead?'<span style="color:#fbbf24">'+r.ahead+'</span>':'0'}</td>
<td style="color:#777">${r.days==null?'?':r.days+'d'}</td>
<td>${r.flags.map(f=>`<span class="tag ${f}">${f}</span>`).join('')||'<span class="ok">clean</span>'}</td></tr>`).join('');
}
render();
</script>
<footer style="text-align:center;color:#555;font-size:11px;padding:20px 28px;border-top:1px solid #222;margin-top:12px">RepoWarden v1.0 · Sudarshan Chaudhari · SudarshanTechLabs · © 2026 SudarshanTechLabs. All rights reserved. · <a href="mailto:sunny.sudarshan@gmail.com" style="color:#7c9cff">sunny.sudarshan@gmail.com</a></footer>
</body></html>""", encoding="utf-8")
    print(f"  wrote {out}  ({out.stat().st_size // 1024}KB, {len(rows)} repos)")
    if not no_open:
        subprocess.run(["open", str(out)], check=False)


# ---------- check ----------

def check(repo: Path):
    repo = repo.resolve()
    if not (repo / ".git").exists():
        print(f"{R}not a git repo: {repo}{W}")
        return 1
    print(f"\n{B}  RepoWarden check — {tty_safe(repo.name)}{W}")
    def line(ok, msg, warn=False):
        icon = f"{G}✓{W}" if ok else (f"{Y}⚠{W}" if warn else f"{R}✗{W}")
        print(f"  {icon} {msg}")

    dirty = len([l for l in git(repo, ["status", "--porcelain"]).splitlines() if l.strip()])
    line(dirty == 0, f"{dirty} uncommitted change(s)", warn=True)
    line((repo / ".gitignore").exists(), ".gitignore present")
    files = {p.name.lower() for p in repo.iterdir() if p.is_file()}
    line(any(f.startswith("readme") for f in files), "README present")
    line(any(f.startswith("licens") or f.startswith("licence") for f in files), "LICENSE present", warn=True)

    # quick secret scan of tracked files
    # -z: unquoted paths (default output quotes unusual names, which then fail to open).
    tracked = [p for p in git(repo, ["ls-files", "-z"]).split("\0") if p]
    hits = []
    for rel in tracked:
        fp = repo / rel
        try:
            # Skip symlinks and non-regular files: a tracked link to /dev/zero would hang
            # the scan, and a link to ~/.ssh/... is not part of the repo.
            if fp.is_symlink() or not fp.is_file() or fp.stat().st_size > 2_000_000:
                continue
            text = fp.read_text(errors="ignore")
        except OSError:
            continue
        for rx, label in SECRET_PATTERNS:
            if rx.search(text):
                hits.append((rel, label))
    line(not hits, f"secret scan: {len(hits)} potential secret(s)")
    for rel, label in hits[:10]:
        print(f"      {R}{label}{W} in {tty_safe(rel)}")
    print()
    return 1 if hits else 0


# ---------- secrets ----------

def secrets(path: Path):
    path = path.resolve()
    if not _has_trufflehog():
        print(f"{Y}trufflehog not found — install it or use `check` for a quick regex scan.{W}")
        return 1
    print(f"\n{B}  RepoWarden secrets — trufflehog filesystem {path}{W}")
    try:
        r = subprocess.run(["trufflehog", "filesystem", str(path), "--no-update", "--json"],
                           capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"{R}trufflehog failed: {e}{W}")
        return 1
    # A failed or partial scan must not be reported as clean.
    errors = [l for l in r.stderr.splitlines() if re.search(r'"level"\s*:\s*"error"|^\s*error\b', l, re.I)]
    if r.returncode != 0 or errors:
        print(f"{R}trufflehog scan failed (exit {r.returncode}) — results are incomplete:{W}")
        for l in (errors or r.stderr.strip().splitlines())[-10:]:
            print(f"    {l}")
        return 1
    findings = [json.loads(l) for l in r.stdout.splitlines() if l.strip().startswith("{")]
    if not findings:
        print(f"  {G}✓ no findings (verified or unverified).{W}\n")
        return 0
    print(f"  {R}{len(findings)} finding(s):{W}")
    for f in findings[:20]:
        det = f.get("DetectorName", "?")
        src = f.get("SourceMetadata", {}).get("Data", {}).get("Filesystem", {}).get("file", "?")
        print(f"    {R}{det}{W}  {src}")
    print()
    return 1


def _has_trufflehog() -> bool:
    from shutil import which
    return which("trufflehog") is not None


def main():
    if "--about" in sys.argv:
        print("\n  RepoWarden v1.0\n  Author:  Sudarshan Chaudhari\n  Company: SudarshanTechLabs\n"
              "  © 2026 SudarshanTechLabs. All rights reserved.\n  sunny.sudarshan@gmail.com\n")
        return
    ap = argparse.ArgumentParser(description="RepoWarden — scan repos")
    ap.add_argument("mode", nargs="?", default="dashboard", choices=["dashboard", "check", "secrets"])
    ap.add_argument("path", nargs="?", help="repo/path for check|secrets")
    ap.add_argument("--root", default=str(DEFAULT_ROOT), help="root for dashboard scan")
    ap.add_argument("--limit", type=int, default=0, help="max repos (dashboard)")
    ap.add_argument("--html", action="store_true", help="dashboard as HTML")
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()

    if a.mode == "check":
        sys.exit(check(Path(a.path or ".")))
    if a.mode == "secrets":
        sys.exit(secrets(Path(a.path or ".")))
    dashboard(Path(a.root), a.limit, a.html, a.no_open)


if __name__ == "__main__":
    main()
