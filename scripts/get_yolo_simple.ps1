<#
.SYNOPSIS
  Télécharge YOLOv8n.pt pour le détecteur hybride.
#>

$ErrorActionPreference = "Continue"

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Téléchargement modèle YOLOv8n" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

if (Test-Path "yolov8n.pt") {
    $size = (Get-Item "yolov8n.pt").Length / 1MB
    Write-Host "[OK] Modèle déjà présent: yolov8n.pt ($([math]::Round($size, 2)) MB)" -ForegroundColor Green
    Write-Host ""
    Write-Host "Pas besoin de télécharger."
    exit 0
}

Write-Host "Le modèle YOLOv8n est nécessaire pour:" -ForegroundColor Yellow
Write-Host "  - Détecteur hybride (motion + YOLO)" -ForegroundColor Gray
Write-Host "  - Meilleure reconnaissance personnes" -ForegroundColor Gray
Write-Host "  - Objectif: 15-20 FPS avec bonne précision" -ForegroundColor Gray
Write-Host ""
Write-Host "Téléchargement en cours (environ 6MB)..." -ForegroundColor Yellow

try {
    # URL du modèle YOLOv8n
    $url = "https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt"
    $output = "yolov8n.pt"
    
    # Télécharger avec PowerShell
    Invoke-WebRequest -Uri $url -OutFile $output
    
    # Vérifier la taille
    $fileInfo = Get-Item $output
    if ($fileInfo.Length -gt 1000000) {
        Write-Host "[OK] YOLOv8n téléchargé avec succès ($([math]::Round($fileInfo.Length/1MB, 2)) MB)" -ForegroundColor Green
        Write-Host "Emplacement: $((Get-Item $output).FullName)" -ForegroundColor Gray
        
        Write-Host ""
        Write-Host "=============================================" -ForegroundColor Green
        Write-Host "  TÉLÉCHARGEMENT RÉUSSI!" -ForegroundColor Green
        Write-Host "=============================================" -ForegroundColor Green
        Write-Host ""
        Write-Host "Pour tester le détecteur hybride:" -ForegroundColor Cyan
        Write-Host "  .venv\Scripts\python.exe -m sentinel.cli run --config configs\hybrid_person.toml" -ForegroundColor White
        Write-Host ""
    } else {
        Write-Host "[ERREUR] Fichier trop petit ($($fileInfo.Length) bytes), peut-être corrompu" -ForegroundColor Red
        Remove-Item $output -ErrorAction SilentlyContinue
    }
} catch {
    Write-Host "[ERREUR] Erreur de téléchargement: $_" -ForegroundColor Red
    
    Write-Host ""
    Write-Host "=============================================" -ForegroundColor Yellow
    Write-Host "  SOLUTIONS ALTERNATIVES" -ForegroundColor Yellow
    Write-Host "=============================================" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "1. Téléchargez manuellement depuis:" -ForegroundColor Gray
    Write-Host "   https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt" -ForegroundColor Gray
    Write-Host ""
    Write-Host "2. Placez-le dans le dossier sentinel-local" -ForegroundColor Gray
    Write-Host ""
    Write-Host "3. Testez avec motion detection seulement:" -ForegroundColor Gray
    Write-Host "   .\run_fast.ps1 --frames 100" -ForegroundColor Gray
    Write-Host ""
}