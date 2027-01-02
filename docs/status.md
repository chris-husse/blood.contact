# Status: what works, what does not, and where to go on

State of 2027-01-01, with the fork of Blood at `c82c0949`. What is said of imports is of 2027-01-02, with the branch `import-crates` of the fork. The numbers come from the suites and from what `cargo blood build` records in each `view.bview.json`, unless a line says otherwise.
How the bridge works is in [bridge.md](bridge.md), how a crate is ported in [add-crate.md](add-crate.md), speed in [performance.md](performance.md).

**In short:** our suites use the Rust crates that the website lists and counts: each one from crates.io that a suite names in its `Cargo.toml`, also those that only help its tests (`landing_page/tools/facts.py`). Crates can also be [imported as they are](#crates-that-are-imported), of which six are measured. The bridge itself is tested with Rust of our own: `rust/` (194 tests, and 153 uses that have to be refused), `kinds` (566) and `kept` (22), green on x86-64 Linux with strict x64
`--dev`, with LLVM debug and release, and on wasm32 in node, through wasm2c and in wasmtime, there without the tests that start processes or threads. These are what the gates run.
Each crate has a suite of its own, 2,621 tests in all, which runs when somebody works on that crate: `just port <crate>`. Its `ratchet.tests` keeps what has passed. All of them passed on strict x64 on 2027-01-01.
**Only the crates with a number in the last column of the first table are measured by their own tests.** For every other crate the tests are ours: they show that what we tried works, not that the crate's API is complete.

**Feature by feature:** [features.toml](../features.toml), by `just features`. Where this page says something else, that file is right: a gate checks it.

- [Crates](#crates)
- [Crates that are imported](#crates-that-are-imported)
- [What the bridge can do, by kind of feature](#what-the-bridge-can-do-by-kind-of-feature)
- [Limits by design](#limits-by-design)
- [Known bugs](#known-bugs) (add new ones here)
- [Never run](#never-run)
- [Where to go on](#where-to-go-on)

## Crates

"Left out" are public methods that the driver does not give to Blood, without those that nobody asked for (`methods = [..]`). Their reasons are in the view under `skipped`.

| Crate | Version | Bridge crate | Suite (tests) | wasm32 | By the crate's own tests |
|---|---|---|---|---|---|
| `indexmap` | 2.15.0 | `indexmap/bridge` | `indexmap/` (227), `e2e/maps` (6) | yes | **227 of 248** |
| `opendal` | 0.60.0 | `opendal/bridge` | `opendal/` (16) | not tried | not ported |
| `tantivy` | 0.27.0 | `tantivy/bridge` | `tantivy/` (12) | not tried | not ported |
| `datafusion` (with `arrow`, `parquet`) | 56.1.0 | `datafusion/bridge` | `datafusion/` (12) | not tried | not ported |
| `tokio`, `tokio-stream`, `tokio-util` | 1.55.1, 0.1.19, 0.7.20 | `conformance/aio`, `net` | `aio` (40), `net` (43) | not these suites, see below | not ported |
| `axum` | 0.8.9 | `conformance/web` | `web` (3), `demo/server` | no | not ported |
| `reqwest` | 0.13.6 | `conformance/web`, `net` | `web` (3), `net` | no | not ported |
| `hyper` | 1.13.1 | `conformance/net` | none of its own | no | not ported |
| `serde` and formats | 1.0.230 | `conformance/formats` | `formats` (25) | yes | not ported |
| `serde_json` | 1.0.157 | `conformance/json`, `formats` | `json` (6), `formats` | yes | not ported |
| `regex` | 1.13.2 | `regex/bridge`, `conformance/regex` | `regex/` (307), `e2e/regex` (11), `demo/grep` | yes | **307 of 321** |
| `ropey` | 1.6.1 | `ropey/bridge`, `conformance/rope` | `ropey/` (372), `rope` (11) | yes | **372 of 424** |
| `tiktoken-rs` | 0.12.1 | `conformance/tokenize` | `tokenize` (4) | yes | not ported |
| `sqlparser` | 0.64.0 | `conformance/sql` | `sql` (7) | not run | not ported |
| `rayon` | 1.12.0 | `conformance/kept`, `containers`, `indexmap/bridge` | `kept` (22), `containers` | no threads there | not ported |
| `petgraph` | 0.8.3 | `petgraph/bridge`, `conformance/containers` | `petgraph/` (416), `containers` (25) | yes | **416 of 422** |
| `crossbeam-channel` | 0.5.17 | `crossbeam-channel/bridge`, `conformance/containers` | `crossbeam-channel/` (438), `containers` (25) | yes | **438 of 464** |
| `quick_cache` | 0.6.24 | `quick_cache/bridge`, `conformance/containers` | `quick_cache/` (46), `containers` (25) | yes | **46 of 58** |
| `slotmap` | 1.1.1 | `slotmap/bridge`, `conformance/generic` | `slotmap/` (200), `generic` | yes | **200 of 205** |
| `lru` | 0.18.5 | `lru/bridge`, `conformance/generic` | `lru/` (101), `generic` (45) | yes | **101 of 105** |
| `arrayvec` | 0.7.9 | `arrayvec/bridge`, `conformance/containers` | `arrayvec/` (101), `containers` (25) | yes | **101 of 113** |
| `smallvec` | 1.16.7 | `smallvec/bridge`, `conformance/containers` | `smallvec/` (73), `containers` (25) | yes | **73 of 93** |
| `dashmap` | 6.2.1 | `dashmap/bridge`, `conformance/generic` | `dashmap/` (65), `generic` (45) | yes | **65 of 66** |
| `wasmtime` | 47.0.4 | `wasmtime/bridge` | `wasmtime/` (21) | no | not ported |
| `typst` | 0.15.1 | `typst/bridge` | `typst/` (21) | no | not ported |
| `bevy` | 0.20.1 | `bevy/bridge` | `bevy/` (13) | not tried | not ported |

Packages without a crate of others: `rust`, `kinds`, `kept`, `speed` (4), and `e2e/plugin`, a C program with a Blood library. What `rust` covers is in [add-crate.md](add-crate.md#the-crate-rust).

### indexmap

- **248 tests** of its own (unit, integration, doc): 227 pass, 3 are stopped by gaps and stay in `indexmap/pending/`, 1 calls something private, 17 have a meaning only in Rust. [coverage.md](coverage.md) has the list, `gaps.toml` the reasons.
- 162 of the 181 pass on wasm32 as well. The other 19 start a process to see a panic.
- 55 types and 618 functions cross. **10 functions and types are written by hand**, each with the gap that is the reason.
- Missing: `borsh` for a map, whose type does not ask that of its values.

### slotmap

- **205 tests** of its own: 200 pass, 181 of them on wasm32 as well (the others were not tried there). 3 are stopped by gaps, 1 calls something private, 1 is about the syntax of a macro.
- All five maps with their iterators and entries, keys, and another hasher: 80 types, 424 functions. **15 functions and types are written by hand**: a key type for each `new_key_type!` of the tests.
- `get_unchecked` and its like are unsafe, so they are named in the mark and ask for `std.Unsafe`.
- Missing: a key inside a value for serde (3 tests).
- Keys are compared with `a.eq(b)`, and are no keys of a `Set` or `Map` of Blood's: `key.data().as_ffi()` is.

### lru

- **105 tests** of its own: 101 pass, 91 of them on wasm32 (two others need threads, 8 were not tried there). 1 is stopped by a gap, 3 have a meaning only in Rust.
- All of it crosses with `expose`: 7 types, 80 functions, **none written by hand**.
- Missing: keys that count their ends and are cloned, as `Rc<String>` in Rust (8 tests), and an iterator that another thread moves on (1).

### arrayvec

- **113 tests** of its own: 101 pass, 89 of them on wasm32 (9 others start processes or threads, 3 were not tried there). 3 are stopped by gaps, 2 call something private, 7 have a meaning only in Rust.
- A name for each capacity that the tests use: 227 types, 1,511 functions. **5 functions and types are written by hand**.
- Missing: memory without a value yet, `spare_capacity_mut` (1 test), `{:?}` of an iterator (1), a value that is counted when it ends and can be copied (1).
- An array of 65,536 values of Blood by value is too large for the stack of a thread: a value of Blood takes more room in Rust than a `u8` does.

### smallvec

- **93 tests** of its own: 73 pass, 61 of them on wasm32 (8 others start processes, 4 were not tried there). 1 is stopped by a gap, 19 have a meaning only in Rust: a `drop`, closure or iterator that panics and is caught (9), and the macros (6).
- A name for each number of inline elements that the tests use: 60 types, 1,000 functions. **5 functions are written by hand**.
- Missing: `MaybeUninit<[T; N]>` as a parameter, for `from_buf_and_len_unchecked` (1 test).

### tokio

- **Works** (`aio`, nearly all of it `pub use`): 77 types and 891 functions, of them 460 `async`, 425 of these also as operations that go on while Blood does something else. Files and directories, TCP, UDP and Unix sockets with their halves and buffered readers and writers,
  processes, signals, `Notify`, `Semaphore`, `RwLock`, `mpsc`, `watch`, `JoinSet`, `interval`, `sleep`, `CancellationToken`, streams from `tokio-stream`. In `net` also `oneshot`, `broadcast`, `Mutex`, `spawn`, `spawn_blocking`.
- `Rust.Pending.wait_any` is Blood's `select!`. There is no `timeout`: an operation has `wait_timeout`, and one that has not ended can be cancelled.
- **By hand:** the runtime (`block_on`, `spawn`, `enter`); `IoError` for `io::Error` (kind and text); `take_stdin`, `take_stdout`, `take_stderr` (public fields beside private ones); and `ExitStatus`;
  in `net` `offer`, `answer`, `latest`, `seen`, `put` for the channels and the lock.
- **Left out of `aio`:** 333 methods, and 35 `start_` forms.

  | Reason | Examples |
  |---|---|
  | generic over a buffer or a stream | `read_buf`, `write_buf`, `write_all_buf`, `chain` |
  | takes or gives a type of std that is not exposed | `from_std`, `into_std`, `set_permissions` |
  | needs a `Context`: meant for futures written by hand | `poll_read_ready`, `poll_recv`, .. |
  | vectored I/O | `write_vectored`, `try_read_vectored` |
  | the receiver is an `Arc<Self>` | `acquire_owned`, `read_owned`, `write_owned` |
  | its result has no name in the bridge (could be added) | `reserve`, `try_reserve`, `take`, `split`, `Sender::downgrade` |
  | a guard made from a part of a guard | `RwLockReadGuard::map` |
  | generic in an argument | `Command::args`, `envs`, `JoinSet::spawn` (use `spawn_blocking`) |
  | unstable or hidden in Rust | `IpAddr::is_global` |
  | no `start_`: Rust makes the list longer | `read_to_end`, `read_line` |

- **Not tried:** `Barrier`, `OnceCell`, `LocalSet`, `mpsc::unbounded_channel`, `io::copy`, `io::duplex`, `task_local!`, `tokio_util::codec`, Windows named pipes.
- **wasm32:** tokio has five features there: `sync`, `macros`, `io-util`, `rt`, `time`. With only these and `new_current_thread().enable_time()` as the runtime, a scratch crate with a channel of Blood texts, `join!` and `sleep` built for `wasm32-wasip1`
  and ran in node (177 KB). It is not a suite yet. Operations can be started there with a runtime of one thread: they go on while anybody waits, also in `wait_any`. tokio's was not tried for that. `aio`, `net` and `web` use sockets, which tokio does not have on wasm.

### axum, reqwest, hyper

- **Works:** a JSON service with handlers in Blood that share a state, `Router` (`route`, `merge`; `nest` crosses and has no test), a stop that answers what has come; a client with `get`, `post` and the other methods, `basic_auth`, `bearer_auth`, JSON in and out with Blood's own structs, time limits, `error_for_status`.
  `web` has 19 types and 92 functions, `net` 42 and 174. `just demo-server` compares the service with the same one in Rust.
- **By hand:** `serve` (`axum::serve` gives a builder without a name), `get`/`post`/`put`/`delete` and `Request` (a handler of axum is an `async` closure with extractors), `text` and `json` (`impl IntoResponse`), `client` (without a proxy), `exchange` for one request with types of Blood.
- **Left out:** everything generic over a handler or a service (`MethodRouter::get`, `Router::fallback`), every real layer (`Router::layer` crosses, but only for `()`: bug 16), `RequestBuilder::header` (generic in both parameters), bodies as `Bytes` or as a stream, `HeaderMap` (needs a `pub type`, then 14 methods cross: none that takes or gives a header),
  `Response::version`, `url`, upgrades. Extractors, middleware, WebSockets and multipart were not tried.
- **hyper** is only inside the test servers in Rust. None of its types reaches Blood.
- **No TLS:** `reqwest` is built without its default features. All tests talk to 127.0.0.1.

### serde and the formats

- **Works:** any type of Blood with `@derive(std.Serde)` goes through a Rust function with `T: Serialize` or `DeserializeOwned`, with serde's attributes as Blood writes them. `formats` has `serde_json`, `bincode` 1.3.3, `csv` 1.4.0, `postcard` 1.2.0, `rmp-serde` 1.3.1, `serde_urlencoded` 0.7.1, `serde_yaml_ng` 0.10.0
  and `toml` 0.9.12. `just full` compares what Blood and serde make of the same types in each format.
- `serde_json::Value` crosses as data with `Num` for `Number` (`json`), or as an object with 27 methods (tried, not in a suite).
- **By hand:** one function for each format and direction, as the crates' own are generic over readers and writers; `next_json` and `JsonStream` for several values in one text.
- **Missing:** `RawValue`; a `T` with serde alone inside a closure; starting an `async` function that reads a `T`.
- **Different from serde, on purpose:** Blood reads a little more than serde in some enums with a tag and in MessagePack. Errors inside tagged enums name a line and a column. 128 levels can be read, 512 written.

### regex

- **321 tests** of its own, among them the four runs of its suite of cases in TOML: 307 pass, 305 of them on wasm32 (two start a process). No gap stops one. 7 call something private, 7 have a meaning only in Rust: the macro `regex!` and the unstable `Pattern`.
- All of it crosses, for texts and for bytes (`BytesRegex` and so on): 37 types, 270 functions. **3 functions are written by hand**.
- A match keeps the text and not the regex. `demo/grep` compares the speed with Rust's.

### ropey

- **424 tests** of its own: 372 pass, 323 of them on wasm32 (48 start a process, one needs threads). No gap stops one. The 52 others call something private: the modules `crlf` and `tree`, `is_light`, and the constructors of the iterators.
- All of it crosses: 13 types, 240 functions. **4 functions are written by hand**: whether a `Cow` borrows, `write_to`, and the hash with a hasher of the tests. What the crate has for its own tests and hides (`assert_integrity`, `_append_chunk`) is named in the mark.
- The bridge of the port has chunks of 9 bytes, by the feature `small_chunks`, as the crate has in its own unit tests. With the 984 of everybody else most of these texts are one chunk.

### dashmap

- **66 tests** of its own: 65 pass, all of them on wasm32 as well. The other one counts the shards, which are private without `raw-api`.
- 23 types, 133 functions. Nothing is written by hand. The iterators of `ReadOnlyView`, which have no name in Rust, are `ReadOnlyView.GivenIter` and `.GivenKeys` in Blood.
- Missing: `Ref::map` and its like, whose closure gives a borrow. None of its tests uses them. What a map lends locks a part of it until `release`: a second lock in the same task waits forever, as in Rust.

### quick_cache

- **58 tests** of its own: 48 pass, 32 of them on wasm32 (the other 14 need threads). 10 look at private parts, most of them to hold a lock.
- Both caches, `SyncCache` and `UnsyncCache`, and each once more with a weight that a type of Blood says (`SyncWeightedCache`, `UnsyncWeightedCache`, `impl quick_cache.Weighter<u64, str> for Lengths`). A `Lifecycle` of one's own does not cross.
- By hand: the `async` forms. Four tests with a hundred tasks run 100 rounds and not 2,000 or 5,000.
- A call that waits for the value of somebody else (`get_value_or_guard`, `entry`) holds a thread of Blood's pool meanwhile. For the `async` forms the pool gets another one.

### crossbeam-channel

- **464 tests** of its own: 438 pass, 206 of them on wasm32 (the others need threads). 6 are stopped by a gap, a channel that is sent through a channel of its own type (`own-type-in-bounds`, bug 26). 20 mean something in Rust only: 17 are about the syntax of `select!`.
- 22 types, 103 functions. A `Select` borrows from the channels that it was given, so these end after it. For times, the mark `with` makes `never_instant` and `recv_instant`. Blood has no `select!`: a test says `sel.recv(r)`, `sel.select()` and `oper.recv(r)`.
- The `Select` of the bridge holds a clone of each end that was added. So a channel counts as connected until `sel.release()`, as it does in Rust until the borrow is over.
- A task that waits in a call of Rust keeps its thread of Blood's pool, and the pool gets another one only every 200 ms. So the suite runs with `BLOOD_THREADS=128`: a hundred tasks that wait for each other (`goroutines::main`) have a thread each, as in Rust.
- No result depends on how fast the machine is, unlike in Rust: what must not fire is an hour away, threads wait for each other instead of for a time, and times are compared with when the timer was made. The suite passes while its processes are stopped for 1.5 s again and again.

### petgraph

- **422 tests** of its own: 416 pass, all but 9 of them on wasm32, too (those start a process to see a panic). 6 call private functions. The crate's property tests are behind a feature and not in the list.
- 346 types, 3,028 functions: `Graph`, `StableGraph`, `GraphMap`, `MatrixGraph`, `Csr` and `List`, directed and undirected, with values of Blood as weights, their iterators and walkers, `Acyclic`, `UnionFind`, and all algorithms that the tests call.
- **By hand: 155**, more than in any other bridge. 129 of them have one reason, `functions-by-trait`: an algorithm is a free function for every `G: IntoEdges`, and Blood has no name for it with a `&DiGraph<N, E>`. That gap is worth the most here.
- **Different from Rust:** `NodeIndex` and `EdgeIndex` are plain values (`node.index`). Costs are `i32`, `f32` or `f64`, each with a function of its own. An iterator of edges and each edge that it gives have to be released; `listed()` gives all at once as values. A weight of Blood stands in a `Dot` as its `Show` text, so without the quotes of Rust's `Debug`.
- The bridge takes 2.5 minutes to build, for wasm32 4, and the suite 10 to 17 s.

### tiktoken-rs

- **Works:** `cl100k`, `encode_ordinary`, `decode`, `decode_bytes`. With all methods also `encode_with_special_tokens`, `count_ordinary`, `split_by_token`.
- **Left out:** `encode`, `count` and `special_tokens` (a set of `&str`).
- Exposing all of `CoreBPE` needs `rustc-hash` among the bridge's dependencies, see bug 7. Other vocabularies than `cl100k` were not tried.

### sqlparser

- **Works:** the whole syntax tree as Blood data, 570 types (320 enums, 250 structs), from text to tree and back.
- **By hand:** `parse` and `to_sql` with an enum for the dialect (`&dyn Dialect`). The parser itself (`Parser`, the tokenizer, dialects of one's own) is not exposed.
- It is the largest import: about 20 s from nothing on a quiet machine, about a second after an edit.

### rayon

- **Works:** `par_sort` of Blood's values, parallel `map`, `filter_map` and `sort_by_key` with closures of Blood that threads share, and the parallel iterators of `indexmap`.
- **By hand:** all of it: parallel iterators are traits with `impl` results. An alias with `traits = [ParallelIterator]` and a list of methods gives `for_each` and `count`. See bug 3.

### opendal

- **Works:** `Operator` with the services `memory` and `fs`, 301 functions of 34 types, 47 of them `async`, and each of those can be started and waited for later. Read, write, stat, list, delete, copy, rename and exists with all their option structs; readers, writers, listers and deleters in pieces; errors by kind; layers for retries and timeouts. 20 operations give the same results and error messages as in Rust, in memory and on disk.
- **Names:** Blood keeps `copy`, `clone` and `release` for itself, so a method called so gets a `_`: `op.copy_("a", "b")`.
- **By hand:** nothing but the runtime. Layers are `op.layer_retry_layer(..)` and `op.layer_timeout_layer(..)`. `Timestamp`, `Metadata`, `Entry` and `Error` cross as types of the bridge's own (`expose(as = ..)`).
- **Left out:** 114 methods. No service on the network was tried.

### tantivy

- **Works:** 303 functions of 49 types. Schemas with fields of text, numbers, dates, `bool`, bytes, IP addresses, facets and JSON; an index in memory or in a directory that is opened again; adding, committing, rolling back, deleting by term; `QueryParser`, and term, phrase, fuzzy, regex, range and boolean queries; the best documents with their scores, or ordered by a fast field; counts, facets, aggregations as JSON; snippets; documents as values, as JSON and as structs of Blood's. 10 queries over 200 documents give the same documents, scores to the bit and error messages as in Rust.
- **By hand:** 14 functions: `search` with the collectors other than `Count`, and values of a document. `Field`, `DateTime`, `Facet` and `TantivyError` cross as types of the bridge's own.
- **Left out:** collectors, tokenizers, merge policies and directories of one's own.

### datafusion

- **Works:** 238 functions of 26 types. SQL with joins, windows, `CREATE TABLE`, parameters and options that forbid writing; data frames (filter, select, aggregate, join, union, sort, views); CSV and Parquet, read and written; tables in memory from Blood's lists; results by column, by row and as structs; errors by kind; a closure of Blood's as a scalar function, which gets whole columns and is called from several threads. 8 queries give the same tables and messages as in Rust.
- **Size:** features `parquet`, `sql`, `string_expressions`, `unicode_expressions` only, 253 crates. The dependencies took 4.5 min on a busy machine with 16 cores, the bridge alone 39 s. The library has 550 MB, 118 MB of it code. The suite takes 50 s on an empty database, 8 to 20 s after that.
- **Needs a trick:** it asks for Rust 1.95, and the pinned compiler is a 1.95 from before four of its features were stable. The bridge turns them on for six packages with `profile-rustflags`. A newer compiler makes that unnecessary.
- **By hand:** 5 functions, for columns, functions of SQL and values. Lists of expressions and record batches are lists with a name: `frame.select(exprs)`. Columns cross as seven kinds of lists; decimals become `f64`, and nested types text.
- **Left out:** `SessionConfig::with_extension` (it asks for a `TypeId`), aggregate and window functions of one's own, streams of results.

### Containers: petgraph, smallvec, arrayvec, crossbeam-channel, quick_cache, lru, dashmap, slotmap

They hold any type of Blood, and objects of Rust's where the crate does not ask for `Clone`. One to three tests each.

| Crate | In the bridge | Left out |
|---|---|---|
| `petgraph` | `DiGraph` (34 methods), `DiGraphMap` (17), `astar` and `toposort` by hand | see [petgraph](#petgraph) |
| `smallvec` | `SmallVec<[T; 4]>` (37) | see [smallvec](#smallvec) |
| `arrayvec` | `ArrayVec<T, 8>` (23) | see [arrayvec](#arrayvec) |
| `crossbeam-channel` | `Sender` (9), `Receiver` (7), `bounded` and a `receive` that waits by hand | `recv` and `recv_timeout` (their error types are not exposed), `iter`, `select!`, deadlines |
| `quick_cache` | 6 listed methods; with all methods 19 | `iter`, `entry`, guards, caches with weights or a lifecycle |
| `lru` | `LruCache` (36), `cache` by hand | `iter`, `iter_mut` |
| `dashmap` | `DashMap` (24), `Ref`, `RefMut` | `iter`, `entry`, `try_get`, `Ref::map`; `DashSet` was not tried |

Most of these are an alias or a function away: the driver's note says which.

### wasmtime

- **Works:** modules from text and bytes, what they import and export, `Store<T>` and `Linker<T>` with a state of any type of Blood, host functions that are closures of Blood with a state of their own and that see the `Caller`, its state and its memory;
  typed and untyped calls, memories, globals, tables of functions, linking of modules, `InstancePre`, fuel, epochs with a deadline or a closure, traps as `Reason.Trap(.MemoryOutOfBounds)` with the functions that were running. What a host function fails with
  comes back to the caller as it was. 34 types and 268 functions, of them 59 of `Config`.
- **Signals:** wasmtime's handlers come after Blood's and pass on what is not theirs. Traps of WebAssembly are values, also on threads of Blood's and inside each other. A trap of Blood's in a host function ends the program, as in every closure. A fault outside of WebAssembly still gets Blood's report (bug 25).
- **A store** is a `Context` in every call that takes `impl AsContext` or `impl AsContextMut`. A store and a caller give it with `as_context_mut()`.
- **By hand:** 18 functions and types: values (`Val`, `Ref`), `Linker` methods that give `&mut Self`, and types of modules. `func_wrap` and `TypedFunc` have one function for each of some signatures.
- **Left out:** references as values (`Val` with a function or an `externref` in it: a `Value` says only whether it is null; functions go through tables and exports), `Store::limiter`, `SharedMemory`, tags, `Module::deserialize` (`unsafe`), components, async, and WASI: `wasmtime-wasi` brings tokio and was not tried.
- **Programs of Blood inside:** `wasmtime/src/wasi.blood` is a host for `wasm32-wasi` whose six functions of WASI are closures of Blood. Every program of `just wasm` runs in it, and writes and ends as in node. They need only `fd_read`, `fd_write`, `proc_exit`, `random_get`, `clock_time_get` and `sched_yield`; a file or an argument would need more.
- **Not the newest:** 48 and later need `MaybeUninit<[T; N]>::as_mut`, which the nightly in `rust-toolchain.toml` does not have. 52.0.1 is the newest release.
- From nothing the library takes 7 minutes of processor time, about 2 min 20 s here, and with the dependencies in kache 9 s.

### typst

- **Works:** a `World` whose files and packages come from a closure of Blood's, with the fonts of typst-assets and others from bytes; `sys.inputs` from texts or from any value with serde, the date, documents with their pages, sizes, texts and what they say about themselves, errors and warnings with file, line, column, hints and the calls that led there, PDF with its standards, SVG, and `query` with the answer as values of Blood. PDF and SVG of the readme's document are byte for byte what Rust makes alone.
- **By hand:** the trait `World`, which Blood cannot implement, so the bridge has one that remembers each file until `forget`; and what stands in `&[Page]`.
- **Left out:** HTML, PNG (`typst-render`), bundles, files attached to a PDF, downloading packages (the closure is asked for their files), and looking at the content of a document other than by `query`.
- typst remembers what it has compiled for all worlds of a process: a program that runs for long calls `typst.evict`.
- From nothing the dependencies take about 17 minutes of processor time, 3 min 49 s here, and with them in kache the library takes 11 s. The suite takes 5 s. The library has 221 MB, 1.3 GB with what cargo keeps.

### bevy

- **Works**, without a window: entities with components of Blood's types, queries about up to three of them, filters, resources, commands, messages, systems that are closures of Blood with a state, their order, all schedules of `App`, fixed steps, `Time`, `MinimalPlugins`, `run`. Systems run side by side on Bevy's threads.
- **How:** components by layout and queries built at run time, which Bevy has for scripts. `app.component<Position>("Position")` gives the handle that stands for a type, `app.transform()` the one for Bevy's own `Transform`, so that both are in one query. [tasks/bevy.md](../tasks/bevy.md) has what Blood writes for each thing in Rust.
- **By hand:** everything with a type of Blood or a system in it (`crate-traits`, `closure-by-trait`). `World`, `Entity`, `Commands`, `EntityCommands` and `Time` are exposed.
- **Left out:** Bevy's other components in a query with Blood's (each needs methods by hand), states, observers, hooks, run conditions, assets, windows and rendering. tasks/bevy.md orders them by feature.

## Crates that are imported

Named in `package.blood` and nothing else: no bridge, nothing by hand. Each is in `tests/imports/<crate>` with its public-facing tests in Blood, and `ratchet.tests` there has the stage of each:
`passes`, `fails` (compiles, and the result is wrong, or it traps), or `missing` (does not compile, and names the feature of `features.toml` that it needs). The numbers are those of 2027-01-02.
`just import <crate>` runs one, no gate does.

| Crate | Version | Functions, left out | Tests | pass | fail | missing | What blocks the most tests |
|---|---|---|---|---|---|---|---|
| `jiff` | 1.2.0 | 1204, 506 | 1737 | 1390 | 5 | 342 | `impl_arg.into.lifetime` (211) |
| `moka` (`sync`) | 0.12.16 | 74, 119 | 73 | 14 | 1 | 58 | `generics.rust_type` (45) |
| `image` (`png`, `jpeg`) | 0.25.10 | 604, 655 | 200 | 56 | 0 | 144 | `generics.rust_type` (116) |
| `scraper` | 0.29.0 | 272, 399 | 32 | 27 | 0 | 5 | `impl_result.iterator.unnamed` (2) |
| `ratatui` | 0.30.2 | 2823, 1438 | 1327 | 539 | 0 | 788 | `impl_arg.into.lifetime` (214) |
| `url` | 2.5.9 | 261, 236 | 136 | 98 | 0 | 38 | `fn.hidden.beside_all` (10) |

The tests of `jiff` that fail are bug 29. The one of `moka` traps in a closure, which ends the program (`closure.trap_inside`).

## What the bridge can do, by kind of feature

The table of kinds and positions is in [bridge.md](bridge.md#where-each-kind-can-stand).

| Feature | State |
|---|---|
| Values: numbers, structs, enums, texts, lists, maps, trees | works, in both directions. |
| Objects | works, with one `release`. Lists and maps of them (`Vec<Object>`) move as a whole, and slices of them are lent. Not: `Arc<Object>`; an alias `Shared<T> = Arc<T>` does it |
| References that Rust gives (`&T`, `&mut T`, `&mut V` of a map) | works, tied to the owner |
| Types that borrow (`Match<'h>`, `Drain`, guards, `&Slice<K, V>`) | works |
| Iterators | works in `for`. Not: adapters with closures that stay in the type |
| Closures for the time of a call | works, also with values of a type parameter, and closures that fail |
| Closures that Rust keeps | works: a state and a function. Not: `Copy`, one type parameter for two closures |
| Closures that Rust gives | works as an object with `call` |
| Type parameters: containers of any type of Blood | works, with `Clone`, `Eq`, `Ord`, `Hash`, `Debug`, `Display`, `Default`, `Copy` and serde as bounds. Not: a trait of the crate's own |
| Exact numbers in containers | works for whole numbers of up to 64 bits, where the bridge asks for it |
| `async` | works with any runtime that the crate names. Operations can be started, waited for, selected, cancelled |
| serde | works, for a type of the crate by `with = [to_string(T = Map)]`. Not: an object inside a value of Blood |
| Traits | `next`, `to_string`, `duplicate`, `eq`, `cmp`, `hash`, `default`, `from_str` by themselves; any other trait by `traits = [..]`, also operators, `From`, `FromIterator` and `Extend` |
| Ranges, lists of pairs, anything that can be gone through | work: a range is two arguments |
| `impl Trait` and `T: Trait` for a trait of a crate's own | works for the types that the mark names: `with = [layer(L = Retry)]` |
| Macros (`select!`, `json!`, `#[tokio::main]`) | no meaning in Blood |

## Limits by design

- Only the packages of the project that is built can have Rust crates, by `crates` or by a bridge (`dir`, one for each package): a package that is used as a dependency cannot bring its own.
- An import: one version of each crate for the whole project, and one `profile`. The `exact` numbers that one crate asks for are made for all of them.
- An import leaves out `async` functions, constants, macros and statics, what is `#[doc(hidden)]` or begins with `__`, what needs a type of a crate that is not in the list (the reason says which to add), and a form of a type of std that has no name, as `Arc<K>`.
- An import needs Linux on x86-64 and rustup with nightly-2026-02-03. A folder with a `Cargo.toml` beside `package.blood` cannot name crates.
- An object is released by hand, also a `T.Mut` that a builder's setter returns: `builder.unicode(true).release()`.
- `a.eq(b)`, not `a == b`: traits in Blood are pure, and a call into Rust is not.
- About 250 Blood tasks can wait in calls at the same time (`max(256, 16 x processors)` threads). Started operations have no such limit.
- A trap inside a closure that Rust calls ends the program. So does a stack overflow in Rust.
- A library in which something asks for the `TypeId` of a type parameter, or keeps code that makes one (`async_trait`, `erased_serde`, a rayon closure that reads a `T`), is refused as a whole if it is a bridge's; an import leaves out the functions that lead there. For values that are kept as `dyn Any` there is a mark, `blood::keeps_any`, and for a crate that asks for types, or keeps what makes values, another, `blood::tells_types(16)`, with a number of types that is fixed when the library is built.
- A generic function is compiled for each combination of sizes: `(3 + exact numbers)^parameters` times. Four parameters would be expensive.
- `T: Copy` of more than 64 bytes traps at its first use, not when it is compiled.
- A straight chain of more than 64 types, each in the next, is refused. A ring of types, as in a syntax tree, is not.
- wasm32: a panic of Rust ends the machine, unless `std` is built to unwind (bridge.md, section 1). No threads.
- x86-64 needs AVX2, unless `BLOOD_CPU` says something else for both sides.

## Known bugs

Add new ones at the end of the table, with the smallest program that shows it. "Seen" says when it was last tried.

| # | Where | What happens | Way around | Seen |
|---|---|---|---|---|
| 10 | compiler | In a function that gets `mut a`, an object that borrows, a text made in the argument of a call on `a` is refused (`BorrowedReturn`): `a.grow("${a.len()}!")`. The cause is known: a BIR function does not carry what a call lets escape (`own_call_inout_loans`, `compiler/prove/verify_bir_own.blood`). It is a redesign: the table of what escapes has to go into the format of BIR, and the verifier, which trusts nobody, has to check it. Assuming it for each argument refuses right code, as the comment there says | a `let` before the call. It also refuses a closure that gets a `mut` and adds to a list outside of itself, if the object is used again afterwards, `LenderKilled`: `queries.change1(q, { _, mut h => lines.push(line) })`. There, change first and look in a second call | 2027-01-01 |
| 11 | compiler | A new test in a package with many tests checks the whole package again (about 1 s). Cause unknown, start at `compiler/query/wave/engine.blood` | none | reported 2027-01-01 |
| 12 | compiler | A new name for a struct or enum that is in the signature of a function makes the whole image anew: 126 of 126 functions, 1.0 s against 0.2 s. It is not about errors, as was reported: a new name for an error in `fails`, a type used only inside a body and one more parameter are patches. `BLOOD_DEV_STATS` has no reason in `.miss`, so it is decided before `x64_project_delta` (`compiler/emit/dev/x64.blood`) | none | measured 2027-01-01 |
| 17 | std | A value with a `Mutex` or an atomic in it, lent to Rust as `&T` or `&[T]`, is refused only by accident: by `let _ = x` in `std/ends.blood` and `let _ = value` in `std/rust/any.blood`. Without these lines a change would reach only a copy. `blood check` accepts it if the type has `impl std.Ends` by hand, and only a build or test refuses it, with a message about `.clone()` in `std.rust.hold`. Without such an impl the hint asks for `@derive(std.Ends)`, which does not help. No test fails if the lines go. A bound of its own needs a new marker trait next to `Shareable` (`compiler/own/types/classify.blood`, the kinds of bounds and their codec) | keep both lines; a check of its own is missing | review, 2027-01-01 |
| 21 | compiler | A test that ends with `?` on an error of a crate prints its type and tag only, `returned error opendal.OpendalError (tag 1)`, and not its message | `try`, then `assert` on the message | 2027-01-01 |
| 22 | compiler | 21 of the 407 tests of the fork's `compiler/drive_core/workspace` fail here, most with `PkgFault` (tag 3) for external packages, two in `dc_expect`. No gate runs them. Cause not looked for | none | 2027-01-01 |
| 23 | compiler | What a link cannot use is refused with `unprovable package link inputs (dev)`, without the file and the reason. Seen with a library over the limit, which was 512 MB and is 2 GB now | look for a file that is missing, too large or a linker script | 2027-01-01 |
| 24 | driver | `rows.into_iter().map(|x| -> Result<T, E> { .. }).collect::<Result<Vec<T>, E>>()` for a type parameter `T` is refused: std may reuse the room of the old list, and keeps the address of code for that | a loop that pushes | 2027-01-01 |
| 25 | std | Blood's handler for SIGSEGV, SIGILL and SIGFPE raises the signal again to end the program by it, and relies on `SA_RESETHAND` for that. If a library has put its own handler before it that passes the signal on, as wasmtime does, the handler gets the signal a second time and ends the program with `exit 139` instead. The report is complete. `wasmtime/src/ends_tests.blood` has it | none needed. `signal(signo, SIG_DFL)` before the `raise` in `compiler/llvm/llvm_crash_unwind.blood` would do | 2027-01-01 |
| 26 | compiler | A type cannot use itself as the argument of a type with a bound that it derives: `pub struct Need<T: std.Show> { pub v: std.Vec<T> }`, `@derive(std.Show) pub struct Link { pub next: Need<Link> }` gives `no impl of std.Show for Link`. Start at `compiler/check/types` | none | 2027-01-01 |
| 27 | compiler | A view chosen by `if` as an argument is refused in `lower`: `linear struct Handle { n: i64 }`, `priv fn n_of(h: Handle) -> i64 { h.n }`, `n_of(if first { a } else { b })` gives `BIR ownership rule FillOccupied` or `LinearAtExit` | `if` around the calls, or `chosen ?? b` with an `Option<view Handle>` | 2027-01-01 |
| 28 | compiler | While the result of a call lives, no argument of it can be moved, ended or set, even if the signature says that the result borrows from another one. Without any import: `fn pick(text: str, other: str) -> view str from { text }`, `let got = pick(text, other)`, `other = ""`, and `got` after that gives `BIR ownership rule LenderKilled` | end `other` later, or in a block around the call. [Draft](../tasks/blood-issues/result-borrows-from-every-argument.md) | 2027-01-01 |
| 29 | driver | A `Duration` of more than 292 years arrives as the longest that Blood has, without a word, as Blood counts nanoseconds in an `i64`: `pub fn forever() -> Duration { Duration::MAX }`. Five tests of `tests/imports/jiff` fail by it | a number of seconds, or the crate's own type (`jiff.SignedDuration`) | 2027-01-02 |
| 30 | compiler | A view of a number that a `match` takes out of a moved `Option` counts as a borrow of its new name: with `all: Option<view u64>`, `match move all { .Some(ok) => .Some(ok), .None => .None }` is refused with `view_escapes`. A view of a text or a struct is not | give `all` itself | 2027-01-01 |

Smaller things that are known: a closure that Rust keeps, or that gets a `mut`, costs 2.5 ns more per call than one that Rust only borrows. `None` for an object as an argument still makes a box. Arrays of values that have to be ended cannot be taken apart
in Blood. A type parameter that the user never wrote (`T0`) appears in some messages and has to be written if the others are. A pool of eight x64 workers is shared by all sessions of a user.

**Wants a second reader:** `check_loaded_raw` in the fork's `compiler/own/check/closures.blood`, and the changes to ownership (`LoanMeta.alone`), to the layout digest and to the x64 backend: they are in the core of the compiler.

## Never run

- macOS, Windows, arm64, musl, and 32 bits other than wasm32. Addresses and allocators were written with them in mind, no more.
- `wasm32-unknown-unknown` through wasm2c. In a browser only the page library of `e2e/wasm` ran, once and by hand, in Firefox 160: it gave what it gives in node.
- TLS. A server with real traffic.
- Miri, valgrind, a race detector. The address sanitizer ran once on `kinds` of depth 1 and on one shard of depth 2.
- All combinations of kinds of depth 3 on anything but x64 `--dev` (there 29,869 cases were run once, 45 minutes).
- **25 tests of the fork fail on the machine where this was made**, which has clang 18 and not `clang-23`: 13 of 34 in `compiler/llvm/llvm_ccall_tests.blood`, 1 of 3 in `compiler/llvm/wasm_trap_latch_tests.blood`, 11 of 44 in `compiler/emit/dev_x64_tests.blood`. 19 of them are
  put down to the missing `clang-23`; for 6 of the last file the cause is unknown, and they failed before the last changes as well. They have to be run where `clang-23` is. So does the fork's changed CI file, which has never run.

## Where to go on

### The order of work

1. **Before the next crate** (from a review of the design; each is small):
   - **The matrix as a test.** A generated crate with 71 kinds in 17 positions, 1,207 cells, each `works` or `refused: reason` in a text file that is checked in. On 2027-01-01 by hand: 660 work, 547 refused. `just build` runs `blood check` on our own packages since then.
   - **Split the shared lists.** The package lists in the justfile and `gaps.toml` are single lines and one file that every port changes. One file for each gap, and packages found by directory.
   - **A speed gate that counts instructions.** Times on a shared machine are too noisy to fail on. Counting by `ptrace` steps worked without special rights.
   - One current reference: done, [bridge.md](bridge.md).
2. **The gaps, by what they unblock.** By tests: `crate-serde` (3, a key inside a value). By functions written by hand, which every next crate will need again: `other-instances`, `lists-of-objects`.
3. **The porting loop** of [add-crate.md](add-crate.md) for the crates in the table above: port the crate's own tests, collect gaps, build, judge, again. tokio has over 1,500 tests: split it by file.
   For tokio on wasm32 begin with the five features named above.
4. **A skill for a bridge by hand** that does this loop by itself and knows when to stop ("When to stop on a gap" in add-crate.md).
5. **New crates** after that.

Larger changes that the same review proposes, none of them urgent: only the driver decides what crosses (the renderer now drops nothing in the matrix, but 42 places still can); facts of a type computed once; closures share the code of parameters and results; one way for serde instead of two.
An open question of naming: `visible` and `expose` differ in whether a method that cannot cross is an error, which neither name says.

**For the merge into Blood itself:** the fork is 179 commits and 288 files with 18,572 new lines on top of `a17279c`. No reviewer takes that at once: cut it by feature, along the kinds of the view. Upstream's rules ask for `schema_version: 1` for a first version.

### How to set up

1. `git submodule update --init` fetches the fork into `blood-fork/`, at the commit at the top of this page. Blood 0.0.28 has to be installed in `~/.blood/bin/blood`: it compiles the fork's compiler.
2. `just blood` builds the compiler and the store of its standard library, `logs/blood-core3` and `logs/std-core3`. It never replaces a pair. For another one: `export BLOOD_COMPILER=.. BLOOD_STD_STORE=..` for every later command.
3. `just check`. `rust-toolchain.toml` names the nightly, and rustup fetches it with the first `cargo` command.
4. For wasm: `rustup target add wasm32-wasip1 wasm32-unknown-unknown`, node, wabt (`wasm2c`), clang.

| Command | What it does | Time |
|---|---|---|
| `just build` | compiler, driver, tools, every library and view, `blood check` of every package | 1 min 41 s from nothing with the compiler there and some dependencies in kache, 1.3 s if nothing changed |
| `just check` | `just build`, then the tests of the driver, our own suites on strict x64, the refused uses, the ratchet of `rust` and `kept` | with an edit of the driver about 30 s, build included |
| `just verify` | `just check` and LLVM debug and release, wasm32, all eight shards of `kinds`, `edits` | after the build 5 min, 4 min 16 s of it `kinds` |
| `just blood` | compiler and std store from `blood-fork/` | 1 min 18 s, 9 min of CPU |
| `just rust` | driver, tools, and the Rust library and view of every package | 6 min the first time, 6 to 8 s if nothing changed. Once 2 min 17 s after other recipes had run: cargo built dependencies again, cause not looked at |
| `just test`, `just full` | parts of the gates: our own suites on strict x64 and the refused uses; also with LLVM, and the plugin | |
| `just refused` | only the uses that must be refused | 16 s |
| `just port indexmap` / `full` | the suite of one crate, strict x64 or all three modes: bridge, tests, pending tests, ratchet. In no local gate; each pull request runs all | 29 s / 40 s |
| `just import url` | the tests of a crate that is imported as it is, and its ratchet. In no gate | not measured |
| `just example borrowing`, `just examples` | builds, tests and runs one project of `examples/`, with what it must refuse and what it prints; the names of all. `accept` at the end writes the compiler's messages and the program's output into its `expected/` anew. In no local gate; each pull request runs all | 1 to 3 s, 35 s the first time on a busy machine |
| `just site` | builds the website twice, compares the two, and tests it in Firefox. In no local gate; each pull request runs it and keeps the site for 7 days as the artifact `site` | 1 to 2 min, 3 min from nothing on 4 busy cores |
| `just port-wasm indexmap`, `just ports` | the same suite on wasm32; the names of all | |
| `just port-check indexmap`, `just coverage` | the mapping of tests, and `docs/coverage.md` | under 1 s |
| `just port-list indexmap` | the crate's tests from its source; needs the network | 4 s |
| `just kinds 2 0/8` | one of eight shards of all kinds in all kinds: 715 cases pass, 640 are refused with a reason | 2 min |
| `just edits` | 30 random edits of each of 4 programs against builds from nothing | about 45 s |
| `just loop-time` | 0.5 s from an edit to the verdict, 1.2 s with a new test; fails above 1.5 s | 12 s |
| `just wasm` | our own suites on wasm32 | 62 s |
| `just demo`, `just demo-server` | grep and HTTP server next to Rust's | 6 s, 65 s |
| `just bench`, `bench x64`, `bench-net`, `bench-aio`, `bench-formats`, `bench-generic`, `bench-containers`, `bench-wasm` | the tables of performance.md | 5 to 32 s each |

Times of 2027-01-01 in a fresh clone, 16 threads, with a load of 15 to 30 from other work.

**On GitHub** each pull request runs all of it, on machines with 4 cores (`.github/workflows/pull-request.yml`): `just check`, each part of `just verify`, `just port` of each crate, `just example` of each folder in `examples/` and `just site` have a job of their own. About 20 run at once. Most take 2 to 5 min, `datafusion` 13 min, and the compiler 10 min, which is kept until `blood-fork/` or the way it is built changes. A whole run took 16 min without that. An example without a test is an error.

A merge to `main` also makes a release and the website, and both are published when somebody approves it: [how](../landing_page/README.md).

- While you work: `just check`. On a crate: `just port <crate>`. Before a merge: a pull request, which runs `just verify` and every crate. A crate that is red there is run here with the command that its job shows.
- The fork's own tests for the import, 137, in `blood-fork/`, with the new compiler as the host: `BLOOD_STD_STORE=../logs/std-core3 ../logs/blood-core3 test --dev --timeout=120 compiler/rustimport` (2 min). Without the longer time limit some fail on a busy machine.
- The tests of the driver and the tools: `cargo test --release` at the root (1 min with the build).

### Traps

- **The library and the compiler have to be from the same day.** After a change of the driver or a new pair run `just rust`. If a library is stale Blood says so, but a changed `RUSTFLAGS` or `BLOOD_CPU` it cannot see.
- **A `rust-out/` cannot be moved:** the view names the sources by relative paths.
- **A new compiler needs a new std store**, under a new name. A store that exists is not written again.
- **A green `blood test` does not mean that the import is fine:** only what a test uses is compiled. `blood check` in the package looks at everything.
- **Read what `cargo blood build` prints.** Something missing in Blood has its reason there, and mostly the line to add.
- **Two green changes can be wrong together**, as every new kind of value meets every old position. After a merge run `just check`, not only the suite at hand, and `just verify` before the result is pushed.
- **A wrapper by hand hides a gap.** Each has the line `By hand: <gap>.` in a port, so that it goes when the gap is closed.
- **`expose(exact = [..])` and types with two parameters** make a library slow to build: look at the time of `just rust` after adding one.
- **Scratch space:** databases of Blood and cargo's build directories grew to tens of gigabytes in some rounds. Each agent or worktree should have a limit, and name what can be deleted.
- **Measure on a quiet machine**, or take the least of many runs.
