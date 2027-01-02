#!/usr/bin/env bash
# Completes a release: the two archives of the compiler and the Rust tools are in the folder, and this adds what installs them, the
# notes and the sums. Needs blood-fork/.
# Usage: pack.sh <tag> <folder>
set -euo pipefail
tag=$1 dist=$(cd "$2" && pwd)
cd "$(dirname "$0")/../.."
[[ $tag =~ ^v([0-9]+\.[0-9]+\.[0-9]+)-rust\.[0-9]+$ ]] || { echo "pack: \`$tag\` is no tag of a release" >&2; exit 1; }
version=${BASH_REMATCH[1]}
for file in "blood-$version-linux-x86_64.tar.gz" "blood-$version-windows-x86_64.zip" rust-tools-linux-x86_64.tar.gz; do
    [[ -s $dist/$file ]] || { echo "pack: there is no $file" >&2; exit 1; }
done
for file in install.sh install.ps1 notes.md; do sed "s/@TAG@/$tag/g; s/@VERSION@/$version/g" ".github/release/$file" > "$dist/$file"; done
cp blood-fork/tools/install/install.sh "$dist/blood-install.sh"
cp blood-fork/tools/install/install.ps1 "$dist/blood-install.ps1"
(cd "$dist" && rm -f SHA256SUMS.txt && sums=$(sha256sum -- *) && echo "$sums" | tee SHA256SUMS.txt)
