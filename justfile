default: gen-check

# regenerate all plugin manifests from plugin.meta.toml + harness.toml
gen:
    uv run harness-kit gen

# fail (exit 1) if any generated manifest is stale
gen-check:
    uv run --locked harness-kit gen --check

# run the test suite
test:
    uv run --locked pytest

# fail if a pre-rename repo name appears in a live file
check-names:
    bash scripts/check-no-old-name.sh

# validate marketplace plugin manifests via Claude Code CLI
plugin-validate:
    #!/usr/bin/env bash
    set -euo pipefail
    command -v claude >/dev/null 2>&1 || {
        echo "Missing prerequisite 'claude'. Install via: npm install -g @anthropic-ai/claude-code" >&2
        exit 1
    }
    claude plugin validate .

# run static hygiene and marketplace parity checks
static-checks:
    #!/usr/bin/env bash
    set -euo pipefail
    users_prefix='/Use''rs/'
    status=0
    git grep -nE "${users_prefix}[[:alnum:]_.-]+" -- ':!.github' || status=$?
    case "$status" in
        0) echo "::error::Absolute personal paths found (see above) — public-repo scrub rule" >&2; exit 1 ;;
        1) echo "No absolute personal paths found." ;;
        *) echo "::error::personal-path scan failed (exit $status)" >&2; exit "$status" ;;
    esac

    just check-names

    needle='skill''smith'
    status=0
    git grep -niE "$needle" -- ':!.github/workflows/ci.yml' || status=$?
    case "$status" in
        0) echo "::error::private-tooling reference found while it is still private" >&2; exit 1 ;;
        1) echo "No private-tooling references found." ;;
        *) echo "::error::private-tooling scan failed (exit $status)" >&2; exit "$status" ;;
    esac

    fail=0
    status=0
    grep -nE '\{\{|TBD|<TODO' README.md || status=$?
    case "$status" in
        0) echo "::error::Unfilled placeholder found in README.md" >&2; fail=1 ;;
        1) echo "No placeholders in README.md." ;;
        *) echo "::error::README.md placeholder scan failed (exit $status)" >&2; exit "$status" ;;
    esac

    if [ -d docs ]; then
        status=0
        grep -rnE '\{\{|TBD|<TODO' docs --exclude-dir=templates || status=$?
        case "$status" in
            0) echo "::error::Unfilled placeholder found in docs/" >&2; fail=1 ;;
            1) echo "No placeholders in docs/." ;;
            *) echo "::error::docs/ placeholder scan failed (exit $status)" >&2; exit "$status" ;;
        esac
    fi
    if [ "$fail" -ne 0 ]; then
        exit "$fail"
    fi

    python3 - <<'PY'
    import json
    import pathlib
    import sys
    from collections import Counter

    plugin_dirs = {p.name for p in pathlib.Path("plugins").iterdir() if p.is_dir()}
    data = json.loads(pathlib.Path(".claude-plugin/marketplace.json").read_text())

    manifest_name_list = [p["name"] for p in data["plugins"]]
    if len(manifest_name_list) != len(set(manifest_name_list)):
        dupes = sorted(n for n, c in Counter(manifest_name_list).items() if c > 1)
        print("Duplicate plugin names in marketplace.json:", dupes)
        sys.exit(1)
    manifest_names = set(manifest_name_list)

    only_dirs = plugin_dirs - manifest_names
    only_manifest = manifest_names - plugin_dirs

    if only_dirs or only_manifest:
        if only_dirs:
            print("Dirs missing from marketplace.json:", sorted(only_dirs))
        if only_manifest:
            print("Manifest entries missing a plugins/ dir:", sorted(only_manifest))
        sys.exit(1)

    print("OK: plugin dirs and marketplace.json entries match:", sorted(plugin_dirs))
    PY

all: gen-check test check-names

# Run local CI parity checks for the current OS (override via LOCAL_CI_OS_OVERRIDE=Linux|Darwin; pass --dry-run to preview)
[group('workflow')]
[positional-arguments]
ci-local *args:
    #!/usr/bin/env bash
    set -euo pipefail
    dry_run=0
    for arg in "$@"; do
        case "$arg" in
            --dry-run) dry_run=1 ;;
            *) echo "Unknown option for ci-local: $arg (supported: --dry-run)" >&2; exit 2 ;;
        esac
    done
    raw_os="${LOCAL_CI_OS_OVERRIDE:-$(uname -s)}"
    case "$raw_os" in
        Darwin|darwin|macOS|macos) target_os="macos" ;;
        Linux|linux)               target_os="linux" ;;
        *) echo "Unsupported OS for ci-local: ${raw_os}" >&2; exit 1 ;;
    esac
    echo "[ci-local] target_os=${target_os} (portable suite)"
    if [ "$dry_run" -eq 0 ]; then
        command -v uv >/dev/null 2>&1 || { echo "Missing prerequisite 'uv'. Install via: brew install uv" >&2; exit 1; }
        command -v claude >/dev/null 2>&1 || { echo "Missing prerequisite 'claude'. Install via: npm install -g @anthropic-ai/claude-code" >&2; exit 1; }
    fi
    steps=(gen-check test plugin-validate static-checks)
    for step in "${steps[@]}"; do
        echo "[ci-local] -> just ${step}"
        if [ "$dry_run" -eq 0 ]; then
            just "$step"
        fi
    done
