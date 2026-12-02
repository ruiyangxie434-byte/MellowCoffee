#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Backup', 'Restore')]
    [string]$Mode,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$FilePath,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$DatabaseHost,

    [Parameter(Mandatory = $true)]
    [ValidateRange(1, 65535)]
    [int]$Port,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$AdminUsername,

    [string]$ClientPath
)

$ErrorActionPreference = 'Stop'
$backupPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($FilePath)
$partialPath = $null
if ($Mode -eq 'Backup') {
    if (Test-Path -LiteralPath $backupPath) { throw '目标路径已存在，请选择新的备份文件名。' }
    $backupFolder = Split-Path -Parent $backupPath
    if (-not (Test-Path -LiteralPath $backupFolder -PathType Container)) { throw '备份文件所在的文件夹不存在。' }
    $partialPath = Join-Path $backupFolder ('.mellow-' + [guid]::NewGuid().ToString('N') + '.sql')
    if (-not $ClientPath) { $ClientPath = 'mysqldump.exe' }
}
else {
    if (-not (Test-Path -LiteralPath $backupPath -PathType Leaf)) { throw '找不到要恢复的备份文件。' }
    if (-not (Select-String -LiteralPath $backupPath -Pattern '^USE `mellow_coffee`;$' -Quiet)) {
        throw '备份文件缺少 mellow_coffee 的数据库声明，请使用本脚本生成的备份。'
    }
    if (-not $ClientPath) { $ClientPath = 'mysql.exe' }
}

$client = Get-Command -Name $ClientPath -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($null -eq $client) { throw '未找到 MySQL 客户端，请用 -ClientPath 指定可执行文件的完整路径。' }

$clientOptions = @(
    '--no-defaults', '--protocol=TCP', "--host=$DatabaseHost", "--port=$Port",
    "--user=$AdminUsername", '--default-character-set=utf8mb4'
)
if ($Mode -eq 'Restore') { $clientOptions += '--connect-timeout=5' }
$securePassword = Read-Host "请输入 MySQL 管理员 $AdminUsername 的密码" -AsSecureString
$previousPassword = [Environment]::GetEnvironmentVariable('MYSQL_PWD', 'Process')
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
$previousEncoding = $OutputEncoding

try {
    [Environment]::SetEnvironmentVariable('MYSQL_PWD', [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer), 'Process')
    if ($Mode -eq 'Backup') {
        $dumpOptions = @('--single-transaction', '--no-tablespaces', '--routines', '--triggers',
            '--set-gtid-purged=OFF', '--skip-add-drop-table', "--result-file=$partialPath", '--databases', 'mellow_coffee')
        & $client.Source @clientOptions @dumpOptions
        if ($LASTEXITCODE -ne 0) { throw '备份失败，请检查连接和数据库权限。' }
        [IO.File]::Move($partialPath, $backupPath)
        Write-Host "备份已保存到 $backupPath"
    }
    else {
        $checkDatabase = "SELECT COUNT(*) FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = 'mellow_coffee';"
        $found = & $client.Source @clientOptions '--batch' '--skip-column-names' "--execute=$checkDatabase"
        if ($LASTEXITCODE -ne 0) { throw '连接恢复目标或检查数据库失败。' }
        if ([string]$found -ne '0') {
            throw '目标实例已存在 mellow_coffee，恢复已停止。请指定隔离的空实例。'
        }

        $OutputEncoding = [Text.UTF8Encoding]::new($false)
        Get-Content -LiteralPath $backupPath -Encoding UTF8 | & $client.Source @clientOptions '--batch' '--binary-mode'
        if ($LASTEXITCODE -ne 0) { throw '恢复失败，请检查目标实例中已导入的内容。' }
        Write-Host '备份已恢复到目标 mellow_coffee 数据库。应用账号和角色可按 README 单独配置。'
    }
}
finally {
    $OutputEncoding = $previousEncoding
    [Environment]::SetEnvironmentVariable('MYSQL_PWD', $previousPassword, 'Process')
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    $securePassword.Dispose()
    if ($partialPath -and (Test-Path -LiteralPath $partialPath -PathType Leaf)) {
        Remove-Item -LiteralPath $partialPath
    }
}
