param()
$ErrorActionPreference = 'Stop'
Write-Host '================================================'
Write-Host '   班级工具箱 v1.3.2 - 一键安装（免 Python）'
Write-Host '================================================'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $scriptDir 'dist\班级工具箱.exe'
if (-not (Test-Path $exe)) { $exe = Join-Path $scriptDir '班级工具箱.exe' }
if (-not (Test-Path $exe)) {
    Write-Host '[错误] 没找到 班级工具箱.exe，请确认它与本脚本在同一目录（或 dist 子目录）。'
    Read-Host '按回车退出'
    exit 1
}
Write-Host ('[1/4] 找到程序: ' + $exe)

$installDir = 'C:\ProgramData\ClassToolbox'
if (-not (Test-Path 'C:\ProgramData')) { $installDir = Join-Path $env:LOCALAPPDATA 'ClassToolbox' }
New-Item -ItemType Directory -Force -Path $installDir | Out-Null
Copy-Item $exe (Join-Path $installDir '班级工具箱.exe') -Force
Write-Host ('[2/4] 已安装到: ' + $installDir)

Write-Host '[3/4] 创建桌面快捷方式...'
$shell = New-Object -ComObject WScript.Shell
$targets = @([Environment]::GetFolderPath('Desktop'), 'C:\Users\Public\Desktop')
foreach ($desk in $targets) {
    if (-not $desk -or -not (Test-Path $desk)) { continue }
    $sc = $shell.CreateShortcut((Join-Path $desk '班级工具箱.lnk'))
    $sc.TargetPath = (Join-Path $installDir '班级工具箱.exe')
    $sc.WorkingDirectory = $installDir
    $sc.Description = '班级工具箱 - 离线班级管理工具'
    $sc.Save()
}

Write-Host '[4/4] 启动班级工具箱...'
Start-Process (Join-Path $installDir '班级工具箱.exe')

Write-Host ''
Write-Host '安装完成！桌面已创建快捷方式「班级工具箱」。'
Write-Host ('卸载方法：删除桌面快捷方式和 ' + $installDir + ' 目录。')
