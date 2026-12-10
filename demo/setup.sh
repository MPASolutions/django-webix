#!/usr/bin/env bash
# Creates demo/.venv with uv, installs django-webix from this checkout with its dependencies,
# migrates demo/db.sqlite3, loads the sample data and, without DJANGO_WEBIX_DEMO_FONTAWESOME, downloads
# Font Awesome Free into demo/.vendor. Run through `make demo-setup`; docs/demo_and_tests.rst explains every step.
#
# django-dal and django-filtersmerger come from local clones when they exist (DJANGO_DAL_PATH and
# DJANGO_FILTERSMERGER_PATH, by default next to this repository, as tox expects them), otherwise from
# the git repositories listed in the dev extra of pyproject.toml.
set -euo pipefail

DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(dirname "$DEMO_DIR")"
VENV_PYTHON="$DEMO_DIR/.venv/bin/python"
FONTAWESOME_VERSION="6.4.2"
FONTAWESOME_DIR="$DEMO_DIR/.vendor/fontawesome"

DJANGO_DAL_PATH="${DJANGO_DAL_PATH:-$REPO_DIR/../django-dal}"
DJANGO_FILTERSMERGER_PATH="${DJANGO_FILTERSMERGER_PATH:-$REPO_DIR/../django-filtersmerger}"
DJANGO_DAL_GIT="git+ssh://git@gitlab.mpasol.it:11222/devel/django-dal.git"
DJANGO_FILTERSMERGER_GIT="git+ssh://git@gitlab.mpasol.it:11222/devel/django-filtersmerger.git"

install_from_clone_or_git() {
    local name="$1" clone="$2" url="$3" variable="$4"
    if [ -f "$clone/setup.py" ] || [ -f "$clone/pyproject.toml" ]; then
        echo "== $name from $clone"
        uv pip install --python "$VENV_PYTHON" -e "$clone"
        return
    fi
    echo "== $name from $url"
    if ! uv pip install --python "$VENV_PYTHON" "$name @ $url"; then
        echo >&2
        echo "  Missing: $name (no clone in $clone and $url is not reachable)" >&2
        echo "  Fix:     clone it in $clone or set $variable to a clone, then run make demo-setup again" >&2
        exit 1
    fi
}

echo "== virtualenv in $DEMO_DIR/.venv"
uv venv --allow-existing --python 3.12 "$DEMO_DIR/.venv"

# first: django-webix requires django-filtersmerger>=26.8.0, which PyPI does not have
install_from_clone_or_git django-dal "$DJANGO_DAL_PATH" "$DJANGO_DAL_GIT" DJANGO_DAL_PATH
install_from_clone_or_git django-filtersmerger "$DJANGO_FILTERSMERGER_PATH" "$DJANGO_FILTERSMERGER_GIT" \
    DJANGO_FILTERSMERGER_PATH

echo "== django-webix and the demo requirements"
# the requirements file names the package as "-e ..": paths are relative to the demo folder
(cd "$DEMO_DIR" && uv pip install --python "$VENV_PYTHON" --reinstall-package django-webix -r requirements.txt)

# a virtualenv made before django-webix shipped its own django_user_agents module can still hold the original
# django-user-agents package, which hides that module
if ! "$VENV_PYTHON" -c "import django_user_agents.parsers" 2>/dev/null; then
    echo "== removing the original django-user-agents, replaced by the module of django-webix"
    uv pip uninstall --python "$VENV_PYTHON" django-user-agents user-agents
    (cd "$DEMO_DIR" && uv pip install --python "$VENV_PYTHON" --reinstall-package django-webix -e ..)
fi

if [ -n "${DJANGO_WEBIX_DEMO_FONTAWESOME:-}" ]; then
    echo "== Font Awesome from $DJANGO_WEBIX_DEMO_FONTAWESOME"
elif [ -f "$FONTAWESOME_DIR/css/all.min.css" ]; then
    echo "== Font Awesome Free in $FONTAWESOME_DIR"
else
    echo "== Font Awesome Free $FONTAWESOME_VERSION into $FONTAWESOME_DIR"
    echo "   License: icons CC BY 4.0, fonts SIL OFL 1.1, code MIT (https://fontawesome.com/license/free)"
    download="$(mktemp -d)"
    curl -fsSL "https://registry.npmjs.org/@fortawesome/fontawesome-free/-/fontawesome-free-$FONTAWESOME_VERSION.tgz" \
        -o "$download/fontawesome.tgz"
    tar -xzf "$download/fontawesome.tgz" -C "$download"
    mkdir -p "$FONTAWESOME_DIR"
    cp -r "$download/package/css" "$download/package/webfonts" "$download/package/LICENSE.txt" "$FONTAWESOME_DIR/"
    rm -rf "$download"
fi

echo "== database"
"$VENV_PYTHON" "$DEMO_DIR/manage.py" migrate --no-input

echo "== sample data"
"$VENV_PYTHON" "$DEMO_DIR/manage.py" demo_data

echo
echo "Done. The demo needs Webix PRO: Webix Standard (GPL) lacks parts that django-webix uses."
if [ -f "${DJANGO_WEBIX_DEMO_WEBIX:-}/skins/compact.min.css" ]; then
    echo "  Webix from $DJANGO_WEBIX_DEMO_WEBIX. Run: make demo"
else
    echo "  export DJANGO_WEBIX_DEMO_WEBIX=/path/to/webix/codebase"
    echo "  make demo"
fi
