# The first start of DQ HUB on a PC (dq_hub.bat: no .venv yet, or one copied from another PC): its own Python (nuget.org's, in data\programs: nothing is
# installed on the PC), its modules, Microsoft Edge WebView2 when Windows has none, its shortcuts; then the hub. Its window is the hub's loading screen
# without a game (hub\__main__.py, screen), its texts the hub's, in Windows' language. Windows PowerShell 5.1, ASCII only.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationFramework, System.Windows.Forms
trap { [void][Windows.Forms.MessageBox]::Show("$_", 'DQ HUB'); exit 1 }
$one = New-Object Threading.Mutex($false, 'DQ HUB first start')
if (-not $one.WaitOne(0)) { exit }                             # (opened twice: its window is there)

$root = Split-Path $PSScriptRoot
$log = "$root\data\logs\hub-install.log"
[void](New-Item -ItemType Directory -Force "$root\data\logs", "$root\data\programs")
$packs, $mine, $code = "$root\translation\packs\hub\ui", (Get-UICulture).Name, 'en-us'
foreach ($name in "$($mine.Substring(0, 2))-*.json", "$mine.json") { foreach ($f in @(Get-ChildItem -LiteralPath $packs -Filter $name)[0]) { $code = $f.BaseName } }
$texts = [IO.File]::ReadAllText("$packs\$code.json")
function Say($key) { [regex]::Unescape([regex]::Match($texts, "`"launch\.$key`": `"((?:[^`"\\]|\\.)*)`"").Groups[1].Value) }

$work = {
  param($s)
  $ErrorActionPreference = 'Stop'
  [Net.ServicePointManager]::SecurityProtocol = 'Tls12'
  $net = New-Object Net.WebClient
  function Run($command) {                                     # (its output in the log, without a window)
    $i = New-Object Diagnostics.ProcessStartInfo $env:ComSpec, "/s /c `"$command >> data\logs\hub-install.log 2>&1`""
    $i.WorkingDirectory, $i.UseShellExecute, $i.CreateNoWindow = $s.root, $false, $true
    $s.process = [Diagnostics.Process]::Start($i)
    $s.process.WaitForExit()
    if ($s.process.ExitCode) { throw "$command : $($s.process.ExitCode)" }
  }
  function Get-File($url, $to) {                               # (in the background: its size as it comes is how far it is)
    $net.DownloadFileAsync($url, $to)
    while ($net.IsBusy) {
      $size = $net.ResponseHeaders -and [long]$net.ResponseHeaders['Content-Length']
      if ($size -and (Test-Path -LiteralPath $to)) { $s.part = (Get-Item -LiteralPath $to).Length / [long]$net.ResponseHeaders['Content-Length'] }
      Start-Sleep -Milliseconds 100
    }
    $s.part = $null
    if (-not (Test-Path -LiteralPath $to) -or -not (Get-Item -LiteralPath $to).Length) { throw "$url : not downloaded" }
  }
  try {
    $python = "$($s.root)\data\programs\python"               # (no folder renamed: a synchronised one, as the Desktop often is, refuses it)
    if ((Test-Path -LiteralPath "$python.zip") -or -not (Test-Path -LiteralPath "$python\python.exe")) {
      $s.step = 'python'
      Get-File 'https://api.nuget.org/v3-flatcontainer/python/3.13.15/python.3.13.15.nupkg' "$python.zip"
      if ((Get-FileHash -LiteralPath "$python.zip").Hash -ne '05357887df50d3153efc681bdf432c321d3e2f9ce5788f99f4515b27e8fda0ac') { throw 'python.3.13.15.nupkg: not the expected file' }
      [void](New-Item -ItemType Directory -Force $python)
      Run '%SystemRoot%\System32\tar.exe -xf data\programs\python.zip -C data\programs\python --strip-components 1 tools'
      Remove-Item -LiteralPath "$python.zip"                           # (gone: all of it is there)
    }
    $s.step = 'modules'
    Run 'if exist .venv rd /s /q .venv'
    Run 'data\programs\python\python.exe -m venv .venv'
    $s.from = if (Test-Path -LiteralPath $s.log) { (Get-Item -LiteralPath $s.log).Length } else { 0 }      # (what pip says from there on: the files it names, those it got)
    $s.files = $true
    Run '.venv\Scripts\python.exe -u -m pip install --disable-pip-version-check -r requirements.txt'
    $s.files = $false
    Copy-Item -LiteralPath "$($s.root)\requirements.txt" "$($s.root)\.venv\hub_modules_ok.txt"
    $edge = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    if (-not (Get-ItemProperty "HKLM:\SOFTWARE\WOW6432Node\$edge", "HKCU:\SOFTWARE\$edge" -Name pv -ErrorAction SilentlyContinue | Where-Object pv -ne '0.0.0.0')) {
      $s.step = 'window'
      try {                                                    # (without it the hub opens in the browser)
        Get-File 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' "$env:TEMP\MicrosoftEdgeWebview2Setup.exe"
        Start-Process "$env:TEMP\MicrosoftEdgeWebview2Setup.exe" '/silent /install' -Wait
      } catch { Add-Content -LiteralPath $s.log "$_" }
    }
    $s.done = $true
  } catch { $s.error = "$_" }
}
$s = [hashtable]::Synchronized(@{ root = $root; log = $log; arguments = "$args" })
function Begin { [void][powershell]::Create().AddScript($work).AddArgument($s).BeginInvoke() }

