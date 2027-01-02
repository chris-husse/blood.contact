# Installs this release beside an official Blood, never over it. Windows x86_64.
$ErrorActionPreference = 'Stop'
$tag = '@TAG@'
$version = $tag.TrimStart('v').Split('-')[0]
$from = "https://github.com/chris-husse-official/blood.contact/releases/download/$tag"
$root = if ($env:BLOOD_RUST_HOME) { $env:BLOOD_RUST_HOME } else { Join-Path $env:LOCALAPPDATA 'Programs\Blood-rust' }
$tmp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid())
New-Item -ItemType Directory $tmp | Out-Null
try {
  $ProgressPreference = 'SilentlyContinue'
  foreach ($file in "blood-$version-windows-x86_64.zip", 'SHA256SUMS.txt', 'blood-install.ps1') {
    Invoke-WebRequest -UseBasicParsing "$from/$file" -OutFile (Join-Path $tmp $file)
  }
  # Blood's own installer checks the sums, unpacks, tries the compiler and puts it into the PATH of the user.
  $shell = (Get-Process -Id $PID).Path
  & $shell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $tmp 'blood-install.ps1') -Version $version `
    -ArchivePath (Join-Path $tmp "blood-$version-windows-x86_64.zip") -ChecksumsPath (Join-Path $tmp 'SHA256SUMS.txt') -InstallRoot $root
  if ($LASTEXITCODE -ne 0) { throw "the installer failed ($LASTEXITCODE)" }
  Write-Host "installed: $root\bin\blood.exe ($tag)"
} finally { Remove-Item -Recurse -Force $tmp }
