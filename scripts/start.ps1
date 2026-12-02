#requires -Version 5.1
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $projectRoot 'backend\app.py'
$requirements = Join-Path $projectRoot 'backend\requirements.txt'
$frontend = Join-Path $projectRoot 'frontend'
$venvDir = Join-Path $projectRoot '.venv'
$venvPython = Join-Path $venvDir 'Scripts\python.exe'
$dependencyCheck = "import importlib.util,sys; sys.exit(not all(importlib.util.find_spec(name) for name in ('flask','pymysql','dotenv','cryptography')))"
$versionCheck = 'import sys; sys.exit(sys.version_info < (3, 9))'
$pythonPath = $venvPython
$pythonPrefix = @()

if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    $pythonPath = $null
    foreach ($candidate in @('py.exe', 'python.exe')) {
        $command = Get-Command -Name $candidate -CommandType Application -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($null -eq $command) { continue }

        $candidatePrefix = @()
        if ($candidate -eq 'py.exe') { $candidatePrefix = @('-3') }
        & $command.Source @candidatePrefix -c $versionCheck
        if ($LASTEXITCODE -eq 0) {
            $pythonPath = $command.Source
            $pythonPrefix = $candidatePrefix
            break
        }
    }
    if ($null -eq $pythonPath) { throw '请安装 Python 3.9 或更新版本，再运行本脚本。' }

    & $pythonPath @pythonPrefix -c $dependencyCheck
    if ($LASTEXITCODE -ne 0) {
        Write-Host '正在创建项目的 Python 虚拟环境。'
        & $pythonPath @pythonPrefix -m venv $venvDir
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
            throw '创建 .venv 失败。请检查 Python 的 venv 模块和项目目录权限。'
        }
        $pythonPath = $venvPython
        $pythonPrefix = @()
    }
}

& $pythonPath @pythonPrefix -c $dependencyCheck
if ($LASTEXITCODE -ne 0) {
    Write-Host '正在安装后端依赖。'
    & $pythonPath @pythonPrefix -m pip install --disable-pip-version-check -r $requirements
    if ($LASTEXITCODE -ne 0) { throw '后端依赖安装失败。请检查 Python 和软件源连接。' }
}

if (-not (Test-Path -LiteralPath (Join-Path $frontend 'dist\index.html') -PathType Leaf)) {
    $npm = Get-Command -Name 'npm.cmd' -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($null -eq $npm) { throw '前端尚未构建。请安装包含 npm 的 Node.js，再运行本脚本。' }

    Push-Location -LiteralPath $frontend
    try {
        if (-not (Test-Path -LiteralPath 'node_modules\.bin\vite.cmd' -PathType Leaf)) {
            Write-Host '正在安装前端依赖。'
            & $npm.Source ci
            if ($LASTEXITCODE -ne 0) { throw '前端依赖安装失败。' }
        }
        Write-Host '正在构建前端。'
        & $npm.Source run build
        if ($LASTEXITCODE -ne 0) { throw '前端构建失败。' }
    }
    finally {
        Pop-Location
    }
}

Write-Host '正在启动 Mellow Coffee，请在浏览器打开下方显示的地址。'
& $pythonPath @pythonPrefix $backend
if ($LASTEXITCODE -ne 0) { throw "后端进程退出，退出码为 $LASTEXITCODE。" }
