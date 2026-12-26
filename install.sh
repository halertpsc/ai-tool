#!/usr/bin/env bash
# Bootstrap installer for vllm-cli (Linux/macOS).
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.sh | bash
#   wget -qO- https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.sh | bash
#
# Safer alternative (download, inspect, then run):
#   curl -fsSL -o install.sh https://raw.githubusercontent.com/halertpsc/ai-tool/main/install.sh
#   bash install.sh
set -euo pipefail

REPO_URL="https://github.com/halertpsc/ai-tool.git"
INSTALL_DIR="${VLLM_CLI_INSTALL_DIR:-$HOME/.vllm-cli}"
SRC_DIR="$INSTALL_DIR/src"
VENV_DIR="$INSTALL_DIR/venv"
BIN_DIR="$HOME/.local/bin"
LAUNCHER="$BIN_DIR/vllm-cli"
MIN_PY_MAJOR=3
MIN_PY_MINOR=9

log() { printf '\033[1;34m[install]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[install] warning:\033[0m %s\n' "$*" >&2; }
die() {
  printf '\033[1;31m[install] failed at: %s\033[0m\n' "$1" >&2
  printf '%s\n' "$2" >&2
  exit 1
}

# --- 1.2 Detect OS / package manager -----------------------------------
PKG_MANAGER=""
detect_pkg_manager() {
  if command -v brew >/dev/null 2>&1; then
    PKG_MANAGER="brew"
  elif command -v apt-get >/dev/null 2>&1; then
    PKG_MANAGER="apt-get"
  elif command -v dnf >/dev/null 2>&1; then
    PKG_MANAGER="dnf"
  elif command -v pacman >/dev/null 2>&1; then
    PKG_MANAGER="pacman"
  else
    PKG_MANAGER=""
  fi
}

install_pkg() {
  # $1 = package name to install
  local pkg="$1"
  if [ -z "$PKG_MANAGER" ]; then
    return 1
  fi
  log "Installing '$pkg' via $PKG_MANAGER..."
  case "$PKG_MANAGER" in
    brew)
      brew install "$pkg"
      ;;
    apt-get)
      sudo apt-get update -y && sudo apt-get install -y "$pkg"
      ;;
    dnf)
      sudo dnf install -y "$pkg"
      ;;
    pacman)
      sudo pacman -Sy --noconfirm "$pkg"
      ;;
  esac
}

# --- 1.3 Ensure git -------------------------------------------------------
ensure_git() {
  if command -v git >/dev/null 2>&1; then
    return
  fi
  log "git not found."
  if ! install_pkg git; then
    die "git prerequisite" \
      "git is required but was not found, and no supported package manager (brew/apt-get/dnf/pacman) is available. Install git manually (see https://git-scm.com/downloads) and re-run this script."
  fi
  command -v git >/dev/null 2>&1 || die "git prerequisite" "git installation via $PKG_MANAGER did not put 'git' on PATH."
}

# --- 1.4 Ensure Python >= 3.9 ---------------------------------------------
PYTHON_BIN=""
python_is_new_enough() {
  "$1" -c "import sys; sys.exit(0 if sys.version_info >= ($MIN_PY_MAJOR, $MIN_PY_MINOR) else 1)" >/dev/null 2>&1
}

find_python() {
  local candidate
  for candidate in python3.13 python3.12 python3.11 python3.10 python3.9 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && python_is_new_enough "$candidate"; then
      PYTHON_BIN="$(command -v "$candidate")"
      return 0
    fi
  done
  return 1
}

ensure_python() {
  if find_python; then
    return
  fi
  log "No Python >= ${MIN_PY_MAJOR}.${MIN_PY_MINOR} found."
  if ! install_pkg python3; then
    die "python prerequisite" \
      "Python >= ${MIN_PY_MAJOR}.${MIN_PY_MINOR} is required but was not found, and no supported package manager (brew/apt-get/dnf/pacman) is available. Install Python ${MIN_PY_MAJOR}.${MIN_PY_MINOR}+ manually (see https://www.python.org/downloads/) and re-run this script."
  fi
  find_python || die "python prerequisite" "Python installation via $PKG_MANAGER did not produce a usable Python >= ${MIN_PY_MAJOR}.${MIN_PY_MINOR} on PATH."
}

# --- 1.5 Fetch source (clone or update) -----------------------------------
fetch_source() {
  mkdir -p "$INSTALL_DIR"
  if [ -d "$SRC_DIR/.git" ]; then
    log "Existing install found, updating source in $SRC_DIR..."
    git -C "$SRC_DIR" pull --ff-only || die "git pull" "Failed to update existing checkout at $SRC_DIR. Resolve manually (e.g. check for local changes) and re-run."
  else
    log "Cloning $REPO_URL into $SRC_DIR..."
    git clone "$REPO_URL" "$SRC_DIR" || die "git clone" "Failed to clone $REPO_URL. Check your network connection and that the repository URL is correct."
  fi
}

# --- 1.6 Create venv -------------------------------------------------------
create_venv() {
  if [ -x "$VENV_DIR/bin/python" ]; then
    log "Using existing virtual environment at $VENV_DIR."
    return
  fi
  log "Creating virtual environment at $VENV_DIR..."
  "$PYTHON_BIN" -m venv "$VENV_DIR" || die "venv creation" "Failed to create a virtual environment at $VENV_DIR using $PYTHON_BIN."
}

# --- 1.7 Install package into venv ----------------------------------------
install_package() {
  log "Installing vllm-cli and its dependencies into the virtual environment..."
  "$VENV_DIR/bin/pip" install --upgrade pip setuptools wheel >/dev/null || die "pip install" "Failed to upgrade pip/setuptools/wheel in $VENV_DIR."
  "$VENV_DIR/bin/pip" install --upgrade "$SRC_DIR" || die "pip install" "Failed to install vllm-cli from $SRC_DIR into $VENV_DIR."
}

# --- 1.8 Launcher shim ------------------------------------------------------
write_launcher() {
  mkdir -p "$BIN_DIR"
  cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
exec "$VENV_DIR/bin/vllm-cli" "\$@"
EOF
  chmod +x "$LAUNCHER" || die "launcher setup" "Failed to make $LAUNCHER executable."
}

# --- 1.9 PATH check ---------------------------------------------------------
check_path() {
  case ":${PATH}:" in
    *":$BIN_DIR:"*)
      ;;
    *)
      warn "$BIN_DIR is not on your PATH."
      warn "Add it by appending this line to your shell profile (~/.bashrc, ~/.zshrc, etc.):"
      warn "  export PATH=\"$BIN_DIR:\$PATH\""
      ;;
  esac
}

main() {
  detect_pkg_manager
  ensure_git
  ensure_python
  fetch_source
  create_venv
  install_package
  write_launcher
  check_path

  local installed_version
  installed_version="$("$VENV_DIR/bin/vllm-cli" --version 2>/dev/null || echo unknown)"
  log "Installed vllm-cli ($installed_version) into $INSTALL_DIR"
  log "Command available at: $LAUNCHER"
  log "Run 'vllm-cli --help' to get started (open a new shell first if PATH was just updated)."
}

main "$@"
