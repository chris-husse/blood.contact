# Start

What `blood new start` makes, and what one types to get there: `commands.sh`. `just example start` runs it in an empty home directory with the compiler under test.

With `RELEASE_TEST=1` the commands first install the release `$RELEASE` by the command on the page, and run with that one. `.github/workflows/release.yml` does that with each release, before it is published and after.
`install.ps1` has the command for Windows, which runs there after a release is published, before the website shows it.
