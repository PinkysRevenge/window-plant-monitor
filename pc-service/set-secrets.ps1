# Asks for each secret and saves it as an environment variable for your Windows
# account. Press Enter to leave one as it is. Nothing is written to the repo.
foreach ($name in 'KASA_USERNAME', 'KASA_PASSWORD', 'TODOIST_API_TOKEN', 'ANTHROPIC_API_KEY') {
    $state = if ([Environment]::GetEnvironmentVariable($name, 'User')) { 'set' } else { 'not set' }
    $secure = Read-Host "$name (currently $state)" -AsSecureString
    $value = [Net.NetworkCredential]::new('', $secure).Password
    if ($value) { [Environment]::SetEnvironmentVariable($name, $value, 'User') }
}
Write-Host 'Done. Open a new PowerShell window so it picks up the changes.'
