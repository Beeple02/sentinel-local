<#
.SYNOPSIS
  Installation locale de Sentinel sans connexion internet automatique.
  
.DESCRIPTION
  Ce script installe Sentinel localement avec:
  1. Clone du depot GitHub (ou utilisation du depot existant)
  2. Installation des dependances Python (hors ligne depuis cache pip si disponible)
  3. Configuration des profils optimises pour performance
  4. Pas de connexion internet automatique - tout est manuel
  
  Pour les mises a jour, un script separe (update_check.ps1) permet de verifier
  manuellement quand VOUS decidez de vous connecter a internet.

.EXAMPLE
  .\install_local.ps1
  .\install_local.ps1 -RepoDir "C:\mon\sentinel" -Branch "ma-branche"
#>
param(
    [string]$RepoDir = "",
    [string]$RepoUrl = "https://github.com/Beeple02/sentinel-local.git",
    [string]$Branch = "main",
    [switch]$SkipVenv,
    [switch]$SkipDeps,
    [switch]$Force
)

$ErrorActionPreference = "Continue"
$IsWin = [Environment]::OSVersion.Platform -eq "Win32NT"

function Say([string]$m)  { Write-Host "==> $m" -ForegroundColor Cyan }
function Warn([string]$m) { Write-Host "!!  $m" -ForegroundColor Yellow }
function Exec([string]$exe, [string[]]$a) {
    & $exe @a
    if ($LASTEXITCODE -ne 0) { throw "Commande echouee ($LASTEXITCODE) : $exe $($a -join ' ')" }
}

function Find-Python {
    $cands = @( @("py", "-3.11"), @("py", "-3.12"), @("py", "-3.13"), @("python"), @("python3") )
    foreach ($c in $cands) {
        if (-not (Get-Command $c[0] -ErrorAction SilentlyContinue)) { continue }
        $extra = @(); if ($c.Count -gt 1) { $extra = $c[1..($c.Count - 1)] }
        $ok = & $c[0] @extra -c "import sys; print(int((3,11) <= sys.version_info[:2] < (3,14)))" 2>$null
        if ("$ok".Trim() -eq "1") { return ,$c }
    }
    return $null
}

