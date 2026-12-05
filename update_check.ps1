<#
.SYNOPSIS
  Vérifie manuellement les mises à jour sur GitHub (se connecte à internet UNIQUEMENT quand lancé).

.DESCRIPTION
  Ce script permet de:
  1. Voir la version locale actuelle (sans internet)
  2. Vérifier les mises à jour disponibles sur GitHub (avec internet)
  3. Appliquer les mises à jour manuellement quand vous le décidez
  
  Par défaut, il ne fait que vérifier. Utilisez -Apply pour appliquer.
  
  IMPORTANT: Ce script se connecte à internet UNIQUEMENT quand vous le lancez.

.EXAMPLE
  .\update_check.ps1              # Voir version locale + ce qui est disponible
  .\update_check.ps1 -LocalOnly   # Voir version locale uniquement (pas d'internet)
  .\update_check.ps1 -Apply       # Verifier et appliquer les mises a jour
  .\update_check.ps1 -FetchOnly   # Juste fetch, pas de merge
#>
param(
    [switch]$Apply,
    [switch]$LocalOnly,
    [switch]$FetchOnly,
    [string]$Branch = (git branch --show-current 2>$null)
)

$ErrorActionPreference = "Continue"

function Say([string]$m)  { Write-Host "==> $m" -ForegroundColor Cyan }
function Warn([string]$m) { Write-Host "!!  $m" -ForegroundColor Yellow }
function Info([string]$m) { Write-Host "    $m" -ForegroundColor Gray }
function Exec([string]$exe, [string[]]$a) {
    & $exe @a
    if ($LASTEXITCODE -ne 0) { throw "Commande echouee ($LASTEXITCODE) : $exe $($a -join ' ')" }
}

# ---------------------------------------------------------------- 1. Info locale
Say "Information locale"

if (-not (Test-Path ".git")) {
    throw "Pas un depot git. Lancez depuis le dossier sentinel-local."
}

$currentBranch = (git branch --show-current 2>$null)
if (-not $currentBranch) {
    $currentBranch = "(pas de branche)"
}
$shortCommit = git rev-parse --short HEAD 2>$null
if (-not $shortCommit) { $shortCommit = "?" }
$commitDate = git log -1 --format=%cd --date=short 2>$null
if (-not $commitDate) { $commitDate = "?" }
$dirty = [bool](git status --porcelain 2>$null)

Write-Host "    Branche    : $currentBranch"
Write-Host "    Commit     : $shortCommit ($commitDate)"
if ($dirty) {
    Warn "    Modifications locales non enregistrees"
    git status --porcelain 2>$null | ForEach-Object { Write-Host "      $_" -ForegroundColor Yellow }
}

# ---------------------------------------------------------------- 2. STOP si LocalOnly
if ($LocalOnly) {
    Write-Host ""
    Say "Mode LocalOnly : aucune connexion internet"
    Write-Host "    Pour verifier les mises a jour: relancez sans -LocalOnly"
    exit 0
}

# ---------------------------------------------------------------- 3. Connexion à GitHub
Write-Host ""
Say "Connexion a GitHub (git fetch)..."
Write-Host "    Cette etape utilise internet. Ctrl+C pour annuler." -ForegroundColor Yellow

try {
    # Fetch du remote
    git fetch origin --prune 2>$null
    if ($LASTEXITCODE -ne 0) {
        Warn "Impossible de joindre GitHub (pas de connexion ? firewall ?)."
        Warn "Aucune modification appliquee."
        exit 0
    }
    
    Info "Fetch reussi."
} catch {
    Warn "Erreur de connexion: $($_.Exception.Message)"
    Warn "Verifiez votre connexion internet et relancez."
    exit 0
}

# ---------------------------------------------------------------- 4. Analyse des differences
Say "Analyse des mises a jour disponibles"

if ($FetchOnly) {
    Info "FetchOnly: recuperation terminee, pas d'analyse."
    exit 0
}

$updatesAvailable = $false
$branchUpdates = $null
$mainUpdates = $null

# Vérifier si la branche existe sur origin
git rev-parse --verify --quiet "origin/$currentBranch" *> $null
if ($LASTEXITCODE -eq 0) {
    # Comparer local vs remote
    $behind = 0
    $behindOutput = git rev-list --count "HEAD..origin/$currentBranch" 2>$null
    if ($behindOutput) { $behind = [int]$behindOutput }
    $ahead = 0
    $aheadOutput = git rev-list --count "origin/$currentBranch..HEAD" 2>$null
    if ($aheadOutput) { $ahead = [int]$aheadOutput }
    
    if ($behind -eq 0 -and $ahead -eq 0) {
        Info "A jour avec origin/$currentBranch."
    } elseif ($behind -gt 0 -and $ahead -eq 0) {
        $updatesAvailable = $true
        $branchUpdates = $behind
        Info "$behind mise(s) a jour disponible(s) sur origin/${currentBranch}:"
        git log --oneline "HEAD..origin/$currentBranch" 2>$null | ForEach-Object { 
            Write-Host "      $_" -ForegroundColor Cyan 
        }
    } elseif ($ahead -gt 0 -and $behind -eq 0) {
        Info "Tu as $ahead commit(s) non publie(s)."
        Info "Pour pousser: git push -u origin $currentBranch"
    } else {
        Warn "Divergence: $ahead commit(s) locaux et $behind distants."
        Warn "A resoudre manuellement (git pull --rebase)."
    }
} else {
    Info "La branche '$currentBranch' n'est pas encore sur GitHub."
    Info "Pour publier: git push -u origin $currentBranch"
}

