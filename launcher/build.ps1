# Builds launcher\HeyClaude.exe from HeyClaude.cs with the C# compiler that ships with Windows (.NET Framework 4),
# then creates the Start menu shortcut "Hey Claude". Right-click that shortcut (or search "Hey Claude" in Start)
# and choose "Pin to taskbar".
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path $csc)) { $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe' }
& $csc /nologo /target:winexe /optimize+ /out:"$here\HeyClaude.exe" /win32icon:"$here\hey-claude.ico" "$here\HeyClaude.cs"
if ($LASTEXITCODE -ne 0) { throw "Build failed." }
& "$here\HeyClaude.exe" --install-shortcut | Out-Null
"Built $here\HeyClaude.exe and the Start menu shortcut 'Hey Claude'."
