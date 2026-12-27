[CmdletBinding()]
param(
    [string]$Compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
)

$ErrorActionPreference = 'Stop'
$pythonVersion = '3.14.11'
$runtimeHash = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
$runtimeUrl = "https://www.python.org/ftp/python/$pythonVersion/python-$pythonVersion-embed-amd64.zip"
$outputPath = Join-Path $PSScriptRoot 'dist'

if (-not (Test-Path -LiteralPath $Compiler -PathType Leaf)) {
    throw 'Install Inno Setup 6 or specify the full path to ISCC.exe with -Compiler.'
}

$tempParent = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\')
$buildPath = Join-Path $tempParent ('PolyP3200-Build-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $buildPath | Out-Null
try {
    $runtimeZip = Join-Path $buildPath 'python-embed.zip'
    Invoke-WebRequest -Uri $runtimeUrl -OutFile $runtimeZip -UseBasicParsing
    if ((Get-FileHash -LiteralPath $runtimeZip -Algorithm SHA256).Hash -ne $runtimeHash) {
        throw 'The embedded CPython archive did not match the published SHA-256.'
    }

    $runtime = Join-Path $buildPath 'runtime'
    Expand-Archive -LiteralPath $runtimeZip -DestinationPath $runtime
    foreach ($file in @('python.exe', 'pythonw.exe', 'python314.zip', 'LICENSE.txt')) {
        if (-not (Test-Path -LiteralPath (Join-Path $runtime $file) -PathType Leaf)) {
            throw "The embedded runtime is missing $file."
        }
    }
    # Keep the embeddable runtime isolated and allow imports from the app folder.
    Set-Content -LiteralPath (Join-Path $runtime 'python314._pth') -Encoding ascii -Value @('python314.zip', '.', '..')

    & $Compiler "/DRuntimeDirectory=$runtime" "/O$outputPath" (Join-Path $PSScriptRoot 'PolyP3200.iss')
    if ($LASTEXITCODE -ne 0) {
        throw 'Inno Setup compilation failed.'
    }
} finally {
    $resolved = Get-Item -LiteralPath $buildPath
    if ($resolved.Parent.FullName -ne $tempParent -or $resolved.Name -notlike 'PolyP3200-Build-*' -or
        ($resolved.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Refusing to remove an unexpected build path: $buildPath"
    }
    Remove-Item -LiteralPath $resolved.FullName -Recurse -Force
}
