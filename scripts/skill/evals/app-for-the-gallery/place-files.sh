#!/usr/bin/env bash
# Puts the case's files and the prepared Python into the run's empty folder.
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
if [ -d "$here/files" ]; then cp -R "$here/files/." .; fi
cp -R "$here/../py" py
grep -l "#!.*/py/bin/python" py/bin/* | while read -r script; do
  sed -i.bak "1s|^#!.*/py/bin/|#!$PWD/py/bin/|" "$script"
  rm "$script.bak"
done
