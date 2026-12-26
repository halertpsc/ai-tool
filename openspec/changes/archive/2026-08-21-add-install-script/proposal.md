## Why

vllm-cli is only installable today by manually cloning the repo and running
`pip install`, which requires the user to already know Python/git tooling and
several manual steps. Most CLI tools distributed from GitHub (and not yet on
PyPI) offer a one-line bootstrap (`curl ... | bash` / `iwr ... | iex`) that
fetches the source and installs it with all dependencies in one shot. Adding
that lowers the barrier for new users and gives us a consistent, repeatable
install path we can also use in docs and onboarding.

## What Changes

- Add `install.sh`, a POSIX shell script for Linux/macOS that can be fetched
  with `wget`/`curl` and piped to `bash` (or downloaded and run directly).
- Add `install.ps1`, a PowerShell script for Windows with the same behavior,
  runnable via `iwr <url> | iex` or downloaded and executed directly.
- Both scripts:
  - Verify/install prerequisites (git, Python >= 3.9), failing with a clear
    message and remediation hint when a prerequisite can't be satisfied
    automatically.
  - `git clone` (or `git pull` if already present) `halertpsc/ai-tool` into a
    dedicated install directory (`~/.vllm-cli` / `$env:LOCALAPPDATA\vllm-cli`).
  - Create a dedicated Python virtual environment inside that install
    directory (isolated from the user's system/site Python packages).
  - `pip install` the package (and its declared dependencies) into that venv.
  - Install a `vllm-cli` launcher on the user's `PATH` (a wrapper script/shim
    that invokes the venv's interpreter) so `vllm-cli` works from any shell
    without activating the venv.
  - Support being re-run to update an existing install in place (pull latest,
    reinstall into the same venv) and print the installed version at the end.
  - Exit non-zero with an actionable error message on failure at any step.
- Document the one-line install commands (wget/curl for Linux/macOS, `iwr`
  for Windows) in `README.md`.

## Capabilities

### New Capabilities
- `install-script`: Downloadable bootstrap scripts (`install.sh`, `install.ps1`)
  that fetch the vllm-cli source from GitHub, verify/install prerequisites,
  create an isolated venv, install the package and its dependencies into it,
  and expose the `vllm-cli` command on the user's `PATH`.

### Modified Capabilities
(none — existing CLI behavior and specs are unaffected by this change)

## Impact

- New files at repo root: `install.sh`, `install.ps1`.
- `README.md`: add a "Quick install" section with the one-line commands.
- No changes to `vllm_cli/` source, `pyproject.toml`, or existing specs.
- New runtime dependency for users: `git` must be available (or installed by
  the script) to clone the repo, since the package is not published to PyPI.
