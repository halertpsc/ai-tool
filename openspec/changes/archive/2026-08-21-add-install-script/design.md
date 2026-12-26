## Context

vllm-cli is a Python package (hatchling build, entry point `vllm-cli`,
`requires-python = ">=3.9"`) hosted at `github.com/halertpsc/ai-tool` and not
published to PyPI. There is currently no install path other than manual
`git clone` + `pip install`. We're adding a bootstrap script per OS that a
user fetches with `wget`/`curl` (Linux/macOS) or `iwr` (Windows) and runs to
get a working `vllm-cli` command with all dependencies, without touching
their system Python environment.

## Goals / Non-Goals

**Goals:**
- One command to go from "nothing installed" to a working `vllm-cli` on
  `PATH`, on Linux, macOS, and Windows.
- Idempotent: re-running the script updates an existing install (git pull +
  reinstall) instead of failing or duplicating state.
- Isolated: install into a dedicated venv, never into system/site-packages.
- Fail loud and early with actionable messages when a prerequisite is
  missing and can't be auto-installed (e.g., no supported package manager).

**Non-Goals:**
- Publishing to PyPI / making `pip install vllm-cli` work (separate effort).
- Packaging as a standalone binary (PyInstaller, etc.) with no Python
  dependency — scripts assume a system Python 3.9+ is present or installable.
- A GUI installer or interactive setup wizard beyond a few yes/no prompts.
- Uninstall automation beyond documenting how to remove the install
  directory and PATH entry (kept minimal for this change).

## Decisions

- **Two separate scripts, not one cross-platform script**: `install.sh`
  (POSIX sh, Linux/macOS) and `install.ps1` (PowerShell, Windows). A single
  polyglot script is a common source of subtle bugs and is harder to `wget`
  correctly on Windows (no native `wget`/`bash`). Matches the convention used
  by most `curl | bash` style installers (e.g., rustup, uv).

- **Source fetch via `git clone`/`git pull`, not a release tarball**: Chosen
  per requirements — avoids needing to cut/maintain GitHub releases right
  now, and makes "update" trivial (`git pull`). Trade-off: requires `git` as
  a prerequisite; the script attempts to install it via the platform's
  package manager (apt/dnf/pacman/brew on Linux/macOS, winget/choco on
  Windows) if missing, and errors out with a manual-install hint if none of
  those are available.

- **Install location**: `~/.vllm-cli` on Linux/macOS (`$XDG_DATA_HOME` if
  set, else `~/.local/share/vllm-cli`... simplified to `~/.vllm-cli` for
  predictability), `%LOCALAPPDATA%\vllm-cli` on Windows. Repo clone lives at
  `<install-dir>/src`, venv at `<install-dir>/venv`.

- **Isolation via a dedicated venv created by the script** (not pipx): keeps
  the script self-contained with no extra tool dependency beyond Python's
  built-in `venv` module. Trade-off vs. pipx: the script must implement its
  own launcher-shim + PATH wiring instead of getting it for free, but this
  avoids requiring users to install pipx first.

- **PATH exposure via a launcher shim**: a small wrapper (`vllm-cli` shell
  script on Linux/macOS, `vllm-cli.ps1`/`vllm-cli.cmd` on Windows) placed in
  a directory already on `PATH` when possible (`~/.local/bin` on
  Linux/macOS, a per-user bin dir added to the user `PATH` env var on
  Windows), that simply execs the venv's Python entry point. Avoids requiring
  the user to `source`/activate the venv.

- **Re-run = update**: both scripts detect an existing `<install-dir>/src`
  git checkout and run `git pull` + `pip install --upgrade` instead of
  re-cloning, then print the resulting installed version
  (`vllm-cli --version` equivalent) so the user can confirm success.

## Risks / Trade-offs

- [Piping `curl`/`iwr` straight to a shell executes remote code sight-unseen]
  → Mitigation: also support (and document) "download then run" as the safer
  alternative; keep the script readable/short and avoid obfuscation.
- [No `git` and no supported package manager available] → Mitigation: clear
  error message naming the missing prerequisite and a manual install link;
  non-zero exit so callers/CI can detect failure.
- [Corporate/managed machines block writes to `PATH`-visible user bin dirs
  or restrict package manager use] → Mitigation: script still completes the
  venv install and prints the full path to the launcher plus a one-line
  manual PATH-export instruction if PATH modification isn't possible/detected.
- [Windows execution policy blocks running `.ps1` scripts downloaded from the
  internet] → Mitigation: document the one-line `iwr ... | iex` form (runs in
  the current process, not subject to the same file-based execution-policy
  block) as the primary install command, with the "download and run with
  `-ExecutionPolicy Bypass`" form as the fallback.

## Migration Plan

Additive change — new files only, nothing existing is modified or removed.
No rollback concerns beyond deleting `install.sh`/`install.ps1` if abandoned.
Ship by merging the scripts + README section; no deploy/release step is
required beyond the normal git merge.

## Open Questions

- None blocking. Future follow-up (out of scope here): publish to PyPI so
  `pip install vllm-cli` becomes the primary path and these scripts become a
  thin convenience wrapper instead of the only install method.
