#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Guide pas à pas pour booter Sentinel en local - COMPLET

.DESCRIPTION
  Ce script guide étape par étape le démarrage local de Sentinel avec benchmarks.
  Suis les instructions dans l'ordre.

.EXAMPLE
  .\BOOT_LOCAL_GUIDE.ps1
#>

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "[START] GUIDE PAS À PAS POUR BOOTER SENTINEL EN LOCAL" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host ""

# ===== ÉTAPE 0: VÉRIFICATIONS PRÉLIMINAIRES =====
Write-Host "ÉTAPE 0/7: VÉRIFICATIONS SYSTÈME" -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor Gray

# Vérifier Python
$pythonStatus = "[ERROR] Non trouvé"
try {
    $pythonVersion = python --version 2>&1
    if ($pythonVersion -like "*Python*") {
        $pythonStatus = "[OK] $pythonVersion"
    }
} catch {
    # Essayer avec py
    try {
        $pythonVersion = py --version 2>&1
        if ($pythonVersion -like "*Python*") {
            $pythonStatus = "[OK] $pythonVersion (via py)"
        }
    } catch {}
}

Write-Host "Python: $pythonStatus" -ForegroundColor White

# Vérifier Git
$gitStatus = "[ERROR] Non trouvé"
try {
    $gitVersion = git --version 2>&1
    if ($gitVersion -like "*git version*") {
        $gitStatus = "[OK] $gitVersion"
    }
} catch {}

Write-Host "Git: $gitStatus" -ForegroundColor White

# Vérifier dossier sentinel-local
$repoStatus = "[ERROR] Dossier non trouvé"
if (Test-Path "C:\Users\lucia\Documents\sentinel-local") {
    $repoStatus = "[OK] Dossier existant"
}
Write-Host "Dossier sentinel-local: $repoStatus" -ForegroundColor White

Write-Host ""
Write-Host "Appuie sur ENTER pour continuer..." -ForegroundColor Yellow
$null = Read-Host

# ===== ÉTAPE 1: INSTALLATION DE BASE =====
Write-Host "`nÉTAPE 1/7: INSTALLATION DE BASE DE SENTINEL" -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor Gray

Write-Host "1. Aller dans le dossier sentinel-local:" -ForegroundColor White
Write-Host "   cd `"C:\Users\lucia\Documents\sentinel-local`"" -ForegroundColor Gray

Write-Host "`n2. Installer l'environnement virtuel et dépendances:" -ForegroundColor White
Write-Host "   .\install_local.ps1" -ForegroundColor Gray

Write-Host ""
Write-Host "[IDEA] Cette étape peut prendre 2-5 minutes selon connexion internet." -ForegroundColor Yellow
Write-Host "   Laisse le script terminer complètement." -ForegroundColor Yellow

Write-Host ""
Write-Host "Appuie sur ENTER quand tu as exécuté la commande ci-dessus..." -ForegroundColor Yellow
$null = Read-Host

# ===== ÉTAPE 2: VÉRIFICATION INSTALLATION =====
Write-Host "`nÉTAPE 2/7: VÉRIFICATION DE L'INSTALLATION" -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor Gray

Write-Host "Vérifier que .venv existe:" -ForegroundColor White
Write-Host "   dir .venv 2>nul && echo `"[OK] Environment existe`" || echo `"[ERROR] Environment manquant`"" -ForegroundColor Gray

Write-Host "`nTester Python dans l'environnement:" -ForegroundColor White
Write-Host "   .\.venv\Scripts\python.exe --version" -ForegroundColor Gray

Write-Host "`nTester l'import de Sentinel:" -ForegroundColor White
Write-Host "   .\.venv\Scripts\python.exe -c `"import sys; sys.path.insert(0, '.'); from sentinel.core.world import World; print('[OK] Import OK')`"" -ForegroundColor Gray

Write-Host ""
Write-Host "Appuie sur ENTER pour continuer..." -ForegroundColor Yellow
$null = Read-Host

# ===== ÉTAPE 3: TEST DU SYSTÈME DE BENCHMARK =====
Write-Host "`nÉTAPE 3/7: TEST DU SYSTÈME DE BENCHMARK" -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor Gray

Write-Host "Lancer le test rapide du système de benchmark:" -ForegroundColor White
Write-Host "   .\benchmarks\quick_test.ps1" -ForegroundColor Gray

Write-Host ""
Write-Host "[METRICS] Ce test vérifie:" -ForegroundColor Yellow
Write-Host "   - Les imports Python fonctionnent" -ForegroundColor Gray
Write-Host "   - Les détecteurs peuvent être créés" -ForegroundColor Gray
Write-Host "   - La structure de benchmark est correcte" -ForegroundColor Gray
Write-Host "   - Les configurations existent" -ForegroundColor Gray

