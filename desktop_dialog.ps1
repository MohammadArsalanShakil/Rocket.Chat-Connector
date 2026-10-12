param([ValidateSet('approve','pick')] [string] $Mode = 'approve')
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
if ($Mode -eq 'pick') {
    $picker = New-Object System.Windows.Forms.OpenFileDialog
    $picker.Title = 'Choose the file to upload to Rocket.Chat'
    if ($picker.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
        [Console]::Out.Write($picker.FileName)
    }
    $picker.Dispose()
    exit
}
$details = [Console]::In.ReadToEnd()
$form = New-Object System.Windows.Forms.Form
$form.Text = 'Approve Rocket.Chat action'
$form.Size = New-Object System.Drawing.Size(760,600)
$form.StartPosition = 'CenterScreen'
$form.TopMost = $true
$label = New-Object System.Windows.Forms.Label
$label.Text = 'Review the exact action below. Nothing is sent or changed until you approve.'
$label.Location = New-Object System.Drawing.Point(16,12)
$label.Size = New-Object System.Drawing.Size(710,40)
$text = New-Object System.Windows.Forms.TextBox
$text.Multiline = $true
$text.ReadOnly = $true
$text.ScrollBars = 'Both'
$text.WordWrap = $false
$text.Font = New-Object System.Drawing.Font('Consolas',11)
$text.Location = New-Object System.Drawing.Point(16,55)
$text.Size = New-Object System.Drawing.Size(710,435)
$text.Text = $details
$approve = New-Object System.Windows.Forms.Button
$approve.Text = 'Approve'
$approve.Location = New-Object System.Drawing.Point(500,505)
$approve.DialogResult = [System.Windows.Forms.DialogResult]::Yes
$cancel = New-Object System.Windows.Forms.Button
$cancel.Text = 'Cancel'
$cancel.Location = New-Object System.Drawing.Point(610,505)
$cancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
$form.AcceptButton = $cancel
$form.CancelButton = $cancel
$form.Controls.AddRange(@($label,$text,$approve,$cancel))
$answer = $form.ShowDialog()
$form.Dispose()
if ($answer -eq [System.Windows.Forms.DialogResult]::Yes) { [Console]::Out.Write('APPROVED') }
