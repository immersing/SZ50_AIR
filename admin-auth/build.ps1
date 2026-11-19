$ErrorActionPreference = 'Stop'
$previousGoModule = $env:GO111MODULE
$previousGoOs = $env:GOOS
$previousGoArch = $env:GOARCH
$previousCgo = $env:CGO_ENABLED
Push-Location (Join-Path $PSScriptRoot "src")
try {
    $env:GO111MODULE = 'off'
    $env:GOOS = 'windows'
    $localGo = Join-Path $PSScriptRoot "..\.tools\go\bin\go.exe"
    $standardGo = "C:\Program Files\Go\bin\go.exe"
    if (Test-Path $localGo) {
        $go = (Resolve-Path $localGo).Path
    } elseif (Test-Path $standardGo) {
        $go = $standardGo
    } elseif (Get-Command "go" -ErrorAction SilentlyContinue) {
        $go = "go"
    } else {
        throw "Go toolchain not found"
    }
    & $go test .
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
    $env:GOOS = 'linux'
    $env:GOARCH = 'arm64'
    $env:CGO_ENABLED = '0'
    & $go build -trimpath -ldflags '-s -w' -o (Join-Path $PSScriptRoot "dist\admin-gateway") .
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
} finally {
    $env:GO111MODULE = $previousGoModule
    $env:GOOS = $previousGoOs
    $env:GOARCH = $previousGoArch
    $env:CGO_ENABLED = $previousCgo
    Pop-Location
}
