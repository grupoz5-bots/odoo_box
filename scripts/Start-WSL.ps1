# Archivo: Start-WSL-Silent.ps1
$wsldistro = "Debian"
Start-Process "wsl.exe" -ArgumentList "-d $wsldistro" -WindowStyle Hidden