$w = [Windows.Markup.XamlReader]::Parse(@'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" Title="DQ HUB" Width="1440" Height="900" WindowState="Maximized"
        Background="#EAEFF8" Foreground="#121722" FontFamily="Segoe UI" FontSize="14" Cursor="AppStarting">
  <Grid>
    <StackPanel VerticalAlignment="Bottom" HorizontalAlignment="Right" MinWidth="360">
      <Image Width="176" Height="176" Margin="0,-13" RenderOptions.BitmapScalingMode="HighQuality"/>
      <TextBlock FontSize="20" FontWeight="SemiBold" Margin="0,11" HorizontalAlignment="Center"/>
      <ProgressBar Width="280" Height="6" Maximum="1" IsIndeterminate="True" BorderThickness="0" Foreground="#8A6200" Background="#CACED7"/>
      <TextBlock FontSize="15" FontWeight="SemiBold" Height="20" Margin="0,6,0,0" HorizontalAlignment="Center"/>
      <TextBlock Height="20" Margin="0,6,0,6" Opacity="0.8" FontWeight="Medium" Typography.NumeralAlignment="Tabular" HorizontalAlignment="Center"/>
    </StackPanel>
    <CheckBox IsChecked="True" VerticalAlignment="Bottom" HorizontalAlignment="Center" Margin="40" Cursor="Hand"/>
  </Grid>
</Window>
'@)
$panel, $shortcuts = @($w.Content.Children)
$logo, $words, $bar, $step, $count = @($panel.Children)
$w.Add_SizeChanged({ $panel.Margin = "0,0,$([int]($w.ActualWidth * .04)),$([int]($w.ActualHeight * .03))" })      # (at the bottom right, as hub/__main__.py's .ld)
$w.Icon, $logo.Source, $words.Text, $shortcuts.Content = "$root\hub\web\icon.ico", "$root\hub\web\icon.png", (Say 'loading'), (Say 'shortcuts')

$timer = New-Object Windows.Threading.DispatcherTimer
$timer.Interval = [TimeSpan]::FromSeconds(0.2)
$timer.Add_Tick({
  if ($s.step) { $step.Text = Say $s.step }
  $part, $said = $s.part, ''
  if ($s.files -and (Test-Path -LiteralPath $log)) {           # (as hub/install.py counts them)
    $in = New-Object IO.StreamReader (New-Object IO.FileStream $log, 'Open', 'Read', 'ReadWrite')
    [void]$in.BaseStream.Seek($s.from, 'Begin')
    $pip = $in.ReadToEnd(); $in.Close()
    $all = [regex]::Matches($pip, '(?m)^Collecting ').Count
    $n = [Math]::Min($all, [regex]::Matches($pip, '(?m)^ *(?:Downloading|Using cached) \S+(?:whl|gz|zip) \(').Count)
    if ($all) { $part = $n / $all; $said = ' ' + [char]0xB7 + ' ' + (Say 'files').Replace('{n}', $n).Replace('{all}', $all) }
  }
  $bar.IsIndeterminate = $null -eq $part
  if ($null -eq $part) { $count.Text = '' } else { $bar.Value = $part; $count.Text = "$([Math]::Floor(100 * $part)) %$said" }
  if ($s.error) {
    Add-Content -LiteralPath $log $s.error
    $s.error = $null
    if ([Windows.Forms.MessageBox]::Show((Say 'failed').Replace('{log}', 'data\logs\hub-install.log'), 'DQ HUB', 'RetryCancel', 'Warning') -eq 'Retry') { Begin } else { $w.Close() }
  } elseif ($s.done) {
    $s.done, $s.step, $s.part, $step.Text, $s.hub = $false, $null, $null, '', (Get-Date)
    $hub = "$root\.venv\Scripts\pythonw.exe"
    if ($shortcuts.IsChecked) {
      foreach ($folder in 'Desktop', 'Programs') {
        $l = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath($folder))\DQ HUB.lnk")
        $l.TargetPath, $l.Arguments, $l.WorkingDirectory, $l.IconLocation = $hub, '-m hub', $root, "$root\hub\web\icon.ico"
        $l.Save()
      }
    }
    Remove-Item -LiteralPath "$root\data\logs\hub-start.log" -ErrorAction SilentlyContinue
    $w.Topmost = $true                                         # (until the hub's own window, under this one, shows the same screen)
    [void][Diagnostics.Process]::Start((New-Object Diagnostics.ProcessStartInfo $hub, "-m hub $($s.arguments)" -Property @{ WorkingDirectory = $root }))
  } elseif ($s.hub) {
    $there = Select-String -LiteralPath "$root\data\logs\hub-start.log" -Pattern '^(window|ready|ended):' -Quiet -ErrorAction SilentlyContinue
    if ($there -or (Get-Date) -gt $s.hub.AddMinutes(1)) { $w.Close() }
  }
})
$w.Add_Closing({ if ($s.process -and -not $s.process.HasExited) { taskkill /t /f /pid $s.process.Id } })
Begin
$timer.Start()
[void]$w.ShowDialog()
