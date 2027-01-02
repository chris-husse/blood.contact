# What a reader types on Windows to install the release $RELEASE. The job `install` of .github/workflows/release.yml runs it.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$RELEASE = $env:RELEASE
# site: install
irm https://github.com/chris-husse-official/blood.contact/releases/download/$RELEASE/install.ps1 | iex # site-part: url "https://github.com/chris-husse-official/blood.contact/releases/download/$RELEASE/install.ps1"
# site: end
$blood = "$env:LOCALAPPDATA\Programs\Blood-rust\bin\blood.exe"
& $blood --version
& $blood new start
Set-Location start
& $blood check
