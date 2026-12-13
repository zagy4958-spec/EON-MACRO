# Build-machine check: sign a copy with a throwaway certificate, install it and launch it.
$ErrorActionPreference = "Stop"
Copy-Item dist/EON.msix test.msix
$cert = New-SelfSignedCertificate -Type Custom -Subject "CN=EON-Test" -KeyUsage DigitalSignature `
  -CertStoreLocation Cert:\CurrentUser\My -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.3", "2.5.29.19={text}")
Export-Certificate -Cert $cert -FilePath test.cer | Out-Null
Import-Certificate -FilePath test.cer -CertStoreLocation Cert:\LocalMachine\TrustedPeople | Out-Null
$signtool = (Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin\10.*\x64\signtool.exe" | Sort-Object FullName)[-1].FullName
& $signtool sign /fd SHA256 /sha1 $cert.Thumbprint test.msix
if ($LASTEXITCODE -ne 0) { throw "signing failed" }
Add-AppxPackage test.msix
$package = Get-AppxPackage -Name "EON.MacroRecorder"
Start-Process "shell:AppsFolder\$($package.PackageFamilyName)!EON"
Start-Sleep 15
if (-not (Get-Process EON -ErrorAction SilentlyContinue)) { throw "the installed app is not running" }
Write-Host "PASS installed package launches"
Stop-Process -Name EON -Force
