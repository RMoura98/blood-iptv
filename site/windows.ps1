# Installs or updates the Blood IPTV app on Windows. In PowerShell:
#   irm https://rmoura98.github.io/blood-iptv/windows.ps1 | iex
# It downloads the latest release from GitHub, checks it, and adds it to the Start menu. No administrator needed.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $base = 'https://github.com/RMoura98/blood-iptv/releases/latest/download'
    $file = 'Blood-IPTV-windows.zip'
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Blood IPTV needs 64-bit Windows 10 or newer.' }
    if (Get-Process -Name 'Blood IPTV' -ErrorAction SilentlyContinue) { throw 'Blood IPTV is open. Close it, then run this again.' }
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('blood-iptv-' + [Guid]::NewGuid())
    New-Item -ItemType Directory $tmp | Out-Null
    try {
        Write-Host 'Downloading Blood IPTV...'
        Invoke-WebRequest "$base/$file" -OutFile "$tmp\$file" -UseBasicParsing
        Invoke-WebRequest "$base/SHA256SUMS" -OutFile "$tmp\SHA256SUMS" -UseBasicParsing
        $line = Get-Content "$tmp\SHA256SUMS" | Where-Object { $_ -like "*  $file" } | Select-Object -First 1
        if (-not $line -or (Get-FileHash "$tmp\$file" -Algorithm SHA256).Hash -ne ($line -split ' ')[0]) {
            throw "The download doesn't match its checksum, so nothing was installed. Please try again."
        }
        $folder = Join-Path $env:LOCALAPPDATA 'Programs\Blood IPTV'
        New-Item -ItemType Directory $folder -Force | Out-Null
        Expand-Archive "$tmp\$file" $folder -Force
        $exe = Join-Path $folder 'Blood IPTV.exe'
        if (-not (Test-Path $exe)) { throw "The download doesn't contain the app." }
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'Blood IPTV.lnk'))
        $link.TargetPath = $exe
        $link.WorkingDirectory = $folder
        # Windows remembers icons by file name, so the icon has a file of its own, named after how it looks.
        $icon = Join-Path $folder 'play-drop.ico'
        $link.IconLocation = if (Test-Path $icon) { $icon } else { "$exe,0" }
        $link.Save()
        # Windows keeps old icons after an update until it is told to look again.
        try { Start-Process ie4uinit.exe -ArgumentList '-show' -WindowStyle Hidden } catch {}
        Write-Host "Installed $exe"
        if (-not $env:BLOOD_IPTV_NO_OPEN) { Start-Process $exe }
    } finally {
        Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}
