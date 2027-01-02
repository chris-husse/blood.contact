# `just check` while you work, `just port <crate>` when you work on a crate, `just verify` before a push.

set positional-arguments
# As by itself, but bash: `sh` is dash on some systems, which has no `<<<`.
set shell := ["bash", "-cu"]

root := justfile_directory()

# The Blood compiler of `blood-fork/`, and the std store that this very binary has built.
blood := absolute_path(env("BLOOD_COMPILER", root / "logs/blood-core3"))
export BLOOD_STD_STORE := absolute_path(env("BLOOD_STD_STORE", root / "logs/std-core3"))

# Blood's databases of the test packages, and what is known about their last runs. Each compiler has its own, as the
# identity of ours says nothing about `compiler/rustimport/`: see omc/bin/blood.sh.
work := root / "target/e2e" / file_name(blood)

# The recipes change directory, so they use these two: a relative path on the command line, as in `just work=logs/x full`,
# means one from the directory of this justfile.
blood_path := absolute_path(blood)
work_path := absolute_path(work)

# Where `_suite` finds the test packages.
suites := root / "e2e"

_default:
    @just --list --unsorted

# The gates, as omc/config.yaml means them: the compiler, every library and package (`build`), then the fast tests
# (`check`), then everything (`verify`). With arguments, a partial run: the recipe that they name.
build:
    omc/bin/build

check *ARGS:
    omc/bin/check "$@"

verify *ARGS:
    omc/bin/verify "$@"

# Our own bridge crates, each with its package and the others that import it. `rust` has the smallest case of everything
# that the bridge can do, `kinds` is made by a program, `kept` and `told` have marks that hold for a whole crate, and `unnamed` has no
# names of its own for the collections of values. The gates test the bridge with these alone.
own := "
rust rust rust/refused e2e/plugin e2e/wasm
kinds e2e/kinds
kept e2e/kept e2e/refused-kept
told e2e/told
unnamed e2e/unnamed
"

# Our own projects that name Rust crates, those of `rust/imports/crates`: one with two packages, whose tests the gates run,
# and those with uses that Blood refuses.
imports := "rust/imports"
refused-imports := "rust/imports/refused rust/imports/refused-methods rust/imports/refused-paths rust/imports/clash"

# Bridges to crates of others, beside those with a directory at the root. `just port <package>` runs them, no gate does.
others := "
rope rope refused-rope
tokenize tokenize
speed speed
net net refused-net
aio aio refused-aio
web web
rx regex refused-regex
generic generic refused-generic
containers containers refused-containers
json json
sql sql
formats formats refused-formats
"

# Whether our own crates are built as drafts: without optimization, and only what has changed since the last time. An edit
# takes seconds then. `verify` sets 0: what it tests is optimized, as `cargo blood build` makes it for everybody.
export BLOOD_DRAFT := env("BLOOD_DRAFT", "1")

# A cache for what the bridge crates depend on: see `CACHE` in driver/src/main.rs.
export BLOOD_RUSTC_CACHE := env("BLOOD_RUSTC_CACHE", shell("command -v kache || true"))

# The compiler looks for `cargo-blood` beside itself, and ours lies elsewhere.
export BLOOD_RUST_TOOLS := env("BLOOD_RUST_TOOLS", root / "target/release")

# Build the Rust libraries and views of our own packages
rust: _tools
    #!/usr/bin/env bash
    set -euo pipefail
    # Each crate has a target directory of its own, as cargo lets only one build at a time into one.
    while read -r crate packages; do
        if [[ -n $crate ]]; then echo "$crate $(for package in $packages; do printf '%s ' "{{root}}/$package/rust-out"; done)"; fi
    done <<< "{{own}}" | sed 's/ *$//' | xargs -P 8 -L 1 "{{just_executable()}}" --justfile "{{justfile()}}" _bridge
    cd "{{root}}/{{imports}}"
    said=$("{{blood_path}}" rust < /dev/null 2>&1) || { printf 'imports: FAILED\n%s\n' "$said"; exit 1; }

_bridge crate +outs:
    #!/usr/bin/env bash
    set -euo pipefail
    crate=$1; shift
    if [[ -d {{root}}/$crate/bridge ]]; then cd "{{root}}/$crate/bridge"; select=(); else cd "{{root}}/conformance"; select=(-p "$crate"); export CARGO_TARGET_DIR="{{root}}/conformance/target/bridges/$crate"; fi
    outs=(); for out in "$@"; do outs+=(--out "$out"); done
    if [[ $BLOOD_DRAFT == 1 ]]; then
        export CARGO_PROFILE_RELEASE_INCREMENTAL=true
        # The suites of other crates can have a lot to compute.
        if awk 'NF { print $1 }' <<< "{{own}}" | grep -qx "$crate"; then export CARGO_PROFILE_RELEASE_OPT_LEVEL=0; fi
    fi
    said=$("{{root}}/target/release/cargo-blood" blood build "${select[@]}" "${outs[@]}" 2>&1) || { printf '%s: FAILED\n%s\n' "$crate" "$said"; exit 1; }
    # What the driver says about the crate; not cargo's progress.
    grep -vE '^ +(Compiling|Finished|Locking|Adding|Downloading|Downloaded|Blocking|Updating) ' <<< "$said" || true

# `blood check` of our own packages, also of what no test uses. The tests find what it has compiled.
packages:
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    { awk -v root="{{root}}" 'NF { print root "/" $2 }' <<< "{{own}}"; echo "{{root}}/{{imports}}"; } \
      | xargs -P 6 -I{} "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" _checked {}

_checked dir:
    #!/usr/bin/env bash
    set -euo pipefail
    cd "$1"
    # The name of the database in `_suite`.
    db=$(basename "$1"); if [[ -d $1/bridge ]]; then db=port-$db; fi
    said=$("{{blood_path}}" check --db "{{work_path}}/$db-x64" < /dev/null 2>&1) || { printf '%s: FAILED: blood check\n%s\n' "$(basename "$1")" "$said"; exit 1; }

# The tests of the driver and the tools, all files at once, of what puts code on the website, and of `tools/same.py`
driver-tests:
    #!/usr/bin/env bash
    set -euo pipefail
    cd "{{root}}"
    # For the crates that they build, not for the tests, which are built before it is set.
    if [[ $BLOOD_DRAFT == 1 ]]; then draft=(env CARGO_PROFILE_RELEASE_OPT_LEVEL=0); else draft=(); fi
    # The driver's library of rustc, as `cargo test` has it. Users get it from `cargo-blood`.
    export LD_LIBRARY_PATH="$(rustc --print sysroot)/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    cargo test --release --no-run --message-format json 2> /dev/null \
      | python3 -c 'import json, os, sys; [print(os.path.dirname(m["manifest_path"]), m["executable"]) for m in map(json.loads, sys.stdin) if m.get("executable") and m["profile"]["test"]]' \
      | "${draft[@]}" xargs -P 8 -L 1 bash -c 'cd "$0"; said=$("$1" 2>&1) || { printf "%s: FAILED\n%s\n" "$1" "$said"; exit 1; }; printf "%s: %s\n" "$(basename "$1")" "$(grep "^test result" <<< "$said")"'
    for tests in landing_page/tools/test_*.py tools/test_*.py; do said=$(python3 -I "$tests" 2>&1) || { printf '%s: FAILED\n%s\n' "$tests" "$said"; exit 1; }; echo "$tests: $(tail -1 <<< "$said")"; done

