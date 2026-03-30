# setup-autostart.ps1 – Set up Windows Task Scheduler for automatic TV on/off
# Run as Administrator!
# Set $ScriptDir to the folder containing tv-on.ps1 / tv-off.ps1

$ScriptDir = "C:\CEC-Remote"

$TvOnScript  = Join-Path $ScriptDir "tv-on.ps1"
$TvOffScript = Join-Path $ScriptDir "tv-off.ps1"

Set-ExecutionPolicy -Scope LocalMachine -ExecutionPolicy RemoteSigned -Force

# ── Task: TV ON at Windows startup ───────────────────────────────────────────
$ActionOn  = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NonInteractive -WindowStyle Hidden -File `"$TvOnScript`""
$TriggerOn = New-ScheduledTaskTrigger -AtStartup
$SettingsOn = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 2)

Register-ScheduledTask `
    -TaskName   "CEC TV On" `
    -Action     $ActionOn `
    -Trigger    $TriggerOn `
    -Settings   $SettingsOn `
    -RunLevel   Highest `
    -Force

Write-Host "[Setup] Task 'CEC TV On' created" -ForegroundColor Green

# ── Task: TV OFF at Windows shutdown ─────────────────────────────────────────
$ActionOff = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NonInteractive -WindowStyle Hidden -File `"$TvOffScript`""

$XmlShutdown = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
    <EventTrigger>
      <Subscription>
        &lt;QueryList&gt;
          &lt;Query Id="0" Path="System"&gt;
            &lt;Select Path="System"&gt;*[System[Provider[@Name='USER32'] and EventID=1074]]&lt;/Select&gt;
          &lt;/Query&gt;
        &lt;/QueryList&gt;
      </Subscription>
    </EventTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <RunLevel>HighestAvailable</RunLevel>
      <LogonType>InteractiveToken</LogonType>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <ExecutionTimeLimit>PT2M</ExecutionTimeLimit>
    <Priority>0</Priority>
  </Settings>
  <Actions>
    <Exec>
      <Command>powershell.exe</Command>
      <Arguments>-NonInteractive -WindowStyle Hidden -File "$TvOffScript"</Arguments>
    </Exec>
  </Actions>
</Task>
"@

$XmlPath = Join-Path $env:TEMP "tv-off-task.xml"
$XmlShutdown | Out-File -FilePath $XmlPath -Encoding Unicode
schtasks /Create /TN "CEC TV Off" /XML $XmlPath /F
Remove-Item $XmlPath

Write-Host "[Setup] Task 'CEC TV Off' created" -ForegroundColor Green
Write-Host ""
Write-Host "Done! Both tasks are active." -ForegroundColor Cyan
Write-Host "Test: Start > Task Scheduler > 'CEC TV On' > Run"
