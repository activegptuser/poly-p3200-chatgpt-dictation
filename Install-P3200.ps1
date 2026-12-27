[CmdletBinding()]
param(
    [switch]$Remove,
    [string]$PythonExe
)

$ErrorActionPreference = 'Stop'
$installPath = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'PolyP3200'
$startupPath = [Environment]::GetFolderPath('Startup')
if (-not $startupPath -or -not (Test-Path -LiteralPath $startupPath -PathType Container)) {
    throw 'The current user Startup folder is unavailable.'
}
$shortcutPath = Join-Path $startupPath 'Poly P3200 ChatGPT.lnk'
$watcherPath = Join-Path $installPath 'startup.py'
$watcherSource = Join-Path $PSScriptRoot 'startup.py'
$shortcutArguments = '-E -S -B "{0}"' -f $watcherPath
$programFiles = @('probe.py', 'toggle.py', 'startup.py')

function Assert-PlainPath([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Refusing to use a redirected path: $Path"
    }
}

function Find-PythonExecutable {
    if ($PythonExe) {
        return (Get-Item -LiteralPath $PythonExe -ErrorAction Stop).FullName
    }

    $pythonHome = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Programs\Python'
    $userInstalls = Get-ChildItem -LiteralPath $pythonHome -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^Python3\d+$' } |
        Sort-Object { [int]$_.Name.Substring(7) } -Descending
    $candidates = @($userInstalls | ForEach-Object { Join-Path $_.FullName 'python.exe' })
    $candidates += @(Get-Command -Name python.exe -CommandType Application -All -ErrorAction SilentlyContinue |
        Where-Object { $_.Source -notmatch '[\\/]WindowsApps[\\/]' } |
        ForEach-Object { $_.Source })

    foreach ($candidate in $candidates) {
        $windowless = Join-Path (Split-Path -Parent $candidate) 'pythonw.exe'
        if ((Test-Path -LiteralPath $candidate -PathType Leaf) -and
            ($Remove -or (Test-Path -LiteralPath $windowless -PathType Leaf))) {
            return (Get-Item -LiteralPath $candidate).FullName
        }
    }
    throw 'Install the Python 3.11 or newer desktop installer, or pass -PythonExe with its full python.exe path.'
}

Assert-PlainPath $installPath
Assert-PlainPath $shortcutPath
foreach ($name in ($programFiles + @('startup.log', 'dictation.log'))) {
    Assert-PlainPath (Join-Path $installPath $name)
}

$python = Find-PythonExecutable
if ([IO.Path]::GetFileName($python) -ne 'python.exe') {
    throw 'Specify the full path to python.exe.'
}
$pythonWindowless = Join-Path (Split-Path -Parent $python) 'pythonw.exe'
if (-not $Remove -and -not (Test-Path -LiteralPath $pythonWindowless -PathType Leaf)) {
    throw "pythonw.exe was not found: $pythonWindowless"
}
& $python -E -S -B -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'
if ($LASTEXITCODE -ne 0) {
    throw 'Python 3.11 or newer is required.'
}
foreach ($name in $programFiles) {
    $source = Join-Path $PSScriptRoot $name
    Assert-PlainPath $source
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "Source file is missing: $source"
    }
}

$shell = New-Object -ComObject WScript.Shell
$existingShortcut = $null
if (Test-Path -LiteralPath $shortcutPath) {
    $existingShortcut = $shell.CreateShortcut($shortcutPath)
    if ($existingShortcut.Arguments -ne $shortcutArguments -or
        $existingShortcut.TargetPath -ne $pythonWindowless) {
        throw "A different shortcut already exists: $shortcutPath"
    }
}

& $python -E -S -B $watcherSource --stop
if ($LASTEXITCODE -ne 0) {
    throw 'Could not stop the installed P3200 watcher.'
}

if ($Remove) {
    if ($existingShortcut) {
        Remove-Item -LiteralPath $shortcutPath -ErrorAction Stop
    }
    Write-Output 'P3200 automatic startup has been turned off for this account.'
    return
}

if (-not (Test-Path -LiteralPath $installPath -PathType Container)) {
    New-Item -ItemType Directory -Path $installPath | Out-Null
}
foreach ($name in $programFiles) {
    $source = Join-Path $PSScriptRoot $name
    $destination = Join-Path $installPath $name
    Copy-Item -LiteralPath $source -Destination $destination -Force
    if ((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $destination).Hash) {
        throw "Installed file did not match the source: $destination"
    }
}

$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $pythonWindowless
$shortcut.Arguments = $shortcutArguments
$shortcut.WorkingDirectory = $installPath
$shortcut.Description = 'Start the Poly P3200 dictation helper when ChatGPT opens.'
$shortcut.Save()

$registered = $shell.CreateShortcut($shortcutPath)
if ($registered.TargetPath -ne $pythonWindowless -or $registered.Arguments -ne $shortcutArguments) {
    throw 'The P3200 Startup shortcut could not be verified.'
}
Start-Process -FilePath $pythonWindowless -ArgumentList $shortcutArguments -WorkingDirectory $installPath -WindowStyle Hidden
Write-Output "Installed: $installPath"
Write-Output "Startup:   $shortcutPath"