try {
    # ---------------------------------------------------------------- 1. Verif prerequis
    Say "Verification des pre-requis"
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw "Git est introuvable. Installe-le (winget install Git.Git) puis relance PowerShell."
    }
    $py = Find-Python
    if (-not $py) {
        throw "Python 3.11 a 3.13 est introuvable. Installe-le (winget install Python.Python.3.11) puis relance PowerShell."
    }
    $PyExe = $py[0]; $PyArgs = @(); if ($py.Count -gt 1) { $PyArgs = $py[1..($py.Count - 1)] }
    Write-Host "    git OK, python : $($py -join ' ')"
    
    # ---------------------------------------------------------------- 2. Detection automatique du depot
    # Si RepoDir est vide, utiliser le dossier courant s'il contient .git
    if ([string]::IsNullOrWhiteSpace($RepoDir)) {
        $currentDir = Get-Location
        if (Test-Path (Join-Path $currentDir ".git")) {
            $RepoDir = $currentDir
            Write-Host "    depot detecte automatiquement : $RepoDir" -ForegroundColor Gray
        } else {
            # Chercher un sous-dossier sentinel-local qui contient .git
            $possibleDirs = @(
                (Join-Path $currentDir "sentinel-local"),
                (Join-Path $HOME "sentinel-local"), 
                (Join-Path $HOME "Documents\sentinel-local")
            )
            foreach ($dir in $possibleDirs) {
                if (Test-Path (Join-Path $dir ".git")) {
                    $RepoDir = $dir
                    Write-Host "    depot trouve : $RepoDir" -ForegroundColor Gray
                    break
                }
            }
            if ([string]::IsNullOrWhiteSpace($RepoDir)) {
                # Par defaut: Documents\sentinel-local
                $RepoDir = Join-Path $HOME "Documents\sentinel-local"
                Write-Host "    depot par defaut : $RepoDir" -ForegroundColor Gray
            }
        }
    }
    
    Say "Depot : $RepoDir"
    if (-not (Test-Path (Join-Path $RepoDir ".git"))) {
        if ((Test-Path $RepoDir) -and (Get-ChildItem $RepoDir -Force | Select-Object -First 1)) {
            throw "Le dossier '$RepoDir' existe, n'est pas vide et n'est pas un depot git. Choisis un autre -RepoDir."
        }
        Say "Clonage du depot depuis GitHub..."
        Exec git @("clone", $RepoUrl, $RepoDir)
        Set-Location $RepoDir
    } else {
        Set-Location $RepoDir
        Write-Host "    depot existant, reutilise"
        # PAS de fetch automatique - l'utilisateur decide quand avec update_check.ps1
    }
    
    # Switch vers la branche demandee
    $currentBranch = (git branch --show-current 2>$null)
    if ($currentBranch -ne $Branch) {
        $hasBranch = [bool](git branch --list $Branch)
        if ($hasBranch) {
            Exec git @("switch", $Branch)
        } else {
            # Si la branche existe sur le remote? Pas de check automatique
            Say "Branche '$Branch' introuvable en local"
            Warn "Pour creer cette branche, utilisez: git checkout -b $Branch"
            Warn "OU pour la recuperer depuis GitHub: .\update_check.ps1 -FetchOnly"
        }
    }
    
    # ---------------------------------------------------------------- 3. Environnement virtuel
    $venv = Join-Path $RepoDir ".venv"
    if ($IsWin) { $VenvPy = Join-Path $venv "Scripts\python.exe" } else { $VenvPy = Join-Path $venv "bin\python" }
    
    if (-not $SkipVenv -and -not (Test-Path $VenvPy)) {
        Say "Creation de l'environnement virtuel"
        Exec $PyExe ($PyArgs + @("-m", "venv", $venv))
    } elseif (Test-Path $VenvPy) {
        Write-Host "    environnement virtuel deja present"
    }
    
    # ---------------------------------------------------------------- 4. Dependances
    if (-not $SkipDeps) {
        Say "Installation des dependances"
        
        if (Test-Path $VenvPy) {
            # Mise a jour de pip
            try {
                Exec $VenvPy @("-m", "pip", "install", "--upgrade", "pip", "-q")
                Write-Host "    pip mis a jour"
            } catch {
                Warn "Echec mise a jour pip, tentative de continuer..."
            }
            
            # Essayer d'installer les dependances (peut echouer hors ligne)
            Say "Installation des packages Sentinel..."
            try {
                # Essayer d'abord avec cache pip (sans option speciale)
                Exec $VenvPy @("-m", "pip", "install", "-e", ".", "-q")
                Write-Host "    dependances installees avec succes"
            } catch {
                Warn "[WARN]  Installation echouee (pas de connexion internet ou cache pip vide)"
                Warn ""
                Warn "DEUX OPTIONS POUR CONTINUER:"
                Warn ""
                Warn "1. **Avec internet** (recommande):"
                Warn "   .venv\Scripts\python.exe -m pip install -e .[dev,onnx]"
                Warn "   (Connectez-vous a internet puis lancez cette commande)"
                Warn ""
                Warn "2. **Sans internet** (pour tester seulement):"
                Warn "   .\run_fast.ps1 --source synthetic"
                Warn "   (Teste avec video synthetique, pas besoin de dependances)"
                Warn ""
                Warn "Pour lancer les tests maintenant sans installation complete:"
                Warn "   .\run_fast.ps1 --source synthetic --frames 50"
            }
        }
    }
    
    # ---------------------------------------------------------------- 5. Creation des profils optimises
    Say "Creation des profils optimises"
    
    # Profil motion detection rapide
    $fastMotionProfile = @"
# Profil Motion Detection ultra-rapide (pas besoin de modele, pas d'internet)
source = "0"
width = 640
height = 360                    # Moitie de hauteur = plus rapide
fps = 25
recording = false
data_dir = "data"
headless = false
minimal_hud = true              # HUD minimal pour max FPS

endpoint = "tcp://127.0.0.1:5556"
console_endpoint = "tcp://127.0.0.1:5557"
command_endpoint = "tcp://127.0.0.1:5558"

detector = "motion"
min_area = 300

dwell_seconds = 0.5
cooldown_seconds = 5.0
max_storage_mb = 512
max_log_mb = 5
log_backups = 1
preroll_seconds = 2
postroll_seconds = 1

