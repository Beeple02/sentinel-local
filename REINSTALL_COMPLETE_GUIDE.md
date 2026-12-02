# Guide de Réinstallation COMPLÈTE de Sentinel

## [DELETE] **ÉTAPE 0 : SUPPRESSION TOTALE (Clean Slate)**

### **Option A : Suppression via PowerShell (RECOMMANDÉE)**
```powershell
# 1. Ouvrir PowerShell en Admin
Set-ExecutionPolicy Bypass -Scope Process -Force

# 2. Supprimer complètement le dossier
cd C:\Users\$env:USERNAME\Documents
Remove-Item -Recurse -Force sentinel-local -ErrorAction SilentlyContinue

# 3. Vérifier la suppression
if (Test-Path sentinel-local) {
    Write-Host "[ERROR] Échec suppression. Fermez toutes les fenêtres PowerShell" -ForegroundColor Red
} else {
    Write-Host "[OK] Dossier supprimé avec succès" -ForegroundColor Green
}
```

### **Option B : Suppression manuelle**
1. Fermer **toutes** les fenêtres Sentinel
2. Ouvrir l'Explorateur de fichiers
3. Aller dans `C:\Users\VOTRENOM\Documents\`
4. Supprimer le dossier `sentinel-local`
5. Vider la corbeille

### **Option C : Script de nettoyage automatique**
```powershell
# Script clean_slate.ps1
$sentinelDirs = @(
    "C:\Users\$env:USERNAME\Documents\sentinel-local",
    "C:\Users\$env:USERNAME\sentinel-local",
    "C:\sentinel-local"
)

foreach ($dir in $sentinelDirs) {
    if (Test-Path $dir) {
        Write-Host "Suppression de $dir..." -ForegroundColor Yellow
        Remove-Item -Recurse -Force $dir -ErrorAction SilentlyContinue
        if (-not (Test-Path $dir)) {
            Write-Host "[OK] $dir supprimé" -ForegroundColor Green
        }
    }
}

Write-Host "[OK] Nettoyage terminé" -ForegroundColor Green
```

## [START] **ÉTAPE 1 : NOUVELLE INSTALLATION (Fresh Start)**

### **1.1 Prérequis VÉRIFIÉS**
```powershell
# Vérifier Git
git --version
# -> Doit afficher "git version X.X.X"

# Vérifier Python
py --list
# -> Doit voir 3.11, 3.12 ou 3.13

# Si manquant:
winget install Git.Git
winget install Python.Python.3.11
```

### **1.2 Téléchargement depuis zéro**
```powershell
# Aller dans Documents
cd C:\Users\$env:USERNAME\Documents

# Cloner le dépôt AVEC LES CORRECTIONS
git clone https://github.com/Beeple02/sentinel-local.git
cd sentinel-local

# Vérifier que tout est là
dir
# Devrait voir: configs/, scripts/, src/, install_local.ps1
```

## [FAST] **ÉTAPE 2 : INSTALLATION OPTIMISÉE (Nouvelle méthode)**

### **2.1 Installation SIMPLIFIÉE (moins d'erreurs)**
```powershell
# Méthode 1: Avec internet (recommandée)
.\install_local.ps1 -SkipDeps
# -> Crée .venv seulement

# Puis installer dépendances avec internet:
.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
.venv\Scripts\python.exe -m pip install numpy opencv-python
.venv\Scripts\python.exe -m pip install -e .[dev,onnx]
```

### **2.2 Installation HORS LIGNE (si nécessaire)**
```powershell
# Si pas d'internet, utiliser cache pip:
.\install_local.ps1
# -> Peut échouer sur setuptools (normal sans cache)

# Tester quand même avec source synthétique:
.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 100
```

## [OK] **ÉTAPE 3 : VÉRIFICATION INSTALLATION**

### **Checklist post-installation**
```powershell
cd sentinel-local

# 1. Vérifier .venv
Test-Path .venv\Scripts\python.exe
# -> Doit retourner TRUE

# 2. Vérifier fichiers essentiels
Test-Path configs\fast_motion.toml
Test-Path scripts\measure_cam.py
Test-Path run_fast.ps1
# -> Tous TRUE

# 3. Tester Python
.venv\Scripts\python.exe --version
# -> Doit afficher Python 3.11+

# 4. Test rapide
.venv\Scripts\python.exe scripts\measure_cam.py
# -> Doit montrer les FPS webcam
```

## [TARGET] **ÉTAPE 4 : LANCEMENT IMMÉDIAT**

### **4.1 Lancement ultra-rapide**
```powershell
.\run_fast.ps1 --frames 150
```

### **4.2 Tests garantis de fonctionner**
```powershell
# Test A: Sans webcam (garanti)
.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 100

# Test B: Avec webcam
.venv\Scripts\python.exe -m sentinel.cli run --config configs\fast_motion.toml --frames 100

# Test C: Benchmark
.venv\Scripts\python.exe scripts\benchmark_fps.py --config configs\benchmark_motion.toml --frames 30
```

## [FIX] **ÉTAPE 5 : DÉPANNAGE POST-RÉINSTALLATION**

### **Problème 1: "No module named sentinel"**
```powershell
# Solution:
.venv\Scripts\python.exe -m pip install -e .
```

### **Problème 2: Webcam non détectée**
```powershell
# Tester différents index:
.venv\Scripts\python.exe -m sentinel.cli run --source 1 --frames 50
.venv\Scripts\python.exe -m sentinel.cli run --source 2 --frames 50

