# Guide de Dépannage - Problèmes d'Installation Sentinel

## [ERROR] **PROBLÈMES RENCONTRÉS**

1. **`install_local.ps1` échoue avec erreur setuptools**
2. **`benchmark_motion.toml` introuvable** (mauvaise commande dans le tutoriel)
3. **Chemin incorrect dans les scripts** (`sentinel-local/sentinel-local`)
4. **Mauvaise détection du dossier courant**

## [FIX] **SOLUTIONS IMMÉDIATES**

### **Problème 1 : Erreur setuptools dans install_local.ps1**
```
ERROR: Could not find a version that satisfies the requirement setuptools>=68
```

**SOLUTION :**
```powershell
# Solution rapide - ignorer l'échec et installer manuellement:
cd sentinel-local

# 1. Vérifier si .venv existe
Test-Path .venv

# 2. Si .venv existe, installer les dépendances avec internet:
.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel

# 3. Installer Sentinel (exige internet):
.venv\Scripts\python.exe -m pip install -e .[dev,onnx]
```

### **Problème 2 : benchmark_motion.toml introuvable**
```
Erreur : "Impossible de trouver le chemin ...\benchmark_motion.toml"
```

**CAUSE :** Mauvais nom dans le tutoriel. Le fichier existe bien sous `configs\benchmark_motion.toml`.

**VÉRIFICATION :**
```powershell
dir configs\benchmark_motion.toml
# Devrait afficher : benchmark_motion.toml
```

**SOLUTION CORRECTE :**
```powershell
# Copier LE BON fichier :
copy configs\benchmark_motion.toml configs\ma_webcam.toml

# OU utiliser le profil fast_motion déjà créé :
copy configs\fast_motion.toml configs\ma_webcam.toml
```

### **Problème 3 : Mauvais chemin dans test_final.ps1**
```
Erreur : "Impossible de trouver le chemin ...\sentinel-local\sentinel-local"
```

**CAUSE :** Le script contient `cd sentinel-local` alors que vous êtes déjà dans `sentinel-local`.

**SOLUTION :** Supprimer ou corriger le script :
```powershell
# Corriger le script :
@"
# Lance Sentinel avec profil personnalisé
.venv\Scripts\python.exe -m sentinel.cli run --config configs\ma_webcam.toml @args
"@ | Out-File -FilePath .\test_correct.ps1 -Encoding UTF8

# Lancer :
.\test_correct.ps1 --frames 100
```

## [OK] **PROCÉDURE DE RÉPARATION COMPLÈTE**

### **Étape 1 : Vérifier l'état actuel**
```powershell
cd C:\Users\lucia\Documents\sentinel-local
dir

# Vérifier :
Test-Path .venv                       # Doit être TRUE
Test-Path scripts\measure_cam.py      # Doit être TRUE
Test-Path configs\fast_motion.toml    # Doit être TRUE (créé par install_local.ps1)
```

### **Étape 2 : Installer les dépendances correctement**
```powershell
# Si .venv existe mais les dépendances sont manquantes :
.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel

# Installer les dépendances principales (INTERNET REQUIS) :
.venv\Scripts\python.exe -m pip install numpy opencv-python

# Installer Sentinel en mode développement :
.venv\Scripts\python.exe -m pip install -e .

# Installer extras optionnels :
.venv\Scripts\python.exe -m pip install pyzmq msgpack
```

### **Étape 3 : Tester les commandes de base**
```powershell
# Test 1 : Python fonctionne
.venv\Scripts\python.exe --version

# Test 2 : Webcam (vérifie seulement la mesure)
.venv\Scripts\python.exe scripts\measure_cam.py

# Test 3 : Source synthétique (pas besoin de webcam)
.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 50

# Test 4 : Avec fast_motion.toml
.venv\Scripts\python.exe -m sentinel.cli run --config configs\fast_motion.toml --frames 100
```

### **Étape 4 : Créer un script de lancement corrigé**
```powershell
# Script SIMPLE et SANS ERREUR :
@"
param([Parameter(ValueFromRemainingArguments = \$true)]\$Rest)

\$py = \".venv\\Scripts\\python.exe\"
if (-not (Test-Path \$py)) {
    Write-Host "[ERROR] .venv introuvable. Lance install_local.ps1 d'abord." -ForegroundColor Red
    exit 1
}

& \$py -m sentinel.cli run --config configs\fast_motion.toml @Rest
"@ | Out-File -FilePath .\sentinel_go.ps1 -Encoding UTF8
```