Write-Host ""
Write-Host "Appuie sur ENTER quand le test est terminé..." -ForegroundColor Yellow
$null = Read-Host

# ===== ÉTAPE 4: PRÉPARATION DES DONNÉES DE TEST =====
Write-Host "`nÉTAPE 4/7: PRÉPARATION DES DONNÉES DE TEST" -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor Gray

Write-Host "CHOIX A: Télécharger des vidéos de test publiques" -ForegroundColor White
Write-Host "   .\scripts\download_test_videos.ps1" -ForegroundColor Gray

Write-Host "`nCHOIX B: Utiliser tes vidéos Ostrich existantes" -ForegroundColor White
Write-Host "   # Créer dossier videos si pas existant" -ForegroundColor Gray
Write-Host "   mkdir videos 2>nul || echo 'Dossier existe déjà'" -ForegroundColor Gray
Write-Host "   # Copier vidéos Ostrich depuis ton dossier" -ForegroundColor Gray
Write-Host "   copy `"C:\Users\lucia\Ostrich_Videos\*.mp4`" `".\videos\`" 2>nul || echo 'Pas de vidéos Ostrich trouvées'" -ForegroundColor Gray

Write-Host ""
Write-Host "[FOLDER] Après cette étape, avoir 1+ vidéo MP4 dans .\videos\" -ForegroundColor Yellow

Write-Host ""
Write-Host "Appuie sur ENTER pour continuer..." -ForegroundColor Yellow
$null = Read-Host

# ===== ÉTAPE 5: FAST BENCHMARK (TEST RAPIDE) =====
Write-Host "`nÉTAPE 5/7: FAST BENCHMARK (2-3 minutes)" -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor Gray

Write-Host "Choisir une vidéo de test:" -ForegroundColor White

Write-Host "`nOPTION 1: Avec vidéo réelle (si disponible):" -ForegroundColor Cyan
Write-Host "   .\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath `".\videos\simple_walking.mp4`"" -ForegroundColor Gray
Write-Host "   OU" -ForegroundColor Gray
Write-Host "   .\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath `".\videos\ostrich_walking.mp4`"" -ForegroundColor Gray

Write-Host "`nOPTION 2: Avec source synthétique (pas besoin de fichier):" -ForegroundColor Cyan
Write-Host "   .\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath `"synthetic`"" -ForegroundColor Gray

Write-Host ""
Write-Host "[FAST] Ce benchmark rapide donne:" -ForegroundColor Yellow
Write-Host "   - FPS de chaque modèle (motion, yolo, hybrid)" -ForegroundColor Gray
Write-Host "   - Latence par frame" -ForegroundColor Gray
Write-Host "   - Score de précision (si ground truth disponible)" -ForegroundColor Gray
Write-Host "   - Rapport initial" -ForegroundColor Gray

Write-Host ""
Write-Host "Appuie sur ENTER quand le fast benchmark est terminé..." -ForegroundColor Yellow
$null = Read-Host

# ===== ÉTAPE 6: SLOW BENCHMARK (ÉVALUATION SÉRIEUSE) =====
Write-Host "`nÉTAPE 6/7: SLOW BENCHMARK (15-30 minutes)" -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor Gray

Write-Host "L'évaluation complète et sérieuse:" -ForegroundColor White

Write-Host "`nCOMMANDE COMPLÈTE:" -ForegroundColor Cyan
Write-Host "   .\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario all" -ForegroundColor Gray

Write-Host "`nVERSION COURTE (moins de scénarios):" -ForegroundColor Cyan
Write-Host "   .\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario simple" -ForegroundColor Gray

Write-Host "`nAVEC CONFIGURATION PERSONNALISÉE:" -ForegroundColor Cyan
Write-Host "   .\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario all -SlowDuration 180" -ForegroundColor Gray

Write-Host ""
Write-Host "[SLOW] Cette étape évalue SÉRIEUSEMENT:" -ForegroundColor Yellow
Write-Host "   - 5 scénarios réalistes (facile -> difficile)" -ForegroundColor Gray
Write-Host "   - Métriques avancées: FPS, latence, précision, rappel, F1, AP@0.5" -ForegroundColor Gray
Write-Host "   - Utilisation CPU et mémoire" -ForegroundColor Gray
Write-Host "   - Stabilité du tracking" -ForegroundColor Gray
Write-Host "   - Rapport exécutif avec recommandations" -ForegroundColor Gray

