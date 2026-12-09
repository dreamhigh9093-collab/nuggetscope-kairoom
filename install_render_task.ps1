# Registers the Windows task "NuggetScope v5 render" (BACKUP for the GitHub render): every 30 min from 11:00 to 22:00 and at
# log-on it runs run_job.py, which renders today's job from G:\My Drive\nuggetscope_jobs only if GitHub has not rendered it
# (no status yet, or GitHub failed with retry=yes); before 11:00 it waits for GitHub. Otherwise it exits in a second.
# Runs only while you are logged on (Google Drive must be running). Remove with: Unregister-ScheduledTask "NuggetScope v5 render"
$py = "$env:LOCALAPPDATA\Programs\Python\Python314\pythonw.exe"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$act = New-ScheduledTaskAction -Execute $py -Argument "`"$dir\run_job.py`"" -WorkingDirectory $dir
$t1 = New-ScheduledTaskTrigger -Daily -At 11:00
$t1.Repetition = (New-ScheduledTaskTrigger -Once -At 11:00 -RepetitionInterval (New-TimeSpan -Minutes 30) -RepetitionDuration (New-TimeSpan -Hours 11)).Repetition
$t2 = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 3) -MultipleInstances IgnoreNew
$pr = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'NuggetScope v5 render' -Action $act -Trigger $t1, $t2 -Settings $set -Principal $pr -Force |
    Select-Object TaskName, State