# Vérifier aussi origin/main si différent
if ($currentBranch -ne "main") {
    git rev-parse --verify --quiet "origin/main" *> $null
    if ($LASTEXITCODE -eq 0) {
        $newMain = 0
        $newMainOutput = git rev-list --count "HEAD..origin/main" 2>$null
        if ($newMainOutput) { $newMain = [int]$newMainOutput }
        if ($newMain -gt 0) {
            $mainUpdates = $newMain
            Info "origin/main a $newMain commit(s) que ta branche n'a pas:"
            git log --oneline "HEAD..origin/main" 2>$null -n 3 | ForEach-Object { 
                Write-Host "      $_" -ForegroundColor Magenta 
            }
            if ($newMain -gt 3) {
                Info "      ... et $(($newMain - 3)) autres"
            }
        }
    }
}

# ---------------------------------------------------------------- 5. Application des mises à jour
if (-not $updatesAvailable -and -not $mainUpdates) {
    Write-Host ""
    Say "[OK] Rien a mettre a jour."
    exit 0
}

if (-not $Apply) {
    Write-Host ""
    Say "[LIST] RESUMÉ DES MISES À JOUR DISPONIBLES:"
    if ($branchUpdates) {
        Write-Host "    • $branchUpdates update(s) sur origin/$currentBranch"
    }
    if ($mainUpdates) {
        Write-Host "    • $mainUpdates update(s) sur origin/main (branche main)"
    }
    Write-Host ""
    Warn "Pour appliquer ces mises a jour, relancez avec -Apply"
    Write-Host "Exemple: .\update_check.ps1 -Apply"
    Write-Host ""
    Warn "AVERTISSEMENT:"
    Write-Host "    - Les modifications locales non commitées peuvent causer des conflits"
    Write-Host "    - Sauvegardez vos changements importants avant d'appliquer"
    exit 0
}

# ---------------------------------------------------------------- 6. APPLY maintenant
Write-Host ""
Say "[WARN]  APPLICATION DES MISES À JOUR..."

$updated = $false

# Mise a jour depuis origin/currentBranch
if ($branchUpdates -and $branchUpdates -gt 0) {
    Say "Fusion de origin/$currentBranch ($branchUpdates commit(s))..."
    
    # Vérifier si pyproject.toml change (besoin de réinstaller dépendances)
    $depsChanged = [bool](git diff --name-only HEAD "origin/$currentBranch" -- pyproject.toml 2>$null)
    
    try {
        # Try fast-forward merge
        git merge --ff-only "origin/$currentBranch"
        
        if ($LASTEXITCODE -ne 0) {
            Warn "Fusion impossible (conflits ou modifications locales)."
            Warn "Consultez: git status"
            Warn "Puis: git merge --abort pour annuler"
        } else {
            $updated = $true
            Info "[OK] Fusion reussie."
            
            # Mettre à jour les dépendances si pyproject.toml a changé
            if ($depsChanged) {
                Say "pyproject.toml modifie : mise a jour des dependances..."
                $venvPy = ".venv\Scripts\python.exe"
                if (Test-Path $venvPy) {
                    & $venvPy -m pip install -e ".[dev,onnx,arduino]" -q 2>$null
                    if ($LASTEXITCODE -eq 0) {
                        Info "[OK] Dependances mises a jour."
                    } else {
                        Warn "[WARN]  Echec mise a jour dependances. Verifiez manuellement."
                    }
                }
            }
        }
    } catch {
        Warn "Erreur lors de la fusion: $($_.Exception.Message)"
    }
}

# Option pour merger origin/main (si demandé)
if ($mainUpdates -and $mainUpdates -gt 0) {
    Write-Host ""
    $choice = Read-Host "Voulez-vous aussi merger origin/main? ($mainUpdates commits) [o/N]"
    if ($choice -match "^[oOyY]") {
        Say "Fusion de origin/main ($mainUpdates commit(s))..."
        try {
            git merge origin/main --no-ff
            if ($LASTEXITCODE -eq 0) {
                $updated = $true
                Info "[OK] origin/main fusionne."
                
                # Tester après merge
                Say "Test apres merge..."
                $venvPy = ".venv\Scripts\python.exe"
                if (Test-Path $venvPy) {
                    & $venvPy -m pytest -q 2>$null
                    if ($LASTEXITCODE -ne 0) {
                        Warn "[WARN]  Tests echouent apres merge. Verifiez les changements."
                    }
                }
            }
        } catch {
            Warn "Erreur fusion origin/main: $($_.Exception.Message)"
        }
    }
}

if ($updated) {
    Write-Host ""
    Say "[OK] MISE À JOUR TERMINÉE"
    
    # Nouvelle info commit
    $newShort = git rev-parse --short HEAD 2>$null
    $newDate = git log -1 --format=%cd --date=short 2>$null
    
    Write-Host "    Nouveau commit: $newShort ($newDate)"
    Write-Host ""
    Write-Host "Prochaines etapes:"
    Write-Host "    1. Retester: .\run_fast.ps1"
    Write-Host "    2. Voir changements: git log --oneline -10"
    Write-Host "    3. Si probleme: git log --oneline -5 puis git revert <commit> (annule proprement)"
} else {
    Write-Host ""
    Say "[ERROR] AUCUNE MISE À JOUR APPLIQUÉE"
    Write-Host "    Raisons possibles:"
    Write-Host "    - Conflits de fusion"
    Write-Host "    - Modifications locales non commitées"
    Write-Host "    - Annulation utilisateur"
}

Write-Host ""
Say "NOTE FINALE:"
Write-Host "    Internet a ete utilise UNIQUEMENT pour le git fetch"
Write-Host "    Aucune autre connexion automatique"
Write-Host "    Pour rebasculer en mode hors ligne: fermez ce terminal"