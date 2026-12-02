#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$DatabaseHost,

    [Parameter(Mandatory = $true)]
    [ValidateRange(1, 65535)]
    [int]$Port,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$AdminUsername,

    [ValidateNotNullOrEmpty()]
    [string]$MySqlPath = 'mysql.exe'
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$databaseFolder = Join-Path $projectRoot 'database'
$client = Get-Command -Name $MySqlPath -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($null -eq $client) { throw '未找到 mysql.exe，请用 -MySqlPath 指定客户端的完整路径。' }

$sqlFiles = @('schema.sql', 'seed.sql', 'roles.sql')
foreach ($file in $sqlFiles) {
    if (-not (Test-Path -LiteralPath (Join-Path $databaseFolder $file) -PathType Leaf)) {
        throw "缺少数据库脚本 $file。"
    }
}

$clientOptions = @(
    '--no-defaults', '--protocol=TCP', "--host=$DatabaseHost", "--port=$Port",
    "--user=$AdminUsername", '--default-character-set=utf8mb4', '--connect-timeout=5', '--batch'
)
$securePassword = Read-Host "请输入 MySQL 管理员 $AdminUsername 的密码" -AsSecureString
$previousPassword = [Environment]::GetEnvironmentVariable('MYSQL_PWD', 'Process')
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
$previousEncoding = $OutputEncoding

try {
    [Environment]::SetEnvironmentVariable('MYSQL_PWD', [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer), 'Process')
    $OutputEncoding = [Text.UTF8Encoding]::new($false)

    $checkDatabase = "SELECT COUNT(*) FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = 'mellow_coffee';"
    $found = & $client.Source @clientOptions '--skip-column-names' "--execute=$checkDatabase"
    if ($LASTEXITCODE -ne 0) { throw '连接 MySQL 或检查数据库失败。请核对主机、端口和管理员账号。' }
    if ([string]$found -ne '0') {
        throw 'mellow_coffee 已存在，初始化已停止。请检查现有数据库。'
    }

    foreach ($file in $sqlFiles) {
        Write-Host "正在导入 $file。"
        Get-Content -LiteralPath (Join-Path $databaseFolder $file) -Raw -Encoding UTF8 |
            & $client.Source @clientOptions
        if ($LASTEXITCODE -ne 0) {
            throw "导入 $file 失败。若已创建 mellow_coffee，请先检查已导入内容。"
        }
    }
}
finally {
    $OutputEncoding = $previousEncoding
    [Environment]::SetEnvironmentVariable('MYSQL_PWD', $previousPassword, 'Process')
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    $securePassword.Dispose()
}

Write-Host '数据库初始化完成。请按 README 创建应用账号、分配角色并填写 .env。'
