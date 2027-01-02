#!/bin/sh
# Installs this release beside an official Blood, never over it: each release in ~/.blood-rust/<tag>, the one installed
# last in ~/.blood-rust/bin. BLOOD_RUST_HOME is another place than ~/.blood-rust. Linux.
set -eu
repo=chris-husse-official/blood.contact
tag=@TAG@
version=${tag#v}; version=${version%%-*}
home=${BLOOD_RUST_HOME:-$HOME/.blood-rust}
case "$(uname -sm)" in
    "Linux x86_64") platform=linux-x86_64 ;;
    *) echo "no compiler for $(uname -sm): there are linux-x86_64 and windows-x86_64" >&2; exit 1 ;;
esac
archive=blood-$version-$platform.tar.gz
# What a package needs that names Rust crates: it has to lie beside the compiler.
tools=rust-tools-$platform.tar.gz
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
for file in "$archive" "$tools" SHA256SUMS.txt blood-install.sh; do
    curl -fsSL --proto '=https' --retry 3 -o "$tmp/$file" "https://github.com/$repo/releases/download/$tag/$file"
done
grep "  $tools\$" "$tmp/SHA256SUMS.txt" > "$tmp/tools.sum"
(cd "$tmp" && sha256sum -c tools.sum > /dev/null) || { echo "$tools is not the file of the release $tag" >&2; exit 1; }
# Blood's own installer checks the sums, unpacks and tries the compiler.
mkdir -p "$home"
sh "$tmp/blood-install.sh" --repo "$repo" --version "$version" --archive "$tmp/$archive" --checksums "$tmp/SHA256SUMS.txt" \
    --root "$home/$tag" > "$tmp/log" 2>&1 || { cat "$tmp/log" >&2; exit 1; }
tar -xzf "$tmp/$tools" -C "$home/$tag/default/"
[ ! -e "$home/bin" ] || [ -L "$home/bin" ] || { echo "$home/bin is not a link, so it stays as it is" >&2; exit 1; }
rm -f "$home/bin"; ln -s "$tag/bin" "$home/bin"
echo "$("$home/bin/blood" --version)"
echo "installed: $home/bin/blood ($tag)"
echo "  export PATH=\"$home/bin:\$PATH\""