Write-Host ""
Write-Host "[WARN]  ATTENTION: Cette étape prend 15-30 minutes!" -ForegroundColor Red
Write-Host "    Laisse l'ordinateur tranquille pendant l'exécution." -ForegroundColor Yellow

Write-Host ""
Write-Host "Appuie sur ENTER quand le slow benchmark est terminé..." -ForegroundColor Yellow
$null = Read-Host

# ===== ÉTAPE 7: ANALYSE DES RÉSULTATS =====
Write-Host "`nÉTAPE 7/7: ANALYSE DES RÉSULTATS" -ForegroundColor Green
Write-Host "----------------------------------------" -ForegroundColor Gray

Write-Host "1. Voir les résultats générés:" -ForegroundColor White
Write-Host "   dir .\benchmark_results\* -Include *.md, *.csv -Recurse | Select-Object -First 5" -ForegroundColor Gray

Write-Host "`n2. Générer un rapport synthétique:" -ForegroundColor White
Write-Host "   .\.venv\Scripts\python.exe -m benchmarks analyze --results-dir `".\benchmark_results`" --format report" -ForegroundColor Gray

Write-Host "`n3. Voir le meilleur modèle (manuellement):" -ForegroundColor White
Write-Host "   # Ouvrir le fichier rapport dans notepad" -ForegroundColor Gray
Write-Host "   notepad `".\benchmark_results\benchmark_report_*.md`"" -ForegroundColor Gray

Write-Host "`n4. Option: Sauvegarder le rapport final:" -ForegroundColor White
Write-Host "   .\.venv\Scripts\python.exe -m benchmarks analyze --results-dir `".\benchmark_results`" --format report > evaluation_finale.md" -ForegroundColor Gray

Write-Host ""
Write-Host "[CHART] DANS LE RAPPORT, REGARDE:" -ForegroundColor Yellow
Write-Host "   - [WINNER] CLASSEMENT GÉNÉRAL: Quel modèle est le meilleur?" -ForegroundColor Gray
Write-Host "   - [METRICS] FPS vs F1-Score: Compromis performance/précision" -ForegroundColor Gray
Write-Host "   - [TARGET] RECOMMANDATIONS: Quel modèle pour quel use-case?" -ForegroundColor Gray
Write-Host "   - [WARN]  PROBLÈMES IDENTIFIÉS: Faux positifs, instabilité, etc." -ForegroundColor Gray

# ===== BONUS: COMMANDES RAPIDES =====
Write-Host "`n==========================================================" -ForegroundColor Cyan
Write-Host "[NEW] COMMANDES RAPIDES POUR RÉFÉRENCE" -ForegroundColor Magenta
Write-Host "==========================================================" -ForegroundColor Cyan

Write-Host "`n[FIX] MAINTENANCE:" -ForegroundColor White
Write-Host "   .\install_local.ps1              # Réinstaller" -ForegroundColor Gray
Write-Host "   .\benchmarks\quick_test.ps1      # Tester système" -ForegroundColor Gray
Write-Host "   .\scripts\download_test_videos.ps1 # Télécharger données" -ForegroundColor Gray

Write-Host "`n[TEST] TESTS:" -ForegroundColor White
Write-Host "   .\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath synthetic" -ForegroundColor Gray
Write-Host "   .\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario simple" -ForegroundColor Gray
Write-Host "   .\benchmarks\run_benchmarks.ps1 -Scenario all" -ForegroundColor Gray

Write-Host "`n[METRICS] ANALYSE:" -ForegroundColor White
Write-Host "   .\.venv\Scripts\python.exe -m benchmarks analyze --results-dir .\benchmark_results --format report" -ForegroundColor Gray

Write-Host "`n[TARGET] DÉMARRAGE RAPIDE (3 commandes):" -ForegroundColor Green
Write-Host "   1. .\install_local.ps1" -ForegroundColor Gray
Write-Host "   2. .\benchmarks\quick_test.ps1" -ForegroundColor Gray
Write-Host "   3. .\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario all" -ForegroundColor Gray

Write-Host "`n==========================================================" -ForegroundColor Cyan
Write-Host "[OK] GUIDE TERMINÉ!" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Cyan

Write-Host "`nProchaines étapes:" -ForegroundColor White
Write-Host "1. Exécute ÉTAPE 1: .\install_local.ps1" -ForegroundColor Yellow
Write-Host "2. Puis ÉTAPE 3: .\benchmarks\quick_test.ps1" -ForegroundColor Yellow
Write-Host "3. Enfin ÉTAPE 6: .\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario all" -ForegroundColor Yellow

Write-Host "`nBesoin d'aide? Relis le guide ou demande des précisions!" -ForegroundColor Cyan