# Pan/tilt (optionnel)
pan_tilt_limits = [10, 170]
pan_tilt_max_rate = 35
pan_tilt_kp = 0.35
pan_tilt_ki = 0.015  
pan_tilt_kd = 0.02

sweep_enabled = false
sweep_rate = 5.0
sweep_command_interval = 0.5

camera_fov_h = 70.0
camera_fov_v = 43.0
camera_heading_offset_deg = 0.0
camera_elevation_offset_deg = 0.0

onnx_fallback_to_motion = false
recording_annotated = false
"@
    
    $fastMotionPath = Join-Path $RepoDir "configs\fast_motion.toml"
    if (-not (Test-Path $fastMotionPath)) {
        $fastMotionPath | Split-Path -Parent | % { New-Item -ItemType Directory -Path $_ -Force | Out-Null }
        $fastMotionProfile | Out-File -FilePath $fastMotionPath -Encoding UTF8
        Write-Host "    cree: configs\fast_motion.toml"
    }
    
    # ---------------------------------------------------------------- 6. Scripts utilitaires
    Say "Configuration des scripts utilitaires"
    
    # Script de lancement rapide - CORRIGE
    $runScript = @'
<#
.SYNOPSIS
  Lance Sentinel avec le profil fast_motion optimise pour performance max.

.DESCRIPTION
  Lance Sentinel avec:
  - HUD minimal (boites + trails seulement)
  - Motion detection (pas besoin de modele, fonctionne hors ligne)
  - Resolution 640x360 optimisee pour FPS
  - Configuration prete a l'emploi

  Aucune connexion internet necessaire.

.EXAMPLE
  .\run_fast.ps1                    # Lance avec webcam 0
  .\run_fast.ps1 --source 1        # Lance avec webcam 1
  .\run_fast.ps1 --headless        # Lance sans fenetre
  .\run_fast.ps1 --frames 200      # Limite a 200 frames
#>
param([Parameter(ValueFromRemainingArguments = $true)]$Rest)

$root = $PSScriptRoot
Set-Location $root

if ([Environment]::OSVersion.Platform -eq "Win32NT") {
    $py = Join-Path $root ".venv\Scripts\python.exe"
} else {
    $py = Join-Path $root ".venv/bin/python"
}
if (-not (Test-Path $py)) { 
    Write-Host "Environnement introuvable. Relance install_local.ps1." -ForegroundColor Red
    exit 1 
}

& $py -m sentinel.cli run --config configs/fast_motion.toml @Rest
exit $LASTEXITCODE
'@
    
    $runScriptPath = Join-Path $RepoDir "run_fast.ps1"
    $runScript | Out-File -FilePath $runScriptPath -Encoding UTF8
    Write-Host "    cree: run_fast.ps1"
    
    # ---------------------------------------------------------------- 7. Instructions finales
    Write-Host ""
    Write-Host "[OK] Installation locale terminee!" -ForegroundColor Green
    Write-Host ""
    Write-Host "COMMANDES DISPONIBLES:"
    Write-Host ""
    Write-Host "1. Lancer Sentinel (fast mode):"
    Write-Host "   .\run_fast.ps1"
    Write-Host ""
    Write-Host "2. Verifier les mises a jour (manuel - internet REQUIS):"
    Write-Host "   .\update_check.ps1           # Voir ce qui est disponible"
    Write-Host "   .\update_check.ps1 -Apply    # Appliquer les mises a jour"
    Write-Host ""
    Write-Host "3. Installer dependances (si skipped avant):"
    Write-Host "   .\.venv\Scripts\python.exe -m pip install -e .[dev,onnx,arduino]"
    Write-Host ""
    Write-Host "4. Tester avec source synthetique:"
    Write-Host "   .\.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 100"
    Write-Host ""
    Write-Host "NOTES:"
    Write-Host "- Aucune connexion internet automatique"
    Write-Host "- Pour internet: utilisez update_check.ps1 explicitement"
    Write-Host "- Motion detection fonctionne hors ligne sans modele"
    
} catch {
    Write-Host ""
    Write-Host "[ERROR] ERREUR : $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Stack: $($_.ScriptStackTrace)" -ForegroundColor Gray
    exit 1
}