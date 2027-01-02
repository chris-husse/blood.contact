# Rust crates in Blood

Blood programs use Rust crates as if they were packages of Blood. Name a crate in `package.blood` and use it: Rust's types are types of Blood, `Result` is a failure, what borrows in Rust is a view
that Blood checks, and you write no Rust and no glue. What can't cross yet is left out, with its reason.

The Blood side needs a **fork of the compiler** ([chris-husse-official/blood-rustc](https://github.com/chris-husse-official/blood-rustc), branch `spike-rust-view`, on top of `a17279c` of [anomalyco/blood](https://github.com/anomalyco/blood)). Released versions of Blood cannot
read a Rust library. It is the submodule `blood-fork/`.

## An example

`package.blood`:

```text
Package { name: "hello", src: "src", ffi: Ffi { rust: Rust { crates: [
    Crate { name: "regex", version: "1" },
] } } }
```

`src/words_tests.blood`:

```text
namespace hello

/// Matches are kept after the iterator and the regex are gone: they borrow from the text alone.
test "matches_outlive_what_found_them" {
    provide { regex.Rust } {
        let re = regex.Regex.new(r"\w+ing\b")?
        let text = "sing while walking home and singing".clone()
        let kept: Vec<regex.Match> = []
        for m in re.find_iter(text) { kept.push(m) }
        re.release()
        assert [m.as_str().clone() for m in kept] == ["sing", "walking", "singing"]
        assert kept[2].start() == 28
    }
}
```

```
blood test --dev
```

That is all. A program that changes `text` while a match still borrows from it does not compile: ``cannot mutate or move `text` while view `found` borrows it``.

## What you need

`blood` is the fork's compiler, with `cargo-blood` and `blood-rustc` beside it (or in the folder that `BLOOD_RUST_TOOLS` names), as a [release](https://github.com/chris-husse-official/blood.contact/releases) installs them. Rust comes through [rustup](https://rustup.rs), in one version, which `blood` never installs itself. If it is missing, the build
says so and prints the command:

```
rustup toolchain install nightly-2026-02-03 --profile minimal
```

The first build of a project needs the network, and writes `Cargo.lock`, which you commit. `blood rust` lists the crates of the project, and `blood rust regex` what of one is left out. So far on Linux on x86-64 only.

## What works

- Objects, borrowed values, iterators, closures in both directions, `async` functions, serde, syntax trees of any size, and Rust's containers with types of Blood in them.
- Used so far: tokio, axum, reqwest, serde with eight formats, regex, ropey, tiktoken-rs, sqlparser, rayon, indexmap, petgraph, dashmap and more. The website lists and counts them all.
- Not in an imported crate: `async` functions, constants, macros and statics. [docs/status.md](docs/status.md) has the other limits.
- `--dev` on x86-64 Linux with an answer in about a second after an edit, LLVM with and without optimization, and wasm32, also as C through wasm2c. Nothing was run on macOS, Windows or arm64.
- Crates are measured by their own tests, translated into Blood. Those imported as they are have theirs in `tests/imports/`. For the crates with a bridge written by hand, [docs/coverage.md](docs/coverage.md) says how many pass.

**[docs/status.md](docs/status.md)** says for each crate what works and what is missing, lists the known bugs, and where to go on.

## Build and test

You need Rust through rustup (the nightly in `rust-toolchain.toml` comes by itself), [just](https://github.com/casey/just), a C compiler, and Blood 0.0.28 in `~/.blood/bin/blood`, which compiles the fork.

```
git submodule update --init   # the compiler, into blood-fork/
just blood      # the compiler and the store of its std library, into logs/
just rust       # the driver, and the Rust libraries of all test packages
just check      # the tests of the bridge, seconds
just verify     # the same with LLVM and on wasm32, and every kind of value in every other one, minutes
just port lru   # the suite of one crate, when you work on it: no gate runs these
just import url # the same for a crate that is imported as it is, in tests/imports/
just            # all other recipes
```

`just verify` also needs the targets `wasm32-wasip1` and `wasm32-unknown-unknown`, node, wabt and clang.

## What is where

| | |
|---|---|
| `driver/` | `blood-rustc`: a driver for rustc that reads the crates' public API, decides what can cross, and writes the wrappers and the views |
| `cargo-blood/` | runs cargo for `blood`: one static library, and a view of each crate |
| `tests/imports/` | crates that are imported as they are, each with its own tests in Blood and a ratchet; in no gate |
| `rust/imports/` | the import of small crates of our own, which the gates run |
| `rust/` | our own Rust crate, with the smallest case of everything that the bridge can do, and its tests in Blood: what the gates run. `refused/` has the uses that must not compile |
| `conformance/`, `e2e/` | bridges to crates that are tried out, and their test packages; also `kinds` and `kept` of the gates |
| `indexmap/` and others, `port/`, `gaps.toml` | a crate's own tests in Blood, the tool that checks them, and what stops the rest |
| `demo/` | a grep and an HTTP server in Blood, next to the same programs in Rust |
| `tools/edits/` | compares `--dev` after random edits with a build from nothing |

- [docs/bridge.md](docs/bridge.md): how crates are imported, how types look in Blood, the calling convention, the safety rules
- [features.toml](features.toml): every feature of Rust, and whether Blood can use it; `just features status=no` searches it
- [docs/status.md](docs/status.md): what works, what does not, where to go on
- [docs/add-crate.md](docs/add-crate.md): how to add a crate, what its tests and ours have to show, and [docs/coverage.md](docs/coverage.md) how far that is
- [docs/performance.md](docs/performance.md): what calls cost, and how long an edit takes
- the designs, why it is made this way: [how values cross](docs/superpowers/specs/2026-12-30-blood-rust-interop-design.md), and [the import](docs/superpowers/specs/2027-01-01-import-crates-directly-design.md)

MIT, see [LICENSE](LICENSE). Translated tests keep the licence of their crate.
