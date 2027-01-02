#!/usr/bin/env bash
# Builds what stands beside `blood` in a release, so that a package can name Rust crates: cargo-blood and blood-rustc, for x86-64 Linux.
# In AlmaLinux 8, so that they run with glibc 2.28 as the compiler does. The toolchain of rust-toolchain.toml comes from this machine's rustup.
# Usage: rust-tools.sh <folder for rust-tools-linux-x86_64.tar.gz>. Needs docker.
set -euo pipefail
mkdir -p "$1"; out=$(cd "$1" && pwd)
cd "$(dirname "$0")/../.."
# The image that the fork builds its compiler with.
image=$(sed -nE 's/^ *image=(almalinux:8@sha256:[0-9a-f]{64})$/\1/p' blood-fork/tools/prepare-almalinux8-sysroot.sh | head -n 1)
[[ -n $image ]] || { echo "rust-tools: the fork names no image of AlmaLinux 8" >&2; exit 1; }
sysroot=$(rustc --print sysroot)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir "$work/target" "$work/cargo"
# On NixOS the programs of a toolchain start from there.
nix=(); if [[ -d /nix/store ]]; then nix=(-v /nix:/nix:ro); fi
docker run --rm "${nix[@]}" -v "$PWD:/src:ro" -v "$sysroot:$sysroot:ro" -e SYSROOT="$sysroot" -v "$work:/work" -e OWNER="$(id -u):$(id -g)" "$image" bash -euo pipefail -c '
    trap "chown -R $OWNER /work" EXIT
    dnf install -y -q --setopt=install_weak_deps=False gcc > /dev/null
    export PATH=$SYSROOT/bin:$PATH CARGO_HOME=/work/cargo CARGO_TARGET_DIR=/work/target RUSTC_WRAPPER= LD_LIBRARY_PATH=$SYSROOT/lib
    export CARGO_PROFILE_RELEASE_OPT_LEVEL=3 CARGO_PROFILE_RELEASE_INCREMENTAL=false CARGO_PROFILE_RELEASE_STRIP=debuginfo
    cd /src && cargo build --release --locked -p blood-rustc --bin blood-rustc --bin cargo-blood'
tar -C "$work/target/release" --owner=0 --group=0 --numeric-owner --mode=0755 -czf "$out/rust-tools-linux-x86_64.tar.gz" blood-rustc cargo-blood
echo "rust-tools: $out/rust-tools-linux-x86_64.tar.gz"
