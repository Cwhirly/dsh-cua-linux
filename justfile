# Development recipes. `just check` is the fast local gate.
set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

python := env_var_or_default("PYTHON", "python3")

# List recipes.
default:
    @just --list

# Format Python, JavaScript/JSON and Nix.
fmt: py-fmt js-fmt nix-fmt

py-fmt:
    ruff format helper tests tools

js-fmt:
    prettier --write "**/*.mjs" "**/*.json"

nix-fmt:
    nixfmt flake.nix

# Check formatting without writing files.
fmt-check: py-fmt-check js-fmt-check nix-fmt-check

py-fmt-check:
    ruff format --check helper tests tools

js-fmt-check:
    prettier --check "**/*.mjs" "**/*.json"

nix-fmt-check:
    nixfmt --check flake.nix

# Check formatting, Python lint and workflow syntax.
lint: fmt-check
    ruff check helper tests tools
    actionlint .github/workflows/*.yml

# Run the Python unit tests.
test:
    GSETTINGS_BACKEND=memory PYTHONPATH=helper {{python}} -m unittest discover -s tests -t .

# Check the helper against an installed DeepSeek Harness protocol package.
contract:
    PYTHON={{python}} node tests/contract.mjs

# Fast local gate.
check: lint test

# Full gate; needs a DSH installation for the protocol contract.
verify: check contract

# Check Conventional Commit subjects in a range.
commit-msg range="HEAD~1..HEAD":
    {{python}} tools/check_commit_msg.py --range "{{range}}"

# Enable the repository commit-message hook for this clone.
hooks:
    git config core.hooksPath .githooks
