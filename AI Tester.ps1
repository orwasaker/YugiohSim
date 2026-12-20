$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.runtime\python-x86\tools\python.exe'
$temp = Join-Path ([IO.Path]::GetTempPath()) ('ai-menu-'+[guid]::NewGuid()+'.json')
try {
    & $python -B -u ai_simulation.py --gui-menu $temp
    if ($LASTEXITCODE -ne 0) { throw 'Deck discovery failed. See the console for details.' }
    $data = Get-Content -LiteralPath $temp -Raw -Encoding UTF8 | ConvertFrom-Json
} catch { [Windows.Forms.MessageBox]::Show($_.Exception.Message,'AI Tester'); exit 1 }
finally { Remove-Item -LiteralPath $temp -ErrorAction SilentlyContinue }
$form = New-Object Windows.Forms.Form
$form.Text = 'Yu-Gi-Oh! AI Tester'
$form.ClientSize = New-Object Drawing.Size(620,520)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.Font = New-Object Drawing.Font('Segoe UI',10)
function Label($text,$x,$y) {
    $l = New-Object Windows.Forms.Label; $l.Text=$text; $l.AutoSize=$true; $l.Location=New-Object Drawing.Point($x,$y); $form.Controls.Add($l)
}
function Combo($x,$y,$w) {
    $b=New-Object Windows.Forms.ComboBox; $b.Location=New-Object Drawing.Point($x,$y); $b.Width=$w; $b.DropDownStyle='DropDownList'; $b.MaxDropDownItems=20; $form.Controls.Add($b); return $b
}
Label 'First deck' 20 15
$d1=Combo 20 40 580
Label 'Second deck' 20 78
$d2=Combo 20 103 580
$ids=@('random'); $names=@('Random built-in deck')
foreach($item in $data.menu){ $ids+= [string]$item.id; $prefix=($item.folder -join ' / '); if($prefix){$prefix+=' / '}; $names+= ($prefix+$item.name+' ('+$item.id+')') }
foreach($name in $names){[void]$d1.Items.Add($name);[void]$d2.Items.Add($name)}
$d1.SelectedIndex=[Math]::Max(0,[array]::IndexOf($ids,[string]$data.settings.player1))
$d2.SelectedIndex=[Math]::Max(0,[array]::IndexOf($ids,[string]$data.settings.player2))
Label 'Number of duels' 20 143
$n=Combo 20 168 275; $n.DropDownStyle='DropDown'
foreach($v in @(10,25,50,100,200,500,1000,2000,5000,10000)){[void]$n.Items.Add([string]$v)}
$n.Text=[string]$data.settings.duels
Label 'Parallel workers (cores)' 325 143
$c=Combo 325 168 275
foreach($v in 1..32){[void]$c.Items.Add([string]$v)}
$c.SelectedIndex=[int]$data.settings.workers-1
$start=New-Object Windows.Forms.Button; $start.Text='Start testing'; $start.Location=New-Object Drawing.Point(20,210); $start.Size=New-Object Drawing.Size(275,38); $form.Controls.Add($start)
$open=New-Object Windows.Forms.Button; $open.Text='Open output folder'; $open.Location=New-Object Drawing.Point(325,210); $open.Size=New-Object Drawing.Size(275,38); $form.Controls.Add($open)
$bar=New-Object Windows.Forms.ProgressBar; $bar.Location=New-Object Drawing.Point(20,263); $bar.Size=New-Object Drawing.Size(580,22); $form.Controls.Add($bar)
$log=New-Object Windows.Forms.TextBox; $log.Multiline=$true; $log.ReadOnly=$true; $log.ScrollBars='Vertical'; $log.Location=New-Object Drawing.Point(20,300); $log.Size=New-Object Drawing.Size(580,200); $form.Controls.Add($log)
$script:proc=$null; $script:out=$null; $script:err=$null
$timer=New-Object Windows.Forms.Timer; $timer.Interval=500
$timer.Add_Tick({
    if(!$script:proc){return}
    try {
        $txt=Get-Content -LiteralPath $script:out -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
        if($txt -and $log.Text -ne $txt){$log.Text=$txt;$log.SelectionStart=$log.TextLength;$log.ScrollToCaret()}
        $matchesFound=[regex]::Matches([string]$txt,'(?m)^\[(\d+)/(\d+)\] Duel')
        if($matchesFound.Count){$m=$matchesFound[$matchesFound.Count-1];$bar.Value=[Math]::Min(100,[int](100*[int]$m.Groups[1].Value/[int]$m.Groups[2].Value))}
        if($script:proc.HasExited){
            $timer.Stop(); $script:proc.WaitForExit(); $e=Get-Content -LiteralPath $script:err -Raw -ErrorAction SilentlyContinue
            if($e){$log.AppendText("`r`n"+$e)}
            if($script:proc.ExitCode -eq 0){$bar.Value=100}else{$log.AppendText("`r`nExit code: "+$script:proc.ExitCode)}
            $script:proc.Dispose();$script:proc=$null;$start.Enabled=$true
            Remove-Item -LiteralPath $script:out,$script:err -ErrorAction SilentlyContinue
        }
    } catch {$log.AppendText("`r`n"+$_.Exception.Message)}
})
$start.Add_Click({
    $count=0
    if(![int]::TryParse($n.Text,[ref]$count) -or $count -lt 1 -or $count -gt 10000){[void][Windows.Forms.MessageBox]::Show('Enter 1 to 10000 duels.');return}
    $a=$ids[$d1.SelectedIndex];$b=$ids[$d2.SelectedIndex]
    # Deck IDs are passed as quoted Windows arguments; reject embedded quotes/newlines.
    if($a -match '["\r\n]' -or $b -match '["\r\n]'){[void][Windows.Forms.MessageBox]::Show('Unsupported deck ID.');return}
    $arguments=@('-B','-u','ai_simulation.py','--player1',('"'+$a+'"'),'--player2',('"'+$b+'"'),'--duels',"$count",'--workers',([string]$c.SelectedItem),'--policy1',[string]$data.settings.policy1,'--policy2',[string]$data.settings.policy2,'--timeout',[string]$data.settings.timeout,'--max-turns',[string]$data.settings.max_turns)
    if($data.settings.modern_field_spells){$arguments+='--modern-field-spells'}
    $base=Join-Path ([IO.Path]::GetTempPath()) ('ai-run-'+[guid]::NewGuid());$script:out=$base+'.out';$script:err=$base+'.err'
    try {$script:proc=Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -RedirectStandardOutput $script:out -RedirectStandardError $script:err -WindowStyle Hidden -PassThru; $bar.Value=0;$log.Text='Starting...';$start.Enabled=$false;$timer.Start()} catch {[void][Windows.Forms.MessageBox]::Show($_.Exception.Message)}
})
$open.Add_Click({Start-Process explorer.exe -ArgumentList ('"'+$PSScriptRoot+'"')})
$form.Add_FormClosing({param($sender,$e) if($script:proc -and !$script:proc.HasExited){$e.Cancel=$true;[void][Windows.Forms.MessageBox]::Show('A batch is running. Wait for it to finish before closing.')}})
[void]$form.ShowDialog()
