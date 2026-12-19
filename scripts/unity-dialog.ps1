# Called by unity_dialog.py with a verified Editor process and optional dialog selection.
using namespace System.Windows.Automation
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$request = $env:UNITY_POOL_DIALOG | ConvertFrom-Json
$process = Get-Process -Id $request.pid
if ([Math]::Abs(([DateTimeOffset]$process.StartTime).ToUnixTimeMilliseconds() - [long]$request.started) -gt 1) {
    throw 'Editor process changed'
}
# Avoid querying accessibility providers in unrelated or unresponsive applications.
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class EditorWindows {
    delegate bool Callback(IntPtr window, IntPtr param);
    [DllImport("user32.dll")] static extern bool EnumWindows(Callback callback, IntPtr param);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
    public static List<IntPtr> Visible(uint pid) {
        var result = new List<IntPtr>();
        EnumWindows((window, param) => {
            uint owner;
            GetWindowThreadProcessId(window, out owner);
            if (owner == pid && IsWindowVisible(window)) result.Add(window);
            return true;
        }, IntPtr.Zero);
        return result;
    }
}
'@
$root = [AutomationElement]::RootElement
$dialogs = @()
foreach ($handle in [EditorWindows]::Visible($request.pid)) {
    $window = [AutomationElement]::FromHandle($handle)
    if ($window.Current.ProcessId -ne $request.pid) { continue }
    $info = $window.Current
    $pattern = $null
    if ($info.ClassName -ne '#32770' -and
        !($window.TryGetCurrentPattern([WindowPattern]::Pattern, [ref]$pattern) -and $pattern.Current.IsModal)) {
        continue
    }
    $dialog = [ordered]@{
        pid = $request.pid
        started = $request.started
        handle = $info.NativeWindowHandle
        title = $info.Name
        text = @()
        buttons = @()
    }
    $targets = @()
    foreach ($item in $window.FindAll([TreeScope]::Descendants, [Condition]::TrueCondition)) {
        $control = $item.Current
        if ($control.ProcessId -ne $request.pid) { continue }
        if ($control.ControlType -eq [ControlType]::Text) {
            $dialog.text += $control.Name
        }
        if ($control.ControlType -eq [ControlType]::Button -and !$control.IsOffscreen) {
            $dialog.buttons += [ordered]@{name=$control.Name; enabled=$control.IsEnabled; control=$control.AutomationId}
            if ($control.Name -ceq $request.button) { $targets += $item }
        }
    }
    $bytes = [Text.Encoding]::UTF8.GetBytes(($dialog | ConvertTo-Json -Compress -Depth 5))
    $hash = [Security.Cryptography.SHA256]::Create().ComputeHash($bytes)
    $dialog.id = [BitConverter]::ToString($hash, 0, 10).Replace('-', '')
    $dialogs += $dialog
    if ($request.id -eq $dialog.id) {
        if ($targets.Count -ne 1 -or !$targets[0].Current.IsEnabled -or $process.HasExited) {
            throw 'Expected one enabled button with the exact name'
        }
        $targets[0].GetCurrentPattern([InvokePattern]::Pattern).Invoke()
        @{invoked=$request.button; id=$dialog.id} | ConvertTo-Json -Compress
        exit 0
    }
}
if ($request.id) { throw 'Dialog missing or changed. List dialogs again.' }
ConvertTo-Json -InputObject $dialogs -Depth 6
