# install-script Specification

## Purpose
Defines the one-line remote bootstrap installer scripts that fetch, verify prerequisites for, and install vllm-cli into an isolated per-user environment on Linux/macOS and Windows. TBD: expand with additional context as the capability evolves.

## Requirements

### Requirement: One-line remote bootstrap
The system SHALL provide bootstrap scripts (`install.sh` for Linux/macOS,
`install.ps1` for Windows) at the repository root that can be fetched
directly from the GitHub repository with a single command (`wget`, `curl`,
or PowerShell's `Invoke-WebRequest`/`iwr`) and executed to install vllm-cli.

#### Scenario: Fetch and run on Linux/macOS
- **WHEN** a user runs `curl -fsSL <raw-url-to-install.sh> | bash` (or the
  equivalent `wget -qO- <raw-url> | bash`) on a Linux or macOS machine
- **THEN** the script downloads and executes without requiring the user to
  separately clone the repository first

#### Scenario: Fetch and run on Windows
- **WHEN** a user runs
  `iwr <raw-url-to-install.ps1> | iex` in PowerShell on Windows
- **THEN** the script downloads and executes without requiring the user to
  separately clone the repository first

### Requirement: Prerequisite verification and installation
The installer SHALL verify that required prerequisites (`git`, Python
>= 3.9) are present, and SHALL attempt to install any that are missing using
an available platform package manager (apt/dnf/pacman/brew on Linux/macOS;
winget/choco on Windows) before proceeding.

#### Scenario: Prerequisite already satisfied
- **WHEN** the installer checks for `git` and a Python interpreter
  >= 3.9 and both are already present
- **THEN** the installer proceeds directly to the source fetch step without
  attempting any package-manager install

#### Scenario: Missing prerequisite with an available package manager
- **WHEN** `git` is not found and a supported package manager (e.g. `brew`)
  is available on the machine
- **THEN** the installer installs `git` via that package manager and
  continues

#### Scenario: Missing prerequisite with no available package manager
- **WHEN** a required prerequisite is missing and no supported package
  manager is found
- **THEN** the installer stops, prints an error naming the missing
  prerequisite and a manual-install instruction, and exits with a non-zero
  status

### Requirement: Isolated installation
The installer SHALL clone the `halertpsc/ai-tool` repository and install
vllm-cli and its declared dependencies into a dedicated Python virtual
environment under a fixed per-user install directory, without modifying the
user's system or site Python packages.

#### Scenario: Fresh install
- **WHEN** no prior install directory exists for the current user
- **THEN** the installer creates the install directory, clones the
  repository into it, creates a virtual environment inside it, and installs
  vllm-cli plus its dependencies into that virtual environment

#### Scenario: System packages untouched
- **WHEN** the installer completes successfully
- **THEN** no packages are installed into the system/site Python
  environment outside the dedicated virtual environment

### Requirement: Command available on PATH
After a successful install, the `vllm-cli` command SHALL be runnable from
any new shell session without the user manually activating the virtual
environment.

#### Scenario: Run immediately after install
- **WHEN** a user opens a new terminal/shell session after a successful
  install and runs `vllm-cli --help`
- **THEN** the command runs and prints CLI help output

### Requirement: Idempotent re-run updates existing install
Running the installer again on a machine with an existing vllm-cli install
SHALL update that install (pull the latest source and reinstall) rather than
failing, duplicating, or leaving the environment in a broken state.

#### Scenario: Re-run after prior successful install
- **WHEN** the installer is run on a machine where the install directory and
  virtual environment already exist from a previous successful install
- **THEN** the installer pulls the latest changes into the existing clone,
  reinstalls vllm-cli and its dependencies into the existing virtual
  environment, and reports the resulting installed version

### Requirement: Clear failure reporting
The installer SHALL exit with a non-zero status and print a message
identifying which step failed and why whenever any step (prerequisite
install, clone/pull, venv creation, package install, PATH setup) does not
complete successfully.

#### Scenario: Failure during package install
- **WHEN** the `pip install` step fails (e.g., network error)
- **THEN** the installer stops, prints an error message identifying the pip
  install step as the point of failure, and exits with a non-zero status
