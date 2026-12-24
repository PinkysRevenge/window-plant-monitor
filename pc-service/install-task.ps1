# Registers the plant monitor with Windows Task Scheduler. Run in an
# administrator PowerShell window, signed in as the account that will run it.
#   .\install-task.ps1            install and start
#   .\install-task.ps1 -Remove    stop and uninstall
[CmdletBinding(SupportsShouldProcess)]
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'Window Plant Monitor'

if ($Remove) {
    if ($PSCmdlet.ShouldProcess($name, 'Stop and unregister task')) {
        Stop-ScheduledTask -TaskName $name
        Unregister-ScheduledTask -TaskName $name -Confirm:$false
    }
    return
}

$python = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $python)) { throw "Missing $python. Do the setup steps in README.md first." }

$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute $python -Argument '-m plantmon run' -WorkingDirectory $PSScriptRoot
$atLogon = New-ScheduledTaskTrigger -AtLogOn -User $user
# Task Scheduler's own restart setting doesn't cover a program that starts and
# then crashes, so also try every 5 minutes. IgnoreNew makes that a no-op
# while the service is running.
$keepAlive = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 10 -RestartInterval (New-TimeSpan -Minutes 1) `
    -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$task = New-ScheduledTask -Action $action -Trigger $atLogon, $keepAlive -Settings $settings -Principal $principal `
    -Description 'Logs plant sensors and controls the grow lights.'

if ($PSCmdlet.ShouldProcess("$name (as $user)", 'Register and start task')) {
    Register-ScheduledTask -TaskName $name -InputObject $task -Force | Out-Null
    Start-ScheduledTask -TaskName $name
    Write-Host "Installed and started '$name'. Log: $PSScriptRoot\logs\service.log"
}
