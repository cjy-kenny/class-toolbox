# 创建班级工具箱桌面快捷方式（当前用户 + 公共桌面，存在即覆盖）
param(
    [Parameter(Mandatory = $true)][string]$TargetPath
)

$ErrorActionPreference = "SilentlyContinue"
$shell = New-Object -ComObject WScript.Shell

$desktops = @(
    [Environment]::GetFolderPath("Desktop"),           # 当前用户桌面
    "C:\Users\Public\Desktop"                          # 公共桌面（所有用户可见）
)

$created = 0
foreach ($desk in $desktops) {
    if (-not $desk -or -not (Test-Path $desk)) { continue }
    $lnk = Join-Path $desk "班级工具箱.lnk"
    $sc = $shell.CreateShortcut($lnk)
    $sc.TargetPath = $TargetPath
    $sc.WorkingDirectory = Split-Path $TargetPath
    $sc.Description = "班级工具箱 - 离线班级管理工具"
    $sc.Save()
    if (Test-Path $lnk) { $created++ }
}

if ($created -gt 0) {
    Write-Output "快捷方式已创建（$created 处）。"
    exit 0
} else {
    Write-Output "警告：快捷方式创建失败，可手动把程序发送到桌面。"
    exit 1
}
