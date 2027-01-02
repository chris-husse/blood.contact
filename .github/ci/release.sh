#!/usr/bin/env bash
# A release as a reader has it, before anybody can: installs it by the command on the page, and with that compiler uses a crate, tests
# every example, and builds and tests the site, which is then in landing_page/dist. Run by .github/workflows/release.yml.
# Installs into a home of its own. Needs what the action `setup` installs, Rust, xvfb and Mesa; no compiler.
# Usage: RELEASE=<tag> release.sh <folder that pack.sh has completed>
set -euo pipefail
dist=$(cd "$1" && pwd)
cd "$(dirname "$0")/../.."
: "${RELEASE:?the tag of the release}"
export RELEASE
home=$(mktemp -d); trap 'rm -rf "$home"' EXIT
# It is not published yet, so `curl` takes its files from the folder. Nothing else about the command is different.
real=$(command -v curl)
mkdir "$home/path"
cat > "$home/path/curl" <<END
#!/usr/bin/env bash
words=()
for word in "\$@"; do
    case \$word in
        https://github.com/chris-husse-official/blood.contact/releases/download/$RELEASE/*) words+=("file://$dist/\${word##*/}") ;;
        =https) words+=(=https,file) ;;
        *) words+=("\$word") ;;
    esac
done
exec "$real" "\${words[@]}"
END
chmod +x "$home/path/curl"
(cd "$home" && HOME=$home PATH=$home/path:$PATH RELEASE_TEST=1 bash -euo pipefail "$OLDPWD/examples/start/commands.sh" < /dev/null)
toolchain=$home/.blood-rust/$RELEASE/default
export BLOOD_COMPILER=$home/.blood-rust/bin/blood BLOOD_STD_STORE=$toolchain/std-store BLOOD_RUST_TOOLS=$toolchain
[[ -e $BLOOD_STD_STORE/sysroot.k2 ]] || { echo "release: $RELEASE has no std store in $BLOOD_STD_STORE" >&2; exit 1; }
# A package with a crate, with nothing of this repository or of this script: the tools are found beside the compiler.
git archive HEAD examples/crates | tar -x -C "$home"
said=$(cd "$home/examples/crates" && env -u BLOOD_STD_STORE -u BLOOD_RUST_TOOLS "$BLOOD_COMPILER" run < /dev/null)
diff examples/crates/expected/main.txt - <<< "$said"
echo "release: a crate works"
examples=$(just examples)
for name in $examples; do just example "$name"; done
just site
echo "release: $RELEASE has passed"
