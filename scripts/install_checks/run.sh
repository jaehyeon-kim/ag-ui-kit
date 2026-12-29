#!/usr/bin/env bash
# Installs the core and each extra alone, each in an empty environment inside the given
# folder, and runs its check. The second argument is a wheel to install in place of the
# repository. Usage: bash scripts/install_checks/run.sh <folder> [<wheel>]
set -euo pipefail

folder=$1
package=.
[ $# -lt 2 ] || package=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
cd "$(dirname "$0")/../.."
extras=$(python3 -c "import tomllib; print(' '.join(tomllib.load(open('pyproject.toml', 'rb'))['project']['optional-dependencies']))")
for name in core $extras; do
  echo "== $name"
  spec="$package"
  [ "$name" = core ] || spec="$package[$name]"
  uv venv --quiet --clear --python 3.12 "$folder/$name"
  uv pip install --quiet --python "$folder/$name" "$spec"
  "$folder/$name/bin/python" -I "scripts/install_checks/check_$name.py"
done

# The commands of the plain install, as a new user's first ones
"$folder/core/bin/ag-ui-kit" --help > /dev/null
"$folder/core/bin/ag-ui-kit" widgets table > /dev/null
echo "Every install works"