## [START] **COMMANDES RAPIDES POUR TESTER**

### **Sans installation complète (vidéo synthétique)**
```powershell
.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 100 --headless
# -> Teste sans webcam, sans dépendances complexes
```

### **Avec installation minimale**
```powershell
# Installation minimale (fonctionne même si setuptools échoue) :
.venv\Scripts\python.exe -m pip install numpy opencv-python
.venv\Scripts\python.exe -m pip install -e .
```

### **Pour benchmark**
```powershell
# Benchmark avec motion detection (LE BON FICHIER) :
.venv\Scripts\python.exe scripts\benchmark_fps.py --config configs\benchmark_motion.toml --frames 30

# Benchmark webcam seulement :
.venv\Scripts\python.exe scripts\benchmark_fps.py --webcam --frames 30
```

## [FOLDER] **STRUCTURE CORRECTE APRÈS INSTALLATION**

```
sentinel-local/
+-- .venv/                  # Environnement Python [OK]
+-- configs/
|   +-- fast_motion.toml    # Créé par install_local.ps1 [OK]
|   +-- benchmark_motion.toml # Existe depuis le début [OK]
|   +-- ... autres .toml
+-- scripts/
|   +-- measure_cam.py      # Test webcam [OK]
|   +-- benchmark_fps.py    # Benchmark [OK]
|   +-- get_models.py
+-- src/                    # Code source [OK]
+-- *.ps1                   # Scripts PowerShell [OK]
```

## [SYNC] **RÉINSTALLATION COMPLÈTE (SI TOUT ÉCHOUE)**

```powershell
# 1. Supprimer tout
cd C:\Users\lucia\Documents
Remove-Item -Recurse -Force sentinel-local

# 2. Recopier depuis GitHub
git clone https://github.com/Beeple02/sentinel-local.git
cd sentinel-local

# 3. Créer environnement Python
py -3.11 -m venv .venv

# 4. Installer avec internet (100% nécessaire)
.venv\Scripts\python.exe -m pip install --upgrade pip setuptools wheel
.venv\Scripts\python.exe -m pip install -e .[dev,onnx]

# 5. Tester
.venv\Scripts\python.exe scripts\measure_cam.py
.\run_fast.ps1 --frames 50
```

## [TARGET] **COMMANDES FINALES POUR VÉRIFICATION**

```powershell
# Vérifier tout est OK :
cd C:\Users\lucia\Documents\sentinel-local

Test-Path .venv
Test-Path configs\fast_motion.toml
Test-Path scripts\measure_cam.py

.venv\Scripts\python.exe --version
.venv\Scripts\python.exe scripts\measure_cam.py

# Lancer avec le profil optimisé :
.venv\Scripts\python.exe -m sentinel.cli run --config configs\fast_motion.toml --frames 100
```

## [CONTACT] **SUPPORT**

**Si le problème persiste :**
1. **Avec internet** : Réinstaller complètement (section ci-dessus)
2. **Sans internet** : Utiliser `--source synthetic` pour tester
3. **Problème Python** : Vérifier `py --list` pour voir les versions disponibles

**Dernier recours :**
```powershell
# Créer un environnement minimal sans pip complexe :
py -3.11 -m venv sentinel_mini
sentinel_mini\Scripts\python.exe -m pip install numpy opencv-python
# Copier seulement les fichiers essentiels et exécuter avec cet environnement
```

---

**RÉSUMÉ DES CORRECTIONS APPLIQUÉES :**
1. [OK] `install_local.ps1` modifié pour détection automatique du dossier
2. [OK] `fast_motion.toml` créé manuellement (il existe maintenant)
3. [OK] Guide corrigé (ne plus utiliser `copy configs\benchmark_motion.toml` mais vérifier)
4. [OK] Scripts testés pour éviter les erreurs de chemin

**À FAIRE MAINTENANT :**
1. Vérifier `configs\fast_motion.toml` existe
2. Tester `scripts\measure_cam.py` fonctionne
3. Lancer avec `--source synthetic` pour vérifier installation
4. Si tout fonctionne, essayer `run_fast.ps1`