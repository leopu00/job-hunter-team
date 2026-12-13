#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────
# Job Hunter Team — Pre-release version consistency check
#
# Verifies that the git tag matches the root package and every Tauri 2
# application metadata field.
#
# Usage:
#   scripts/check-release-version.sh [TAG]
#
# TAG resolution order:
#   1. First positional argument
#   2. $GITHUB_REF_NAME (set by GitHub Actions)
#   3. git describe --exact-match --tags HEAD
#
# Exit codes:
#   0  versions aligned
#   1  no tag resolvable
#   2  tag format invalid (expected vX.Y.Z[-prerelease])
#   3  version mismatch
# ──────────────────────────────────────────────────────────────────
set -euo pipefail

error() { echo "[check-release-version] ERROR: $*" >&2; }
info()  { echo "[check-release-version] $*"; }

TAG="${1:-${GITHUB_REF_NAME:-}}"
if [ -z "$TAG" ] && git rev-parse --git-dir >/dev/null 2>&1; then
  TAG="$(git describe --exact-match --tags HEAD 2>/dev/null || true)"
fi

if [ -z "$TAG" ]; then
  error "no tag provided (pass as first arg, set GITHUB_REF_NAME, or tag HEAD)"
  exit 1
fi

if [[ ! "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]]; then
  error "tag '$TAG' does not match the expected format 'vX.Y.Z' (optional '-prerelease' suffix)"
  exit 2
fi

TAG_VERSION="${TAG#v}"

if [ -n "${JHT_RELEASE_ROOT:-}" ]; then
  ROOT="$JHT_RELEASE_ROOT"
elif git rev-parse --show-toplevel >/dev/null 2>&1; then
  ROOT="$(git rev-parse --show-toplevel)"
else
  ROOT="$(cd "$(dirname "$0")/.." && pwd)"
fi

read_version() {
  local file="$1"
  if [ ! -f "$file" ]; then
    error "missing $file"
    return 1
  fi
  awk -F'"' '/^[[:space:]]*"version"[[:space:]]*:/ {print $4; exit}' "$file"
}

ROOT_PKG="$ROOT/package.json"
TAURI_CONFIG="$ROOT/desktop/src-tauri/tauri.conf.json"
TAURI_CARGO="$ROOT/desktop/src-tauri/Cargo.toml"

# Ogni componente che può finire in un artefatto segue la versione della
# release. tests/js è intenzionalmente escluso: è un runner interno, non viene
# distribuito. Le voci `desktop/app-payload/...` sono cadute con l'albero
# (#177): era il residuo dell'app Electron, e allineargli le versioni teneva in
# vita la manutenzione di qualcosa che nessuno buildava.
VERSIONED_PACKAGES=(
  package.json
  web/package.json
  cli/package.json
  cli/wizard/package.json
  shared/package.json
  shared/cron/package.json
  e2e/package.json
  desktop/package.json
)

# Pagine che mostrano la versione senza poter importare il package.json al
# build time, quindi la portano scritta.
PAYLOAD_VERSION_FILES=(
  web/app/\(protected\)/cron/page.tsx
  web/app/\(protected\)/setup/page.tsx
)

STABLE_SOURCE_ASSERTIONS=(
  'scripts/install.sh|BRANCH="${JHT_BRANCH:-production}"'
  'scripts/install.sh|export JHT_IMAGE="$IMAGE"'
  "scripts/install.ps1|else { 'production' }"
  'scripts/install.ps1|$env:JHT_IMAGE = $Image'
  'scripts/jht-wrapper.sh|${JHT_BRANCH:-production}'
  "scripts/jht-wrapper.ps1|else { 'production' }"
)

ROOT_VERSION="$(read_version "$ROOT_PKG")"
TAURI_CONFIG_VERSION="$(read_version "$TAURI_CONFIG")"
TAURI_CARGO_VERSION="$(awk -F'"' '/^version[[:space:]]*=/ {print $2; exit}' "$TAURI_CARGO")"
RUNTIME_PIN_TOOL="$ROOT/scripts/runtime_image_pin.py"
RUNTIME_PIN_MANIFEST="$ROOT/release/runtime-image.v1.json"
CONTAINER_IMAGE="$(python3 "$RUNTIME_PIN_TOOL" --manifest "$RUNTIME_PIN_MANIFEST" show --field image_ref)"

info "tag:      $TAG (version $TAG_VERSION)"
info "root:     $ROOT_VERSION  ($ROOT_PKG)"
info "tauri:    $TAURI_CONFIG_VERSION  ($TAURI_CONFIG)"
info "cargo:    $TAURI_CARGO_VERSION  ($TAURI_CARGO)"
info "container: $CONTAINER_IMAGE"

mismatch=0
if [ "$ROOT_VERSION" != "$TAG_VERSION" ]; then
  error "root package.json version ($ROOT_VERSION) does not match tag ($TAG_VERSION)"
  mismatch=1
fi
if [ "$TAURI_CONFIG_VERSION" != "$TAG_VERSION" ]; then
  error "Tauri config version ($TAURI_CONFIG_VERSION) does not match tag ($TAG_VERSION)"
  mismatch=1
fi
if [ "$TAURI_CARGO_VERSION" != "$TAG_VERSION" ]; then
  error "Tauri Cargo version ($TAURI_CARGO_VERSION) does not match tag ($TAG_VERSION)"
  mismatch=1
fi

for relative in "${VERSIONED_PACKAGES[@]}"; do
  package_file="$ROOT/$relative"
  package_version="$(read_version "$package_file")"
  if [ "$package_version" != "$TAG_VERSION" ]; then
    error "$relative version ($package_version) does not match tag ($TAG_VERSION)"
    mismatch=1
  fi

  lock_file="$(dirname "$package_file")/package-lock.json"
  if [ -f "$lock_file" ]; then
    lock_versions="$(node - "$lock_file" <<'NODE'
const lock = require(process.argv[2]);
process.stdout.write(`${lock.version ?? ""}\t${lock.packages?.[""]?.version ?? ""}`);
NODE
)"
    lock_version="${lock_versions%%$'\t'*}"
    lock_root_version="${lock_versions#*$'\t'}"
    if [ "$lock_version" != "$TAG_VERSION" ] || [ "$lock_root_version" != "$TAG_VERSION" ]; then
      error "${lock_file#"$ROOT/"} versions ($lock_version / $lock_root_version) do not match tag ($TAG_VERSION)"
      mismatch=1
    fi
  fi
done

if ! python3 "$RUNTIME_PIN_TOOL" --manifest "$RUNTIME_PIN_MANIFEST" \
    verify-tree --root "$ROOT" --version "$TAG_VERSION"; then
  error "runtime image consumers do not match the immutable release manifest"
  mismatch=1
fi

for relative in "${PAYLOAD_VERSION_FILES[@]}"; do
  if ! grep -Fq "$TAG_VERSION" "$ROOT/$relative"; then
    error "$relative does not expose payload version $TAG_VERSION"
    mismatch=1
  fi
done

# A new installation counts itself on the file of ITS release: an installer left on the old number would count there.
if ! grep -Fxq "INSTALL_COUNT_VERSION=\"$TAG_VERSION\"" "$ROOT/scripts/install.sh"; then
  error "scripts/install.sh does not count its installations on release $TAG_VERSION (INSTALL_COUNT_VERSION)"
  mismatch=1
fi

for assertion in "${STABLE_SOURCE_ASSERTIONS[@]}"; do
  relative="${assertion%%|*}"
  expected="${assertion#*|}"
  if ! grep -Fq "$expected" "$ROOT/$relative"; then
    error "$relative does not use the stable production source or enforce JHT_IMAGE"
    mismatch=1
  fi
done

if ! cmp -s "$ROOT/scripts/install.sh" "$ROOT/web/public/install.sh"; then
  error "web/public/install.sh drifted from scripts/install.sh"
  mismatch=1
fi
if ! cmp -s "$ROOT/scripts/install.ps1" "$ROOT/web/public/install.ps1"; then
  error "web/public/install.ps1 drifted from scripts/install.ps1"
  mismatch=1
fi
if ! grep -Fq "## [$TAG_VERSION]" "$ROOT/CHANGELOG.md"; then
  error "CHANGELOG.md has no release section for $TAG_VERSION"
  mismatch=1
fi

if [ "$mismatch" -ne 0 ]; then
  error "align component, lock, Tauri and container versions before tagging"
  exit 3
fi

info "OK — all versions aligned with tag $TAG"