# What the website shows and nobody has accepted yet: each piece of code, the text beside it, and the command to accept it
site-review:
    @python3 -I "{{root}}/landing_page/tools/lock.py" review

# Accept one of them, when you have read both and the text fits: `just site-accept '<reference>' "<why the text fits the code>"`
site-accept *WORDS:
    @python3 -I "{{root}}/landing_page/tools/lock.py" accept "$@"

# Take out an entry of references.lock that nothing on the website uses any more
site-drop *WORDS:
    @python3 -I "{{root}}/landing_page/tools/lock.py" drop "$@"

# Stops if anything is open, or if code is on the website without a reference to a tested file
site-check:
    @python3 -I "{{root}}/landing_page/tools/lock.py" check

# Build the website twice, compare the two, and test it in Firefox: what its job in the pipeline runs
site:
    #!/usr/bin/env bash
    set -euo pipefail
    cd "{{root}}"; source omc/bin/blood.sh
    # The first is landing_page/dist, the second is made in a copy without anything that a build has left. Only what goes into a
    # build is shared: the compiler pair, the Rust toolchain and the crates that cargo has downloaded. Each has its own `target/`
    # of cargo, its own databases and its own cache of Blood, and none has a cache of rustc: one of both would hide a difference.
    # In a folder of its own, as Blood takes no cache inside of a checkout.
    made=$(mktemp -d); trap 'rm -rf "$made"' EXIT
    mkdir "$made/copy"
    git ls-files -z --cached --others --exclude-standard -- ':!blood-fork' | while IFS= read -rd '' file; do if [[ -e $file ]]; then printf '%s\0' "$file"; fi; done \
      | tar -c --null -T - | tar -x -C "$made/copy"
    built() {
        local begin=$SECONDS
        BLOOD_CACHE_DIR=$made/cache-$1 BLOOD_RUSTC_CACHE="" RUSTC_WRAPPER="" "$2/landing_page/build.sh" > "$made/log-$1" 2>&1 || { echo "site: build $1 FAILED"; return 1; }
        echo "site: build $1 took $((SECONDS - begin)) s"
    }
    built 1 "$PWD" & first=$!; built 2 "$made/copy" & second=$!
    failed=(); wait $first || failed+=(1); wait $second || failed+=(2)
    if ((${#failed[@]})); then
        # Most stop for the same reason, and that is said once.
        if ((${#failed[@]} == 2)) && cmp -s "$made/log-1" "$made/log-2"; then echo "site: both say:"; failed=(1); fi
        for one in "${failed[@]}"; do echo "site: build $one:"; cat "$made/log-$one"; done; exit 1
    fi
    if ! diff -r landing_page/dist "$made/copy/landing_page/dist"; then
        # The log has to be enough, as on GitHub the second build is gone with the machine: each file that differs, around the first byte that does.
        (cd landing_page/dist; find . -type f -print0) | while IFS= read -rd '' file; do
            pair=("landing_page/dist/$file" "$made/copy/landing_page/dist/$file")
            if [[ ! -e ${pair[1]} ]] || cmp -s "${pair[@]}"; then continue; fi
            # With one the beginning of the other, it is the end of the shorter one.
            at=$({ cmp -l "${pair[@]}" 2> /dev/null || true; } | awk 'NR == 1 { print $1 - 1 }'); at=${at:-$(stat -c %s "${pair[@]}" | sort -n | head -1)}
            echo "site: $file differs from byte $at on:"
            for one in "${pair[@]}"; do echo "$(stat -c %s "$one") bytes, sha256 $(sha256sum < "$one")"; od -A d -t x1z -j $((at > 32 ? at - 32 : 0)) -N 96 "$one"; done
        done
        trap - EXIT; echo "site: FAILED: two builds of the same files differ. The second is in $made/copy/landing_page/dist"; exit 1
    fi
    echo "site: both builds are the same, $(find landing_page/dist -type f | wc -l) files"
    landing_page/test.sh

# Measure the speeds that the website shows and write landing_page/speed.toml: on a machine that does nothing else, as it refuses a load above 2.
# It measures the compiler of `blood-fork/` at the commit that is recorded, and no other
site-speed:
    @cd "{{root}}" && python3 -I landing_page/tools/speed.py measure "{{just_executable()}}" --justfile "{{justfile()}}" work="{{work_path}}"

_tools:
    cargo build --release

# `blood check` of our part of the compiler, as the released Blood compiles it, with a database of this worktree
fork-check:
    mkdir -p "{{root}}/target/blood-db"
    cd "{{root}}/blood-fork" && ~/.blood/bin/blood check compiler/rustimport --db "{{root}}/target/blood-db/check"

# These start compilers of their own, and `kinds` uses all cores beside them: the limit only ends what hangs
# The tests of our part of the compiler, with the compiler that is made of it
fork-tests:
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{root}}/target/blood-db"
    cd "{{root}}/blood-fork"
    said=$(nice -n 10 "{{blood_path}}" test --dev --timeout 120 --db "{{root}}/target/blood-db/fork-tests" compiler/rustimport < /dev/null 2>&1) || { printf 'fork-tests: FAILED\n%s\n' "$said"; exit 1; }
    printf 'fork-tests: %s\n' "$(tail -n 1 <<< "$said")"

_library crate package:
    cd conformance && "{{root}}/target/release/cargo-blood" blood build -p {{crate}} --out "{{root}}/e2e/{{package}}/rust-out"

# Our own suites with `--dev`, every function compiled by the x64 backend
[parallel]
test: (_suites "x64") refused _imported-once

# No feature falls, and no test of the bridge is lost: after `test` has passed. `kinds` is made by a program
_ratchet: _port-tool
    cd "{{root}}" && target/release/port features && target/release/port ratchet rust e2e/kept e2e/told e2e/unnamed {{imports}}

# What of Rust works from Blood: checks features.toml, or shows a part of it: `just features status=no crate=tantivy`, `just features type.slice`
features *WORDS: _port-tool
    cd "{{root}}" && target/release/port features "$@"

# `test`, and our own suites compiled by LLVM, without and with optimization
[parallel]
full: test (_suites "debug") (_suites "release") (_plugin "debug") (_plugin "release")

_suites mode:
    #!/usr/bin/env bash
    set -euo pipefail
    just() { "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" "$@"; }
    export -f just; export mode=$1
    { echo "{{own}}"; echo "project {{imports}}"; } | awk -v root="{{root}}" 'NF { dir = name = $2; sub("/?[^/]*$", "", dir); sub(".*/", "", name); print name, root "/" dir }' | xargs -P 32 -L 1 bash -c 'just _suite "$0" "$mode" "$1"'

# The suites of one crate, when you work on it: `just port indexmap`, or with `full` in all three modes. No gate runs them
port crate how="x64": _tools
    #!/usr/bin/env bash
    set -euo pipefail
    just() { "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" "$@"; }
    case $2 in x64) modes=x64 ;; full) modes="x64 debug release" ;; *) echo "port: \`$2\` is neither \`x64\` nor \`full\`"; exit 1 ;; esac
    line=$(awk -v package="$1" 'NF && $2 == package' <<< "{{others}}")
    dirs=() refused=()
    if [[ -d {{root}}/$1/bridge && $1 != rust ]]; then
        outs=("{{root}}/$1/rust-out")
        if [[ $1 == indexmap ]]; then outs+=("{{root}}/e2e/maps/rust-out" "{{root}}/e2e/refused-maps/rust-out"); refused+=(refused-maps); fi
        # Of a crate that has a line in `others` too, the refused uses belong to that one.
        if [[ -z $line && -d {{root}}/e2e/refused-$1 ]]; then outs+=("{{root}}/e2e/refused-$1/rust-out"); refused+=("refused-$1"); fi
        just _bridge "$1" "${outs[@]}"
        dirs+=("$1")
        for mode in $modes; do just _port "$1" "$mode"; done
        if [[ $1 == indexmap ]]; then dirs+=(e2e/maps); for mode in $modes; do just _suite maps "$mode"; done; fi
    fi
    if [[ -n $line ]]; then
        read -r bridge packages <<< "$line"
        outs=(); for package in $packages; do outs+=("{{root}}/e2e/$package/rust-out"); if [[ $package == refused-* ]]; then refused+=("$package"); fi; done
        just _bridge "$bridge" "${outs[@]}"
        dirs+=("e2e/$1")
        for mode in $modes; do just _suite "$1" "$mode"; done
        # What serde makes of a Blood value, against what it makes of the same type in Rust, in every format
        if [[ $1 == formats ]]; then (cd "{{root}}/conformance" && cargo test --quiet --release -p formats -p heap); fi
    fi
    if ((${#dirs[@]} == 0)); then echo "port: there is no crate \`$1\`. \`just ports\` lists them"; exit 1; fi
    for package in "${refused[@]}"; do just _refused "e2e/$package"; done
    cd "{{root}}" && target/release/port ratchet "${dirs[@]}"

# What compiles now moves from `missing/` to `src/`, and `ratchet.tests` has the stage of each test. No gate runs them.
# The tests of a crate that is imported as it is, in `tests/imports/<crate>`: none may come less far than before
import crate: _tools
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ ! -e {{root}}/tests/imports/$1/package.blood ]]; then echo "import: there is no package \`tests/imports/$1\`"; exit 1; fi
    # As a user has it: what the x64 backend cannot do, LLVM does.
    unset BLOOD_DEV_STRICT BLOOD_DEV_STATS
    export BLOOD_DEV_BACKEND=x64
    cd "{{root}}"
    nice -n 10 target/release/port import "tests/imports/$1" "{{blood_path}}" "{{work_path}}/import-$1"

# The names that `just port` takes
ports:
    @{ for bridge in "{{root}}"/*/bridge/Cargo.toml; do basename "$(dirname "$(dirname "$bridge")")"; done | grep -vx rust; awk 'NF { print $2 }' <<< "{{others}}"; } | sort -u

# The names that `just example` takes
examples:
    @shopt -s nullglob; for example in "{{root}}"/examples/*/; do basename "$example"; done

# Whether an example has a test, in `src/` or where `blood new` puts it, beside package.blood: for `just example` and for the list of jobs
[no-exit-message]
_tested example:
    @grep -rqs --include='*.blood' '^[[:space:]]*test "' "{{root}}/examples/$1/src" || grep -qs '^[[:space:]]*test "' "{{root}}/examples/$1"/*.blood || { echo "examples/$1/src/ has no test, and no file beside package.blood has one"; exit 1; }

# Build, test and run one project of `examples/`: `just example borrowing`. With `accept`, what the compiler and the program say now goes into its `expected/`
example name how="test": _tools
    #!/usr/bin/env bash
    set -euo pipefail
    just() { "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}/examples" "$@"; }
    fail() { printf 'example %s: FAILED: %s\n' "$name" "$1"; exit 1; }
    name=$1 how=$2 dir="{{root}}/examples/$1" out="{{work_path}}/examples/$1"
    if [[ ! $name =~ ^[A-Za-z0-9_-]+$ || ! -d $dir ]]; then echo "example: there is no \`$name\`. \`just examples\` lists them"; exit 1; fi
    if [[ $how != test && $how != accept ]]; then echo "example: \`$how\` is neither \`test\` nor \`accept\`"; exit 1; fi
    just _tested "$name"
    mkdir -p "$out"
    # The files of the example that are in git or could be, and what is in them.
    files() { cd "{{root}}" && git ls-files -z --cached --others --exclude-standard -- "examples/$name" | xargs -0 sha256sum 2>&1 || true; }
    (files) > "$out/before"
    # Compares `expected/$1.txt` with the file $2, or writes it.
    compared=()
    expect() {
        compared+=("expected/$1.txt")
        if [[ $how == accept ]]; then mkdir -p "$dir/expected"; cp "$2" "$dir/expected/$1.txt"; echo "example $name: wrote expected/$1.txt"; return; fi
        diff -u --label "expected/$1.txt" --label "what is said now" "$dir/expected/$1.txt" "$2" 2>&1 || fail "expected/$1.txt is not what is said now. If it should be: just example $name accept"
    }

    outs=("$dir/rust-out"); if [[ -d $dir/refused ]]; then outs+=("$dir/refused/rust-out"); fi
    if [[ -d $dir/bridge ]]; then just _bridge "examples/$name" "${outs[@]}"; fi
    just _checked "$dir"
    just _suite "$name" x64 "{{root}}/examples" | tee "$out/tests"
    grep -qE ': [1-9][0-9]* tests passed' "$out/tests" || fail "no test has run"

    cd "$dir"
    "{{blood_path}}" build --db "$out/db" -o "$out/main" < /dev/null
    "$out/main" < /dev/null > "$out/main.txt" || { cat "$out/main.txt"; fail "its program fails"; }
    cat "$out/main.txt"
    if [[ -e expected/main.txt ]]; then expect main "$out/main.txt"
    else echo "example $name: nothing compares what the program says, as there is no expected/main.txt. To have one: mkdir -p examples/$name/expected; touch examples/$name/expected/main.txt; just example $name accept"; fi

    if [[ -d refused ]]; then
        for source in refused/src/*.blood; do
            [[ $(basename "$source" .blood) =~ ^[a-z0-9_]+$ ]] || fail "\`$(basename "$source")\`: only small letters, digits and \`_\`"
        done
        just _refused "examples/$name/refused"
        # The kind and the sentence of each refusal, without the stage, the place, the hint and the loan that stand behind it: `move_too_soon.blood` has it in `expected/move-too-soon.txt`.
        said=$(cd refused && "{{blood_path}}" check --db "{{work_path}}/examples/examples-$name-refused" < /dev/null 2>&1) || true
        for source in refused/src/*.blood; do
            file=$(basename "$source" .blood)
            sed -nE "/^\[[a-z]+\] (rejected|unsupported) [a-z_]+: .* (at|\(in) src\/$file\.blood:/{
                s/^\[[a-z]+\] //; s/ (at|\(in) src\/$file\.blood:.*//; s/ \([A-Za-z0-9_.:]+\)$//
                s/ — finish using \`[^\`]*\` first( or \`[^\`]*\` it)?$//; s/ \(borrowed at expr [0-9]+\)$//; p}" <<< "$said" > "$out/refused.txt"
            if grep -E ' \(| — ' "$out/refused.txt"; then fail "$file.blood: it is not known where the sentence ends"; fi
            expect "${file//_/-}" "$out/refused.txt"
        done
    fi

    # What nobody compares could be wrong, and the website shows it.
    while IFS= read -r file; do
        if [[ " ${compared[*]} " == *" $file "* ]]; then continue; fi
        grep -rqF --include='*.blood' "\"$file\"" src || fail "nothing compares $file"
        if [[ $how == accept ]]; then echo "example $name: $file is not written: a test in src/ compares it, so change it by hand"; fi
    done < <(if [[ -d expected ]]; then find expected -type f | sort; fi)

    if [[ -e commands.sh ]]; then
        homes=$(mktemp -d); trap 'rm -rf "$homes"' EXIT
        # A reader has the compiler as `blood`, and the website puts the tag of the linked release for $RELEASE.
        mkdir -p "$out/bin"; ln -sfn "{{blood_path}}" "$out/bin/blood"
        release=$(python3 -I "{{root}}/landing_page/tools/facts.py" release)
        typed() { mkdir "$homes/$1"; (cd "$homes/$1" && HOME=$PWD PATH="$out/bin:$PATH" RELEASE=$release bash -euo pipefail "$dir/commands.sh" < /dev/null); }
        typed here || fail "commands.sh"
    fi
    if [[ $how == test ]]; then (files) | diff "$out/before" - || fail "it has changed its own files"; fi
    echo "example $name: ok"

# Write `upstream.tests`: what the crate tests itself, in the version that its port.toml names. Fetches and runs them
port-list crate: _port-tool
    cd "{{root}}" && target/release/port list "{{crate}}" "{{work_path}}/port-{{crate}}"

# Look whether every test of the crate has its translation or a reason for none, without running anything
port-check crate: _port-tool
    cd "{{root}}" && target/release/port check "{{crate}}"

# Write docs/coverage.md
coverage: _port-tool
    cd "{{root}}" && target/release/port coverage

_port-tool:
    cargo build --release --quiet -p port

# The tests in `src/`, and with the x64 backend also what the others are stopped by.
_port crate mode: (_suite crate mode root)
    #!/usr/bin/env bash
    set -euo pipefail
    # Without a port.toml the tests are ours, not the crate's.
    if [[ $2 == x64 && -e {{root}}/$1/port.toml ]]; then
        cd "{{root}}"
        target/release/port check "$1"
        BLOOD_DEV_BACKEND=x64 BLOOD_DEV_STRICT=1 target/release/port pending "$1" "{{blood_path}}" "{{work_path}}/port-$1"
    fi

# Runs one package's tests. Each package and mode has a database of its own, so they can run at the same time.
_suite package mode dir=suites:
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    # A port and a package of `e2e/` can have the same name.
    db="{{work_path}}/$1-$2"; if [[ -d $3/$1/bridge ]]; then db="{{work_path}}/port-$1-$2"; fi
    stats="$db.stats"
    unset BLOOD_DEV_STRICT BLOOD_DEV_STATS
    export BLOOD_DEV_BACKEND=llvm
    flag=--dev
    case $2 in
        x64) export BLOOD_DEV_BACKEND=x64 BLOOD_DEV_STRICT=1 BLOOD_DEV_STATS="$stats"; rm -f "$stats" "$stats.images" ;;
        release) flag=--release ;;
    esac
    # Its tests wait for each other in calls of Rust, and each of them keeps a thread of the pool: as many as Rust has there.
    if [[ $1 == crossbeam-channel ]]; then export BLOOD_THREADS=128; fi
    cd "$3/$1"
    start=$(date +%s%N)
    status=0
    # `sql` takes as long as all others side by side: they let it go first.
    first=(nice -n 10)
    if [[ $1 == sql ]]; then first=(); fi
    said=$("${first[@]}" "{{blood_path}}" test $flag --db "$db" < /dev/null 2>&1) || status=$?
    ms=$((($(date +%s%N) - start) / 1000000))
    if ((status)); then
        printf '%s %s: FAILED (exit %s)\n%s\n' "$1" "$2" "$status" "$said"
        exit 1
    fi
    ran=$(sed -nE 's/^ok .*executed=([0-9]+) .*/\1/p' <<< "$said")
    if [[ $2 == x64 ]]; then
        # Strict mode refuses a run without x64, but not single functions that LLVM has compiled.
        # A package with more than 512 tests has an image for each 512, and a line of its own for each.
        used=$(cat "$stats.images" 2> /dev/null) || true
        sum=$(awk '{ split("", v); for (i = 1; i <= NF; i++) if (split($i, kv, "=") == 2) v[kv[1]] = kv[2]
                     direct += v["direct_roots"]; roots += v["roots"]; if (v["backend"] != "x64" || v["companion"] != "0") other = 1 }
                   END { print direct + 0, roots + 0, other + 0 }' <<< "$used")
        if [[ $sum != "$ran $ran 0" ]]; then
            printf '%s x64: FAILED: the %s tests pass, but not everything was compiled by the x64 backend\n%s\n' "$1" "$ran" "${used:-no statistics: another backend was used}"
            exit 1
        fi
    fi
    printf '%s %s: %s tests passed in %s ms\n' "$1" "$2" "$ran" "$ms"

# A library of Blood's in a program in C: a trap fails the call, and ends the program inside a closure that Rust calls
_plugin mode:
    #!/usr/bin/env bash
    set -euo pipefail
    out="{{work_path}}/plugin-$1"
    mkdir -p "$out"
    flag=
    if [[ $1 == release ]]; then flag=--release; fi
    cd "{{root}}/e2e/plugin"
    said=$("{{blood_path}}" build $flag --db "$out/db" --emit cdylib --emit-header "$out/plugin.h" pluginapp -o "$out/libplugin.so" < /dev/null 2>&1) || { printf 'plugin %s: FAILED\n%s\n' "$1" "$said"; exit 1; }
    cc -I"$out" plugin.c -o "$out/host" -L"$out" -lplugin -Wl,-rpath,"$out"
    said=$("$out/host" < /dev/null 2>&1) || { printf 'plugin %s: FAILED\n%s\n' "$1" "$said"; exit 1; }
    if [[ $said != *$'\nok' || $said == *'still running'* ]]; then printf 'plugin %s: FAILED\n%s\n' "$1" "$said"; exit 1; fi
    printf 'plugin %s: ok\n' "$1"

# Every kind of value in every other one, in all places where one crosses: works, or is refused with a reason
kinds depth="2" shards="all/8" modes="x64": _tools
    nice -n 19 python3 e2e/kinds/run.py --driver target/release/cargo-blood --blood "{{blood_path}}" --work "{{work_path}}/kinds" --depth {{depth}} --shards {{shards}} --modes {{modes}}

# Write the suite `kinds` anew, after a change of its generator or of what is refused. Run `kinds` first: what it refuses need not be tried again
kinds-quick: _tools
    nice -n 19 python3 e2e/kinds/run.py --driver target/release/cargo-blood --blood "{{blood_path}}" --work "{{work_path}}/quick" --quick --refused "{{work_path}}/kinds/refused.tsv"

# Compare what our own packages of refused uses expect Blood to refuse with what it refuses, by file, line and error code,
# and those with a `messages.txt` by every word
refused:
    @tr ' ' '\n' <<< "{{own}} {{refused-imports}}" | grep -E 'refused|clash' | xargs -P 16 -I{} "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" _refused {}

_refused package:
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    cd "{{root}}/$1"
    # Without a network cargo adds advice to its errors, and Blood a line: `messages.txt` has neither. Nothing here needs one.
    unset BLOOD_OFFLINE
    # What an import says that is made only now is no part of the messages. One that fails does so again below.
    if [[ -e messages.txt ]]; then "{{blood_path}}" rust < /dev/null &> /dev/null || true; fi
    said=$(nice -n 10 "{{blood_path}}" check --db "{{work_path}}/${1//\//-}" < /dev/null 2>&1) || true
    want=$({ grep -noE '// refused: .*' src/*.blood /dev/null 2> /dev/null || true; } | sed -E 's/^src\/([^:]*):([0-9]+):\/\/ refused: /\1 \2 /' | sort)
    got=$(sed -nE 's/^\[[a-z]+\] (rejected|unsupported) ([a-z_]+): .* (at|\(in) src\/([a-z_]+\.blood):([0-9]+):.*$/\4 \5 \2/p' <<< "$said" | sort)
    if [[ $want != "$got" || -z $want && ! -e messages.txt ]]; then
        printf '%s: FAILED: expected (<) and actual (>) refusals differ\n' "$1"
        diff <(echo "$want") <(echo "$got") || true
        printf '%s\n' "$said"
        exit 1
    fi
    if [[ -e messages.txt ]]; then
        now="{{work_path}}/${1//\//-}.messages"
        # Cargo's progress depends on what else runs.
        grep -vE '^ +(Locking|Blocking|Updating) ' <<< "${said//"{{root}}"/ROOT}" > "$now"
        if ! diff messages.txt "$now"; then printf '%s: FAILED: expected (<) and actual (>) messages differ. If these are right: cp %s %s\n' "$1" "$now" "$1/messages.txt"; exit 1; fi
    fi
    printf '%s: %s uses refused as expected\n' "$1" "$(grep -c . <<< "$want" || true)"

# An import that is current starts no tool of Rust. A stand-in for `cargo-blood` counts how often Blood starts it, and lets the real one do the
# work. Blood also compares the tools themselves with those of the import, so the stand-in writes its own digest where that of the real one is.
_imported-once:
    #!/usr/bin/env bash
    set -euo pipefail
    dir="{{work_path}}/imported-once"
    rm -rf "$dir"
    mkdir -p "$dir/tools" "$dir/project/src"
    cp -r "{{root}}/{{imports}}/crates/side" "$dir/side"
    echo 'Package { name: "once", src: "src", ffi: Ffi { rust: Rust { crates: [Crate { name: "side", path: "../side" }] } } }' > "$dir/project/package.blood"
    printf 'namespace once\n\nfn one() -> u64 { 1 }\n' > "$dir/project/src/once.blood"
    real=$BLOOD_RUST_TOOLS
    ln -s "$real/blood-rustc" "$dir/tools/blood-rustc"
    # `blood` calls it with: import REQUEST --lock LOCK --out OUT
    cat > "$dir/tools/cargo-blood" <<'END'
    #!/bin/sh
    here=$(dirname "$0")/..
    echo "$*" >> "$here/calls"
    "$REAL_RUST_TOOLS/cargo-blood" "$@" || exit
    sed -i "s/^\"tools\": .*/\"tools\": \"$(cat "$here/digest")\",/" "$6/current/state.json"
    END
    chmod +x "$dir/tools/cargo-blood"
    cat "$dir/tools/cargo-blood" "$dir/tools/blood-rustc" > "$dir/both"
    LD_LIBRARY_PATH="$(cd "{{root}}" && rustc --print sysroot)/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" "$real/blood-rustc" --digest "$dir/both" > "$dir/digest"
    : > "$dir/calls"
    export REAL_RUST_TOOLS=$real BLOOD_RUST_TOOLS=$dir/tools
    cd "$dir/project"
    # started <how often, all in all> <after what> <arguments of blood>..
    started() {
        local want=$1 after=$2 said calls; shift 2
        said=$("{{blood_path}}" "$@" < /dev/null 2>&1) || { printf 'imported-once: FAILED: blood %s, after %s\n%s\n' "$1" "$after" "$said"; exit 1; }
        calls=$(wc -l < "$dir/calls")
        if ((calls != want)); then printf 'imported-once: FAILED: blood %s, after %s: cargo-blood was started %s times so far, not %s\n%s\n' "$1" "$after" "$calls" "$want" "$said"; exit 1; fi
    }
    check=(check --db "$dir/db")
    started 1 "nothing was imported" "${check[@]}"
    started 1 "no change" "${check[@]}"
    started 1 "no change" rust
    echo 'fn two() -> u64 { 2 }' >> src/once.blood
    started 1 "a change of a Blood file" "${check[@]}"
    echo 'pub struct More(pub u8);' >> "$dir/side/src/lib.rs"
    started 2 "a change of the crate" "${check[@]}"
    started 2 "no change since" "${check[@]}"
    started 2 "no change since" rust
    echo "imported-once: cargo-blood is started when the crate has changed, and only then"

# A small grep in Blood around the crate `regex`, against the same program in Rust: same output, and the time of each
demo pattern='fn \w+_ty\b' file='': _tools
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    (cd "{{root}}/conformance" && "{{root}}/target/release/cargo-blood" blood build -p rx --out "{{root}}/demo/grep/rust-out" && cargo build --release -p rx --example grep)
    (cd "{{root}}/demo/grep" && "{{blood_path}}" build --release grep.main -o "{{work_path}}/grep" --db "{{work_path}}/grep-db" < /dev/null)
    text=$2
    if [[ -z $text ]]; then
        text="{{work_path}}/grep.txt"
        find "{{root}}" -name '*.rs' -not -path '*/target/*' -exec cat {} + > "$text"
    fi
    declare -A said
    for program in "{{work_path}}/grep" "{{root}}/conformance/target/release/examples/grep"; do
        start=$(date +%s%N)
        said[$program]=$("$program" "$1" "$text" | sha256sum)
        printf '%s: %s us\n' "$program" $((($(date +%s%N) - start) / 1000))
    done
    [[ $(printf '%s\n' "${said[@]}" | sort -u | wc -l) == 1 ]] || { echo "demo: the outputs differ"; exit 1; }

# An HTTP server with axum whose handlers are Blood's, against the same program in Rust: how many requests a second each
# answers, in the best of some rounds, and what one costs the server
demo-server connections="64" seconds="2" rounds="3": _tools
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    (cd "{{root}}/conformance" && "{{root}}/target/release/cargo-blood" blood build -p web --out "{{root}}/demo/server/rust-out" && cargo build --release -p web --examples)
    (cd "{{root}}/demo/server" && "{{blood_path}}" build --release server.main -o "{{work_path}}/server" --db "{{work_path}}/server-db" < /dev/null)
    examples="{{root}}/conformance/target/release/examples"
    # The server and what asks it get threads of their own.
    half=$(($(nproc) / 2))
    serve() {
        : > "{{work_path}}/server.txt"
        taskset -c "0-$((half - 1))" "$1" 0 > "{{work_path}}/server.txt" & server=$!
        trap 'kill "$server" 2> /dev/null || true' EXIT
        for _ in {1..200}; do [[ -s "{{work_path}}/server.txt" ]] && break; sleep 0.05; done
        url=$(head -n 1 "{{work_path}}/server.txt")
    }
    # It ends by itself on SIGTERM, with what it has served.
    end() { kill -TERM "$server"; wait "$server"; trap - EXIT; tail -n 1 "{{work_path}}/server.txt"; }
    serve "{{work_path}}/server"
    "{{work_path}}/server" ask "$url"
    end
    echo "load: $(cut -d ' ' -f 1-3 /proc/loadavg), $(nproc) threads"
    for program in "{{work_path}}/server" "$examples/server"; do
        echo "$program"
        for ((round = 0; round < $3; round++)); do
            serve "$program"
            taskset -c "$half-$((2 * half - 1))" "$examples/load" "$url" "$1" "$2"
            awk -v ticks="$(getconf CLK_TCK)" '{ printf "CPU %d %d\n", $14 * 1000000 / ticks, $15 * 1000000 / ticks }' "/proc/$server/stat"
            end > /dev/null
        done | awk -v seconds="$2" '
            /requests\/s/ { name = $1 " " $2; if ($3 > best[name]) { best[name] = $3; line[name] = $0 } all += $3 * seconds }
            /^CPU/ { user += $2; kernel += $3 }
            END { for (name in line) print "  " line[name]; printf "  each took %.1f us of the server itself and %.1f us of the kernel\n", user / all, kernel / all }'
    done

# Time calls into Rust next to the same calls made by Rust: `just bench` with optimization, `just bench x64` with `--dev`
bench mode="release" runs="100":
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    unset BLOOD_DEV_STRICT
    export BLOOD_DEV_BACKEND=x64
    flag=--release
    if [[ $1 != release ]]; then flag=--dev; fi
    cd "{{root}}/e2e/speed"
    "{{blood_path}}" build $flag --db "{{work_path}}/speed-build-$1" speedapp.main -o "{{work_path}}/speed-$1.exe" < /dev/null
    echo "load: $(cut -d ' ' -f 1-3 /proc/loadavg), $(nproc) threads"
    "{{work_path}}/speed-$1.exe" "$2"

# The same on wasm32, in node and through wasm2c. Rust's calls are those that Rust makes on wasm32
bench-wasm: _tools (_wasm-library "speed" "wasm32-wasip1" (root / "e2e/speed/rust-wasi"))
    #!/usr/bin/env bash
    set -euo pipefail
    cd "{{root}}/e2e/speed"
    "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" _wasm-build speed-bench speedapp.main -O2
    echo "load: $(cut -d ' ' -f 1-3 /proc/loadavg), $(nproc) threads"
    echo "node $(node --version)"
    node --no-warnings "{{root}}/e2e/wasm/run.mjs" "{{work_path}}/wasm/speed-bench/node.wasm"
    echo "wasm2c and clang -O2"
    "{{work_path}}/wasm/speed-bench/program"

# Time calls that wait and started operations of `e2e/net` next to the same in Rust
bench-net mode="release":
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    unset BLOOD_DEV_STRICT
    export BLOOD_DEV_BACKEND=x64
    flag=--release
    if [[ $1 != release ]]; then flag=--dev; fi
    cd "{{root}}/e2e/net"
    "{{blood_path}}" build $flag --db "{{work_path}}/net-build-$1" netapp.main -o "{{work_path}}/net-$1.exe" < /dev/null
    echo "load: $(cut -d ' ' -f 1-3 /proc/loadavg), $(nproc) threads"
    "{{work_path}}/net-$1.exe"

# Time calls that wait and started operations of `e2e/aio` next to the same in Rust
bench-aio mode="release":
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    unset BLOOD_DEV_STRICT
    export BLOOD_DEV_BACKEND=x64
    flag=--release
    if [[ $1 != release ]]; then flag=--dev; fi
    cd "{{root}}/e2e/aio"
    "{{blood_path}}" build $flag --db "{{work_path}}/aio-build-$1" aioapp.main -o "{{work_path}}/aio-$1.exe" < /dev/null
    echo "load: $(cut -d ' ' -f 1-3 /proc/loadavg), $(nproc) threads"
    "{{work_path}}/aio-$1.exe"

# Time a megabyte of JSON to and from a list of Blood structs next to Rust's derives and Blood's own `std.json`
bench-formats mode="release" runs="50":
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    unset BLOOD_DEV_STRICT
    export BLOOD_DEV_BACKEND=x64
    flag=--release
    if [[ $1 != release ]]; then flag=--dev; fi
    cd "{{root}}/e2e/formats"
    "{{blood_path}}" build $flag --db "{{work_path}}/formats-build-$1" formatsapp.main -o "{{work_path}}/formats-$1.exe" < /dev/null
    echo "load: $(cut -d ' ' -f 1-3 /proc/loadavg), $(nproc) threads"
    "{{work_path}}/formats-$1.exe" "$2"

# Time 100,000 values in Rust's containers: Rust's own, those of Blood, and an instance for their type
bench-generic mode="release" runs="20" count="100000":
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    unset BLOOD_DEV_STRICT
    export BLOOD_DEV_BACKEND=x64
    flag=--release
    if [[ $1 != release ]]; then flag=--dev; fi
    cd "{{root}}/e2e/generic"
    "{{blood_path}}" build $flag --db "{{work_path}}/generic-build-$1" genericapp.main -o "{{work_path}}/generic-$1.exe" < /dev/null
    echo "load: $(cut -d ' ' -f 1-3 /proc/loadavg), $(nproc) threads"
    "{{work_path}}/generic-$1.exe" "$2" "$3"

# Time lists of 100,000 values of Blood that Rust takes over, looks at, changes and sorts, next to Rust's own
bench-containers mode="release" runs="20" count="100000":
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}"
    unset BLOOD_DEV_STRICT
    export BLOOD_DEV_BACKEND=x64
    flag=--release
    if [[ $1 != release ]]; then flag=--dev; fi
    cd "{{root}}/e2e/containers"
    "{{blood_path}}" build $flag --db "{{work_path}}/containers-build-$1" containersapp.main -o "{{work_path}}/containers-$1.exe" < /dev/null
    echo "load: $(cut -d ' ' -f 1-3 /proc/loadavg), $(nproc) threads"
    "{{work_path}}/containers-$1.exe" "$2" "$3"

# Change one line of a Blood test, then add a test, and time `test` for its package. Fails if the fastest of five takes over 1.5 s
loop-time:
    #!/usr/bin/env bash
    set -euo pipefail
    # A copy with a database of its own, so that no other run can disturb this one, and a run that is stopped leaves no
    # edit behind.
    copy="{{work_path}}/loop-time"
    mkdir -p "$copy/e2e/rust"
    rm -rf "$copy/e2e/rust/src"
    cp -rp "{{root}}/rust/"{package.blood,src,rust-out} "$copy/e2e/rust"
    # The view names the sources of the crate by their place next to the package.
    ln -sfn "{{root}}/rust/bridge" "$copy/e2e/rust/bridge"
    ln -sfn "{{root}}/conformance" "$copy/e2e/conformance"
    file="$copy/e2e/rust/src/geom/geom_tests.blood" original="{{root}}/rust/src/geom/geom_tests.blood"
    line='assert rust.midpoint(at(1.0, -2.0), at(2.0, 4.0)) == at(1.5, 1.0)'
    if ! grep -qF "$line" "$original"; then echo "loop-time: the line to change is not in $original"; exit 1; fi
    suite() { "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="$copy" _suite rust x64 "$copy/e2e"; }
    # The first run is not timed: it makes the database if there is none.
    suite
    failed=0
    # An edit of a test compiles that test. A new test, one that no earlier run has seen either, changes the list as well.
    for what in "an edit" "a new test"; do
        best=
        for i in 1 2 3 4 5; do
            # A number that no earlier run has seen, so that nothing about this version is stored.
            n=$(($(date +%s) * 10 + i))
            sed "s/$line/assert rust.midpoint(at($n.0, -2.0), at($n.0, 4.0)) == at($n.0, 1.0)/" "$original" > "$file"
            if [[ $what == "a new test" ]]; then printf '\ntest "number %s" { provide { rust.Rust } { assert rust.midpoint(at(%s.0, 0.0), at(%s.0, 2.0)) == at(%s.0, 1.0) } }\n' $n $n $n $n >> "$file"; fi
            start=$(date +%s%N)
            suite
            ms=$((($(date +%s%N) - start) / 1000000))
            if [[ -z $best ]] || ((ms < best)); then best=$ms; fi
        done
        # The fastest one: another program on this machine makes an edit slower, but not all five of them.
        echo "loop-time: $best ms from $what to the verdict (limit: 1500 ms), load: $(cut -d ' ' -f 1-3 /proc/loadavg)"
        if ((best > 1500)); then failed=1; fi
    done
    exit $failed

# Seed 809 finds, in compilers that had the bug, a function that comes back with the old code of its callees.
# Edit random programs, and compare each answer of strict x64 with one made anew. It makes 30 edits of each program,
# however slow the machine is. A longer run: `just edits 7 500`
edits seed="809" steps="30" lanes="4": _tools
    mkdir -p "{{work_path}}"
    "{{root}}/target/release/edits" --blood "{{blood_path}}" --cargo-blood "{{root}}/target/release/cargo-blood" --work "{{work_path}}/edits" --seed "$1" --steps "$2" --lanes "$3" --new-every 25

# Our own suites on wasm32: in node, as C that wasm2c makes and clang compiles, and in a program of Blood with wasmtime in it
wasm: _tools _wasm-libraries _wasm-host _wasm-all

# The program of Blood that runs the others: wasmtime/src/wasi.blood
_wasm-host: (_bridge "wasmtime" (root / "wasmtime/rust-out"))
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}/wasm"
    cd "{{root}}/wasmtime"
    BLOOD_DEV_BACKEND=x64 BLOOD_DEV_STRICT=1 "{{blood_path}}" build --dev --db "{{work_path}}/wasm/host-db" wasmtime_port.main -o "{{work_path}}/wasm/host" < /dev/null

# One target directory for each crate, as in `rust`. The two builds of `shapes` for a page's sake come after: two builds
# of one crate disturb each other.
_wasm-libraries:
    #!/usr/bin/env bash
    set -euo pipefail
    just() { "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" "$@"; }
    export -f just
    just _wasm-suite-library kinds & kinds=$!
    just _wasm-port-library rust
    wait "$kinds"
    cd "{{root}}/rust/bridge"
    "{{root}}/target/release/cargo-blood" blood build --target wasm32-wasip1 --out "{{root}}/e2e/wasm/rust-wasi"
    "{{root}}/target/release/cargo-blood" blood build --target wasm32-unknown-unknown --out "{{root}}/e2e/wasm/rust-web"

_wasm-port-library crate:
    cd "{{root}}/{{crate}}/bridge" && "{{root}}/target/release/cargo-blood" blood build --target wasm32-wasip1 --out "{{work_path}}/wasm/{{crate}}/rust-wasi"

_wasm-suite-library package: (_wasm-library package "wasm32-wasip1" (work_path / "wasm" / package / "rust-wasi"))

[parallel]
_wasm-all: (_wasm-suite "rust" root) (_wasm-suite "kinds") (_wasm-suite "app" (root / imports)) _wasm-ends _wasm-web

# One crate's suite on wasm32, when you work on it: `just port-wasm indexmap`. Not for what needs sockets or a C library
port-wasm crate: _tools _wasm-host
    #!/usr/bin/env bash
    set -euo pipefail
    just() { "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" "$@"; }
    if [[ -d {{root}}/$1/bridge ]]; then just _wasm-port-library "$1"; just _wasm-suite "$1" "{{root}}"; else just _wasm-suite-library "$1"; just _wasm-suite "$1"; fi

# `blood test` runs on the host only, so a program is made of the package's tests, with `e2e/wasm/tests.awk`.
_wasm-suite package dir=suites:
    #!/usr/bin/env bash
    set -euo pipefail
    from="$2/$1" dir="{{work_path}}/wasm/$1"
    app=$(sed -n 's/^Package { name: "\([a-z_]*\)".*/\1/p' "$from/package.blood")
    mkdir -p "$dir/src"
    : > "$dir/calls" > "$dir/left-out"
    write() { mkdir -p "$(dirname "$1")"; if ! cmp -s - "$1" <<< "$2"; then printf '%s\n' "$2" > "$1"; fi; }
    # The program names the same crates as the package, or has the library of the one that is called like it.
    crates=$(sed -nE 's/^ *Crate \{ name: "([^"]*)".*/\1/p' "$from/package.blood" | xargs)
    if [[ -n $crates ]]; then write "$dir/package.blood" "$(sed "s#path: \"#&$from/#" "$from/package.blood")"; else write "$dir/package.blood" "Package { name: \"$app\", src: \"src\", ffi: Ffi { rust: Rust { dir: \"rust-out\", targets: [RustTarget { target: \"wasm32-wasi\", dir: \"rust-wasi\" }] } } }"; fi
    mapfile -t files < <(cd "$from/src" && find . -name '*tests.blood' -printf '%P\n' | sort)
    for file in "${files[@]}"; do
        name=${file%.blood}
        # What is called `tests`, a file or a directory, is no part of a program.
        to=${name%_tests} to=${to//tests/suite}
        write "$dir/src/$to.blood" "$(awk -v file="${name//\//_}" -v app="$app" -v calls="$dir/calls" -v left_out="$dir/left-out" -f "{{root}}/e2e/wasm/tests.awk" "$from/src/$file")"
    done
    write "$dir/src/main.blood" "$(awk -v app="$app" -v crates="${crates:-${1//-/_}}" -f "{{root}}/e2e/wasm/main.awk" "$dir/calls")"
    cd "$dir"
    tests=$(wc -l < calls)
    if (($(cat calls left-out | wc -l) != $(cd "$from/src" && cat "${files[@]}" | grep -c '^test "'))); then echo "$1 wasm: FAILED: tests.awk has not seen every test"; exit 1; fi
    said=$("{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" _wasm-run "$1" "$app.main" 0)
    if ! grep -qx "$tests tests, 0 failed" <<< "$said"; then
        printf '%s wasm: FAILED: not all of the %s tests ran\n' "$1" "$tests"; exit 1
    fi
    printf '%s wasm: %s tests passed in node, through wasm2c and in wasmtime, %s bytes%s\n' "$1" "$tests" "$(wc -c < node.wasm)" "$(awk '{ printf "%s%s", NR == 1 ? ". Not these, which start processes or threads: " : ", ", $0 }' left-out)"

# Builds a program of the package in the working directory for wasm32, and as C.
_wasm-build name main optimize:
    #!/usr/bin/env bash
    set -euo pipefail
    cd "{{invocation_directory()}}"
    dir="{{work_path}}/wasm/$1"
    mkdir -p "$dir/c"
    # The headers for SIMD that wasm2c's C needs are not part of wasm2c.
    for way in node c; do
        if [[ $way == c ]]; then export BLOOD_CPU=-mno-simd128; else unset BLOOD_CPU; fi
        said=$("{{blood_path}}" build --release --target wasm32-wasi --db "$dir/db-$way" "$2" -o "$dir/$way.wasm" < /dev/null 2>&1) || { printf '%s: FAILED\n%s\n' "$1" "$said" >&2; exit 1; }
        # A function of Rust's that Blood declares with other types is only a warning of the linker, and a call of it traps.
        if [[ $said == *'signature mismatch'* ]]; then printf '%s: FAILED\n%s\n' "$1" "$said" >&2; exit 1; fi
    done
    wabt=$(dirname "$(dirname "$(readlink -f "$(command -v wasm2c)")")")
    runtime="$wabt/share/wabt/wasm2c"
    # clang takes some seconds. Nothing has changed if the program and the host have not.
    key=$(cat "$dir/c.wasm" "{{root}}/e2e/wasm/host.c" <(echo "$wabt $3") | sha256sum)
    if [[ ! -x $dir/program || $(cat "$dir/key" 2> /dev/null) != "$key" ]]; then
        cd "$dir/c"
        wasm2c "$dir/c.wasm" --module-name prog --num-outputs 8 -o prog.c
        printf '%s\0' prog_*.c "{{root}}/e2e/wasm/host.c" "$runtime/wasm-rt-impl.c" "$runtime/wasm-rt-mem-impl.c" |
            xargs -0 -P 8 -n 1 clang "$3" -w -I. -I"$wabt/include" -I"$runtime" -c
        clang prog_*.o host.o wasm-rt-impl.o wasm-rt-mem-impl.o -lm -o "$dir/program"
        echo "$key" > "$dir/key"
    fi

# Builds a program like `_wasm-build`, runs it in all three ways, and writes what it wrote. It must end with `status`,
# and write the same each time.
_wasm-run name main status input="/dev/null":
    #!/usr/bin/env bash
    set -euo pipefail
    cd "{{invocation_directory()}}"
    "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" _wasm-build "$1" "$2" -O1 >&2
    dir="{{work_path}}/wasm/$1"
    for way in node c blood; do
        status=0
        if [[ $way == node ]]; then run=(node --no-warnings "{{root}}/e2e/wasm/run.mjs" "$dir/node.wasm"); elif [[ $way == c ]]; then run=("$dir/program"); else run=("{{work_path}}/wasm/host" "$dir/node.wasm"); fi
        timeout 60 "${run[@]}" < "$4" > "$dir/$way.out" 2> "$dir/$way.err" || status=$?
        if ((status != $3)); then
            printf '%s: FAILED: exit %s instead of %s (%s)\n' "$1" "$status" "$3" "$way" >&2
            tail -n 20 "$dir/$way.out" "$dir/$way.err" >&2
            exit 1
        fi
    done
    diff "$dir/node.out" "$dir/c.out" >&2
    diff "$dir/node.out" "$dir/blood.out" >&2
    cat "$dir/node.out"

# A program that reads, how a panic in Rust ends one, and a number that Rust's `usize` cannot hold
_wasm-ends:
    #!/usr/bin/env bash
    set -euo pipefail
    cd "{{root}}/e2e/wasm"
    run() { "{{just_executable()}}" --justfile "{{justfile()}}" blood="{{blood_path}}" work="{{work_path}}" _wasm-run "$@"; }
    mkdir -p "{{work_path}}/wasm/words"
    printf 'b a\nb' > "{{work_path}}/wasm/words/input"
    words=$(run words wasmapp.words.main 3 "{{work_path}}/wasm/words/input")
    if [[ $words != $'3 words, 2 different\nb: 2' ]]; then printf 'wasm: FAILED: the words are wrong\n%s\n' "$words"; exit 1; fi
    panic=$(run panic wasmapp.panic.main 134)
    range=$(run range wasmapp.range.main 101)
    if [[ $panic != before || $range != 4294967295.0 ]]; then printf 'wasm: FAILED: a call did not stop the program\n%s\n%s\n' "$panic" "$range"; exit 1; fi
    for way in node c blood; do
        if ! grep -q 'asked to panic' "{{work_path}}/wasm/panic/$way.err" || ! grep -q '^wasm trap: ' "{{work_path}}/wasm/panic/$way.err"; then
            printf 'wasm: FAILED: not what a panic says (%s)\n' "$way"; cat "{{work_path}}/wasm/panic/$way.err"; exit 1
        fi
    done
    printf 'wasm: a panic and a number that is too large trap, in node, through wasm2c and in wasmtime\n'

# A library for a page, which imports nothing
_wasm-web:
    #!/usr/bin/env bash
    set -euo pipefail
    mkdir -p "{{work_path}}/wasm/web"
    cd "{{root}}/e2e/wasm"
    said=$("{{blood_path}}" build --release --target wasm32-unknown --emit cdylib --db "{{work_path}}/wasm/web/db" wasmapp.web -o "{{work_path}}/wasm/web/web.wasm" < /dev/null 2>&1) || { printf 'web: FAILED\n%s\n' "$said"; exit 1; }
    printf 'web wasm: %s, %s bytes\n' "$(node web.mjs "{{work_path}}/wasm/web/web.wasm")" "$(wc -c < "{{work_path}}/wasm/web/web.wasm")"

_wasm-library crate target out:
    cd conformance && CARGO_TARGET_DIR="{{root}}/conformance/target/bridges/{{crate}}" "{{root}}/target/release/cargo-blood" blood build -p {{crate}} --target {{target}} --out "{{out}}"

# Build the compiler and its std store from `blood-fork/`, under a minute. Never replaces a pair that exists
blood:
    #!/usr/bin/env bash
    set -euo pipefail
    # Blood does not write into a store that exists, and the old store would not fit the new compiler.
    for path in "{{blood_path}}" "$BLOOD_STD_STORE"; do
        if [[ -e $path ]]; then
            printf 'just blood: %s exists. Choose new names, for this and for later commands:\n  export BLOOD_COMPILER=%s BLOOD_STD_STORE=%s\n' "$path" "{{root}}/logs/blood-NAME" "{{root}}/logs/std-NAME"
            exit 1
        fi
    done
    cd "{{root}}/blood-fork"
    ~/.blood/bin/blood build blood.drive.main -o "{{blood_path}}"
    "{{blood_path}}" build --std-store "$BLOOD_STD_STORE"
import 'omc/omc.just'
