# The website

The page about this product, and the feature map (`feature-map.html`). Written in Blood with blood-web; one panel runs
the Rust crate `regex` in the browser.

- `./build.sh` builds it into `dist/`, which is not committed. It uses the compiler of `blood-fork/` that the gates use, or
  the one in `BLOOD_COMPILER` and `BLOOD_STD_STORE`.
- **Publishing:** each merge to `main` makes a release and the site with it, and tests both (`.github/workflows/release.yml`). Then the run waits. Open it under
  Actions, `release`, press "Review deployments" and approve: the release is published, installed on Linux and Windows by the commands on the page, and then
  the site goes live. What nobody approves stays unpublished, and the next merge has all of it. The live site stays as it is until then.
  The install commands on the page come from `examples/start/`, with the tag for `$RELEASE`. A site that is built for a test has the tag in `release.toml`.
- `./test.sh` tests `dist/` in Firefox, served under `/blood.contact/` as on GitHub. It needs Node 22 and a Firefox with
  WebGL2; `FIREFOX_GL` names another one than the one in `PATH`. Without a graphics card Mesa's software renderer draws it, which
  headless Firefox finds only through an X display: on GitHub the test starts an Xvfb, elsewhere `DISPLAY` has to name one. It fails
  without WebGL2, and if not all of its parts have run and passed. No check has a limit of time: what never comes is waited for
  until you stop it, and the last line `wait` of a part says what it is.
- `just site` builds the site twice, once here and once in a copy that shares no cache with it, fails if the two differ, and runs
  `test.sh`. Each pull request runs it as the job `site`, which keeps `dist/` for 7 days as the artifact `site` of the run.
- `SITE_URL=https://example.org ./build.sh` builds it for another address. The links between the pages are relative; the
  address is only in the canonical links, the sitemap and the 404 page.

The borrowing and serde panels, the list of types and the install commands show code by reference. `app/code.blood` has the functions for it, which take the name of a
section in a tested file, as `examples/borrowing/src/main.blood#call`. The build cuts the sections out (`tools/site_data.py`)
and stops if one is not there, if no job compiles, runs or compares its file, or if a use and its section do not name the same parts. `tools/sections.py` says how a section and its parts are marked. `just check` runs the tests of
these tools, `tools/test_*.py`.

Somebody has to have read each piece of code with the text beside it. In the page's source that text stands between `// beside: <reference>`
and `// beside: end`. A new sentence about the code goes inside: nobody is asked to read what stands outside. `references.lock` keeps the code
and the text that were accepted, and why they fit. It needs no commit for that, so a branch can be squashed. When either changes, the build
stops and shows what has changed until it is accepted again: `just site-review` shows what is open, `just site-accept` accepts one,
`just site-drop` takes out an entry that nothing uses.

**The rule: no code is typed into the site, not a command and not half a line. It comes by reference.** The build looks for code that comes another way
and stops, also in the CSS and in the files of `public/` and `fonts/`, which are copied as they are. What may is in `ALLOWED` and `COPIED` in `tools/lock.py`,
with the reason. For typed text this check is a heuristic: it knows some signs of code (`READS`), catches what somebody types without a thought, and
lets other code through. That it is silent does not say that a text is free of code.

`tools/facts.py` counts on each build what the page says in numbers: the crates are those that `tests/imports/` and `examples/` import, their tests
are counted from `ratchet.tests`, and the feature map is `features.toml`, where only what works in an import counts as working. The build stops when one of them cannot be read.
The lines of "not yet" are in `not-yet.toml`, each with the features of `features.toml` or the words of a file that bear it out: the build stops when these change.
The speeds are measured and not counted: `speed.toml` has them with their date and commit, and `tools/speed.py` calculates shares, headlines and sentences.
`just site-speed` measures them anew, on a machine that does nothing else. `test.sh` takes what it expects from `target/facts.json` and `target/code.json`, which the same build writes.

## Add an example

1. Make `examples/<name>/` as a package: `package.blood`, the program in `src/main.blood`, and at least one `test "..."`. Rust of its own goes into `bridge/`, as in
   `examples/borrowing/`. Each folder has its job in the pipeline by itself.
2. What the program prints belongs into `expected/main.txt`: make it empty, then `just example <name> accept` fills it. Read what it wrote. Any other file in
   `expected/` has to be compared by a test in `src/`.
3. Code that the compiler has to refuse goes into `refused/`, a package of its own, with `// refused: <kind>` at the line, one file for each refusal.
   `accept` writes the compiler's sentence into `expected/`, with `-` for each `_` of the file's name.
4. What a reader types goes into `commands.sh`, which runs in an empty home directory with the compiler as `blood`.
5. `just example <name>` builds, tests and runs all of it.

To show a part of it: put `// site: <section>` above and `// site: end` below the lines (`#` in a shell file), and `// site-part: <part> "<text>"` at the end of a line with a part
that the page moves or lights up. In `app/` or `builder/`, call a function of `app/code.blood` with `examples/<name>/src/main.blood#<section>`, and put what the page says
about it between `// beside: <reference>` and `// beside: end`.

When `just site-check` or the build says that something is open: `just site-review` shows the code, the text and what has changed. Read both, and correct the text where
it no longer fits. Then `just site-accept '<reference>' "<why the text fits the code>"`, one at a time. Where one text stands beside several references, the same reason will do
for each. `just site-drop '<reference>'` takes out an entry that nothing uses.

## Not ours

- The design and much of the code come from blood-lang.org, MIT: `LICENSE-blood-lang`. `blood-web/` has its own licence.
- The fonts are under the OFL, its texts beside them in `fonts/`.
- The Rust logo (`tools/rust-logo.svg`) is CC BY 4.0, from rust-lang/rust-artwork. The page draws it changed and says so.
