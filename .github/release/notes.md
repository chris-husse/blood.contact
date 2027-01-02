Blood @VERSION@ with Rust: a Blood package names a crate in `package.blood` and uses it as if it were a package of Blood.

Linux:

```sh
curl -fsSL https://github.com/chris-husse-official/blood.contact/releases/download/@TAG@/install.sh | sh
```

Windows, in PowerShell:

```powershell
irm https://github.com/chris-husse-official/blood.contact/releases/download/@TAG@/install.ps1 | iex
```

It stands beside an official Blood and does not replace it: `~/.blood-rust`, on Windows `%LOCALAPPDATA%\Programs\Blood-rust`.
Like the official one it needs clang and lld. Rust crates also need [rustup](https://rustup.rs): the first build says which toolchain to install.

Rust crates work on x86-64 Linux, and from there for wasm32. On Windows the compiler builds and runs programs without them, and its programs are not signed.
