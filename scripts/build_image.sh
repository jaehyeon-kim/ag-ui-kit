#!/usr/bin/env bash
# Builds the image of the web chat from a wheel of this commit.
#
#   scripts/build_image.sh <tag> [wheel]
#
# Without a wheel it builds one. publish.yml passes the wheel that it then uploads to PyPI,
# so the image never waits for PyPI and holds the same files. PLATFORM=linux/amd64 builds for
# another platform than that of this computer.
set -euo pipefail

tag=$1
wheel=${2:-}
root=$(cd "$(dirname "$0")/.." && pwd)
context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT

if [ -n "$wheel" ]; then
  cp "$wheel" "$context/"
else
  uv build --quiet --directory "$root" --wheel --out-dir "$context"
fi
uv export --quiet --directory "$root" --frozen --no-dev --extra gallery --group image \
  --no-emit-project --no-hashes --output-file "$context/requirements.txt" > /dev/null
mkdir -p "$context/shop"
cp "$root"/docker/{shop_agent,serve_shop}.py "$context/shop/"
cp -R "$root/examples" "$context/examples"
# What a run of an example leaves behind
find "$context/examples" \( -name __pycache__ -o -name .nicegui -o -name .env \) -prune \
  -exec rm -rf {} +
cp "$root"/docker/{healthcheck.py,shop-assistant,LICENSES.md} "$context/"
docker build ${PLATFORM:+--platform "$PLATFORM"} --file "$root/docker/Dockerfile" \
  --tag "$tag" "$context"