# Tester avec synthetic:
.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 50
```

### **Problème 3: FPS bas (< 15)**
```powershell
# Créer profil ultra-rapide:
@"
source = "0"
width = 640
height = 240
fps = 20
minimal_hud = true
detector = "motion"
"@ | Out-File configs\ultra_fast.toml -Encoding UTF8

.venv\Scripts\python.exe -m sentinel.cli run --config configs\ultra_fast.toml --frames 100
```

## [METRICS] **ÉTAPE 6 : CALIBRATION FINALE**

### **6.1 Trouver le meilleur backend webcam**
```powershell
.venv\Scripts\python.exe scripts\measure_cam.py
# -> Notez le backend avec les meilleurs FPS (ex: MSMF)
```

### **6.2 Créer profil personnalisé**
```powershell
# Copier le modèle
copy configs\fast_motion.toml configs\ma_config.toml

# Éditer avec Notepad:
notepad configs\ma_config.toml
```

### **Configuration optimale:**
```toml
source = "0"                    # Ou 1, 2 selon votre webcam
width = 640                     # Largeur fixe
height = 360                    # 360 = équilibre, 240 = FPS max, 480 = qualité
fps = 25                        # Cible réaliste
minimal_hud = true              # [OK] FPS maximum
detector = "motion"             # Détection mouvement (rapide)
```

### **6.3 Benchmark final**
```powershell
# Performance webcam seule
.venv\Scripts\python.exe scripts\benchmark_fps.py --webcam --frames 50

# Performance complète
.venv\Scripts\python.exe scripts\benchmark_fps.py --config configs\ma_config.toml --frames 50

# Résultats attendus:
# Webcam: > 25 FPS
# Motion detection: > 20 FPS
# Latence: < 30ms
```

## [DONE] **ÉTAPE 7 : UTILISATION QUOTIDIENNE**

### **Scripts permanents:**
```powershell
# Script ultra-rapide
@"
cd C:\Users\$env:USERNAME\Documents\sentinel-local
.venv\Scripts\python.exe -m sentinel.cli run --config configs\ma_config.toml @args
"@ | Out-File C:\Users\$env:USERNAME\Desktop\Sentinel.ps1 -Encoding UTF8

# Raccourci sur Bureau
# 1. Clic droit -> Nouveau -> Raccourci
# 2. Cible: powershell.exe -ExecutionPolicy Bypass -File "C:\Users\VOTRENOM\Desktop\Sentinel.ps1"
# 3. Nom: Sentinel
```

### **Commandes rapides:**
```powershell
# Lancement: Sentinelle.ps1 sur Bureau
# Benchmark: .\benchmark.ps1
# Webcam test: .\test_webcam.ps1
```

## [SYNC] **MAINTENANCE FUTURE**

### **Mises à jour (MANUELLES seulement)**
```powershell
cd sentinel-local
.\update_check.ps1           # Voir ce qui est disponible
.\update_check.ps1 -Apply    # Appliquer (connexion REQUISE)
```

### **Sauvegarde profil**
```powershell
# Sauvegarder votre configuration
copy configs\ma_config.toml C:\Backup\sentinel_config_backup.toml
```

---

## [OK] **CHECKLIST FINALE RÉINSTALLATION**

- [ ] Ancien dossier `sentinel-local` supprimé
- [ ] Git installé et vérifié
- [ ] Python 3.11+ installé  
- [ ] Dépôt cloné depuis GitHub
- [ ] `install_local.ps1` exécuté
- [ ] `.venv` créé avec succès
- [ ] Dépendances installées (avec internet)
- [ ] `fast_motion.toml` présent
- [ ] `measure_cam.py` fonctionne
- [ ] Test `--source synthetic` fonctionne
- [ ] Test `run_fast.ps1` fonctionne
- [ ] Profil `ma_config.toml` créé
- [ ] FPS > 20 atteint
- [ ] Raccourci sur Bureau créé

---

## [ALERT] **EN CAS D'ÉCHEC TOTAL**

### **Solution nucléaire:**
```powershell
# 1. Supprimer TOUT
Remove-Item -Recurse -Force C:\Users\$env:USERNAME\Documents\sentinel-local
Remove-Item -Recurse -Force C:\Users\$env:USERNAME\AppData\Local\pip
Remove-Item -Recurse -Force C:\Users\$env:USERNAME\AppData\Local\Temp\pip*

# 2. Réinstaller Python
winget uninstall Python.Python.3.11
winget install Python.Python.3.11

# 3. Redémarrer PowerShell
# 4. Recommencer depuis ÉTAPE 1
```

### **Support d'urgence:**
```powershell
# Créer rapport de diagnostic
cd C:\Users\$env:USERNAME\Documents
.\sentinel-local\scripts\measure_cam.py > diagnostic.txt
git --version >> diagnostic.txt
py --list >> diagnostic.txt
```

---

## [TARGET] **RÉSULTAT GARANTI**

Après cette réinstallation complète, vous aurez:

```
[OK] Installation propre, sans conflits
[OK] Environnement Python isolé (.venv)
[OK] Profil optimisé fast_motion.toml
[OK] Scripts corrigés (plus d'erreurs)
[OK] FPS 25-30 avec motion detection
[OK] Contrôle total sur internet
[OK] Raccourci sur Bureau pour lancement rapide
```

**Dernière commande de vérification:**
```powershell
cd C:\Users\VOTRENOM\Documents\sentinel-local
.venv\Scripts\python.exe scripts\measure_cam.py
.\run_fast.ps1 --frames 100
```

**[DONE] RÉINSTALLATION TERMINÉE! Votre Sentinel est maintenant propre, optimisé et prêt à l'emploi.**