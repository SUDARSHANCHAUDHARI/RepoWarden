<h1 align="center">RepoWarden</h1>

<p align="center">One repo-scanning engine, three modes</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white" alt="Python 3">
  <img src="https://img.shields.io/badge/platform-macOS-000000?logo=apple" alt="macOS">
  <img src="https://img.shields.io/badge/version-1.0-6f42c1" alt="Version 1.0">
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license">
</p>

One repo-scanning engine, three modes: dashboard : HTML + terminal overview of every repo (branch, dirty, ahead/behind, last commit, missing README/LICENSE/.gitignore) check     : single-repo pre-push gate (uncommitted, gitignore/README/LICENSE, quick secrets) secrets   : trufflehog scan of a path (repo or root) Stdlib only (shells out to git; trufflehog for secrets mode if present).

## Screenshot

<!-- Add a screenshot at docs/screenshot.png, then uncomment:
<p align="center"><img src="docs/screenshot.png" alt="RepoWarden screenshot" width="640"></p>
-->
_Screenshot coming soon._

## Installation

Clone the private repository, then run the documented commands from its root. Install any dependencies listed under Requirements.

```bash
git clone https://github.com/SUDARSHANCHAUDHARI/RepoWarden.git
cd RepoWarden
```

## Usage

```bash
python3 repo_warden.py                       # dashboard (terminal) of default root
python3 repo_warden.py --html                # dashboard HTML
python3 repo_warden.py --root PATH --limit N
python3 repo_warden.py check [REPO_PATH]     # default: cwd
python3 repo_warden.py secrets [PATH]        # trufflehog; default: cwd
```

## Requirements

- trufflehog (for the secrets scan)

## Tools catalog

Part of the private [SudarshanTechLabs Tools Catalog](https://github.com/SUDARSHANCHAUDHARI/ToolsCatalog), which tracks related utilities and portfolio readiness.

## About

**RepoWarden** v1.0 — part of the SudarshanTechLabs Tools collection.

Author: Sudarshan Chaudhari · Company: SudarshanTechLabs  
© 2026 SudarshanTechLabs. All rights reserved.  
[sunny.sudarshan@gmail.com](mailto:sunny.sudarshan@gmail.com)

Licensed under the [MIT License](LICENSE).
