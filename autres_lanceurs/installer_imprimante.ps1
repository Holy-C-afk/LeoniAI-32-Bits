# Pilote et imprimante TSC TTP-244 Pro (lance par installer_imprimante.bat, en administrateur)
$ErrorActionPreference = 'Stop'
$nom = 'TSC TTP-244 Pro'     # nom attendu par config\station.yaml
try {
    if (Get-Printer -Name $nom -ErrorAction SilentlyContinue) {
        Write-Host "Imprimante '$nom' : deja installee."
        exit 0
    }
    if (-not (Get-PrinterDriver -Name $nom -ErrorAction SilentlyContinue)) {
        $inf = (Resolve-Path (Join-Path $PSScriptRoot '..\pilotes\tsc\TSC.inf')).Path
        Write-Host "Installation du pilote (si Windows demande, cliquez sur Installer)..."
        pnputil.exe /add-driver $inf /install
        if (@(0, 259, 3010) -notcontains $LASTEXITCODE) { pnputil.exe -i -a $inf }   # Windows 8.1
        Add-PrinterDriver -Name $nom
    }
    Start-Sleep -Seconds 5    # imprimante branchee : Windows la cree tout seul
    $deja = Get-Printer | Where-Object { $_.DriverName -eq $nom } | Select-Object -First 1
    if ($deja) {
        if ($deja.Name -ne $nom) { Rename-Printer -Name $deja.Name -NewName $nom }
    } else {
        $pris = @(Get-Printer | ForEach-Object { $_.PortName })
        $port = Get-PrinterPort | Where-Object { $_.Name -like 'USB*' -and $pris -notcontains $_.Name } | Select-Object -Last 1
        if (-not $port) {
            Write-Host "Pilote installe. Branchez l'imprimante (allumee) en USB,"
            Write-Host "puis relancez autres_lanceurs\installer_imprimante.bat"
            exit 2
        }
        Add-Printer -Name $nom -DriverName $nom -PortName $port.Name
    }
    Write-Host "Imprimante '$nom' : OK."
    exit 0
} catch {
    Write-Host "ERREUR : $($_.Exception.Message)"
    Write-Host "Installation a la main : lancez pilotes\tsc\DriverWizard.exe, modele '$nom'."
    exit 1
}
