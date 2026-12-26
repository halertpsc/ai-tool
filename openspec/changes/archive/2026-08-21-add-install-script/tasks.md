## 1. install.sh (Linux/macOS)

- [x] 1.1 Scaffold `install.sh` at repo root: `set -euo pipefail`, define
      install dir (`~/.vllm-cli`), src dir, venv dir, repo URL, and a
      `log`/`die` helper that prints the failing step name on error.
- [x] 1.2 Detect OS/package manager (apt, dnf, pacman, brew) for later
      prerequisite installation steps.
- [x] 1.3 Check for `git`; if missing, install via detected package manager
      or `die` with a manual-install hint if none is available.
- [x] 1.4 Check for a Python interpreter >= 3.9; if missing, install via
      detected package manager or `die` with a manual-install hint.
- [x] 1.5 Clone `halertpsc/ai-tool` into `<install-dir>/src` if not already
      present; if present, `git pull` instead (update path).
- [x] 1.6 Create the venv at `<install-dir>/venv` if it doesn't exist (using
      the verified Python interpreter).
- [x] 1.7 `pip install --upgrade` the package from `<install-dir>/src` into
      the venv; `die` naming the pip-install step on failure.
- [x] 1.8 Write a `vllm-cli` launcher shim into `~/.local/bin` (create the
      dir if needed) that execs `<install-dir>/venv/bin/vllm-cli "$@"`.
- [x] 1.9 Detect whether `~/.local/bin` is on `PATH`; if not, print a
      one-line manual export instruction (do not silently fail).
- [x] 1.10 On success, print the installed version (`vllm-cli --version`
      run through the venv) and the install directory path.

## 2. install.ps1 (Windows)

- [x] 2.1 Scaffold `install.ps1` at repo root: `$ErrorActionPreference =
      'Stop'`, define install dir (`$env:LOCALAPPDATA\vllm-cli`), src dir,
      venv dir, repo URL, and a helper function that reports the failing
      step name before rethrowing/exiting non-zero.
- [x] 2.2 Check for `git`; if missing, attempt install via `winget` or
      `choco` (whichever is available), else exit with a manual-install hint.
- [x] 2.3 Check for a Python interpreter >= 3.9 on `PATH` (`py -3` /
      `python`); if missing, attempt install via `winget`/`choco`, else exit
      with a manual-install hint.
- [x] 2.4 Clone `halertpsc/ai-tool` into `<install-dir>\src` if not already
      present; if present, `git pull` instead (update path).
- [x] 2.5 Create the venv at `<install-dir>\venv` if it doesn't exist.
- [x] 2.6 `pip install --upgrade` the package from `<install-dir>\src` into
      the venv; exit non-zero naming the pip-install step on failure.
- [x] 2.7 Write a `vllm-cli.cmd` (and/or `.ps1`) launcher shim into a
      per-user bin directory that execs
      `<install-dir>\venv\Scripts\vllm-cli.exe %*`.
- [x] 2.8 Add that bin directory to the current user's `PATH` environment
      variable (persisted via the registry/`setx`-equivalent) if not already
      present, and note that a new shell session is needed to pick it up.
- [x] 2.9 On success, print the installed version and the install directory
      path.

## 3. Idempotency and error handling

- [x] 3.1 Verify both scripts detect an existing install (src + venv
      present) and take the update path instead of re-cloning/recreating.
- [x] 3.2 Verify both scripts exit non-zero with a message naming the
      specific failing step for: missing prerequisite + no package manager,
      clone/pull failure, venv creation failure, pip install failure.

## 4. Documentation

- [x] 4.1 Add a "Quick install" section to `README.md` with the one-line
      `curl`/`wget` command for Linux/macOS and `iwr ... | iex` command for
      Windows, plus the safer "download then run" alternative for each.
- [x] 4.2 Document the install/venv location, how to update (re-run the
      script), and how to uninstall (remove the install directory and the
      launcher shim / PATH entry).

## 5. Manual verification

- [ ] 5.1 Run `install.sh` end-to-end on a clean Linux (or macOS) machine/
      container with no prior git/venv install; confirm `vllm-cli --help`
      works in a fresh shell afterward.
      NOTE: not run on a real Linux/macOS machine (none available in this
      session). A syntax check (`bash -n`) passed, and a smoke test in an
      isolated fake `$HOME` confirmed git-clone/prereq-detection logic works;
      it failed only at the pip step because this dev box's Python produces
      a Windows-style `venv/Scripts` layout, not the `venv/bin` layout real
      Linux/macOS produces — expected given the host, not a script bug.
      Needs a real run on Linux/macOS before first release.
- [ ] 5.2 Re-run `install.sh` on that same machine and confirm it updates
      in place without error.
      NOTE: blocked on 5.1 (no Linux/macOS machine available this session).
- [x] 5.3 Run `install.ps1` end-to-end on a clean Windows machine/VM with no
      prior install; confirm `vllm-cli --help` works in a fresh PowerShell
      session afterward.
      Ran for real on this Windows machine (not a clean VM, but no prior
      vllm-cli install existed): cloned to `%LOCALAPPDATA%\vllm-cli`, created
      the venv, installed vllm-cli, added the launcher dir to user PATH.
      `vllm-cli --help` and `--version` both ran successfully via the
      installed launcher. This run surfaced and fixed a real bug (see below).
- [x] 5.4 Re-run `install.ps1` on that same machine and confirm it updates
      in place without error.
      Re-ran after the fix; took the update path (`git pull` = "Already up
      to date", reused the existing venv, reinstalled the package) and
      exited 0 cleanly.
