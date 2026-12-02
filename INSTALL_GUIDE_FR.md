# Guide d'Installation et Utilisation de Sentinel - MODE LOCAL

## [LIST] **Principe de Fonctionnement**
- **Installation initiale**: Clone du dépôt + installation dépendances (une seule fois)
- **Exécution normale**: 100% hors ligne - pas d'internet nécessaire
- **Mises à jour**: Manuel uniquement quand VOUS décidez (`update_check.ps1`)

## [START] **ÉTAPE 1: Installation Initiale**

### Option A: Si vous n'avez PAS encore le dépôt
```powershell
# 1. Ouvrir PowerShell
# 2. Naviguer où vous voulez installer
cd C:\Users\votre_nom\Documents

# 3. Lancer l'installation
powershell -ExecutionPolicy Bypass -File .\install_local.ps1
```

### Option B: Si vous avez DÉJÀ le dépôt
```powershell
cd sentinel-local
powershell -ExecutionPolicy Bypass -File .\install_local.ps1
```

### Options disponibles:
```powershell
# Installer dans un dossier spécifique
.\install_local.ps1 -RepoDir "C:\mon_sentinel"

# Choisir une branche spécifique
.\install_local.ps1 -Branch "perf-openvino"

# Sauter la création de l'environnement virtuel
.\install_local.ps1 -SkipVenv

# Sauter l'installation des dépendances (si déjà fait)
.\install_local.ps1 -SkipDeps
```

## [TARGET] **ÉTAPE 2: Premier Lancement**

```powershell
cd sentinel-local

# Lancer avec le profil optimisé (HUD minimal, motion detection)
.\run_fast.ps1

# OU lancer avec options spécifiques
.\run_fast.ps1 --frames 200 --headless
```

**Paramètres du profil `fast_motion`**:
- Source: Webcam 0
- Résolution: 640x360 (optimisée pour FPS)
- Détecteur: Motion (pas besoin de modèle)
- HUD: Minimal (boîtes + trails seulement)
- FPS cible: 25

## [FIX] **ÉTAPE 3: Personnalisation**

### Créer votre propre profil:
1. Copiez un profil existant:
```powershell
copy configs\fast_motion.toml configs\ma_config.toml
```

2. Éditez `ma_config.toml`:
```toml
source = "0"           # Webcam (0, 1, 2...)
width = 640            # Largeur
height = 480           # Hauteur (480 pour plus de détails)
fps = 20               # FPS cible
minimal_hud = true     # HUD minimal = plus rapide
# minimal_hud = false  # HUD complet = plus beau mais plus lent
```

3. Lancez avec votre profil:
```powershell
.\.venv\Scripts\python.exe -m sentinel.cli run --config configs\ma_config.toml
```

## [SYNC] **ÉTAPE 4: Mises à Jour (MANUELLES SEULEMENT)**

### Vérifier les mises à jour disponibles (sans appliquer):
```powershell
# Voir version locale seulement (pas d'internet)
.\update_check.ps1 -LocalOnly

# Voir ce qui est disponible sur GitHub (connexion internet)
.\update_check.ps1

# Résultat:
# - Affiche les commits disponibles
# - Ne fait RIEN automatiquement
```

### Appliquer les mises à jour (si vous les voulez):
```powershell
# Vérifier ET appliquer les mises à jour
.\update_check.ps1 -Apply

# Étapes que fait le script:
# 1. Se connecte à GitHub (uniquement maintenant)
# 2. Télécharge les nouveaux commits
# 3. Vous demande confirmation pour chaque fusion
# 4. Met à jour les dépendances si nécessaire
```

## [METRICS] **Profils Disponibles**

| Profil | Détecteur | Résolution | HUD | FPS | Usage |
|--------|-----------|------------|-----|-----|-------|
| **`fast_motion`** | Motion | 640x360 | Minimal | 25-30 | **RECOMMANDÉ** - Rapide, hors ligne |
| `person.toml` | OpenVINO YOLO | 640x480 | Complet | 3-10 | Reconnaissance personnes (besoin modèle) |
| `laptop.toml` | Motion | 640x480 | Complet | 15-20 | Configuration standard |
| `rpi.toml` | Motion | 320x240 | Complet | 15-25 | Raspberry Pi optimisé |

## [ALERT] **Dépannage**

### "ImportError: No module named 'sentinel'"
```powershell
# Réinstaller en mode développement
.\.venv\Scripts\python.exe -m pip install -e .
```

### "FileNotFoundError: models/person.onnx"
```powershell
# Utilisez motion detection à la place
.\run_fast.ps1

# OU téléchargez un modèle ONNX manuellement
# Placez-le dans models/person.onnx
```

### "OpenCV: Can't open camera"
```powershell
# Essayez une autre source
.\.venv\Scripts\python.exe -m sentinel.cli run --source 1

# OU testez avec source synthétique
.\.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 100
```

### Webcam ne fonctionne pas
```powershell
# Vérifiez quelle webcam est disponible
.\.venv\Scripts\python.exe scripts\measure_cam.py
```

## [DEMO] **Commandes Rapides**

```powershell
# Lancement rapide
.\run_fast.ps1

# Avec la webcam 1
.\run_fast.ps1 --source 1

# Mode headless (pas de fenêtre)
.\run_fast.ps1 --headless --frames 500

# Test benchmark
.\.venv\Scripts\python.exe scripts\benchmark_fps.py --webcam
.\.venv\Scripts\python.exe scripts\benchmark_fps.py --config configs\fast_motion.toml --frames 100
```

## [LOCK] **Sécurité & Confidentialité**

[OK] **Points positifs:**
- Aucune connexion internet automatique
- Toutes les données restent sur votre PC
- Pas de téléchargement automatique de modèles
- Mises à jour manuelles seulement quand VOUS décidez

[WARN] **À savoir:**
- `update_check.ps1` se connecte à GitHub QUAND vous le lancez
- Si vous utilisez YOLO, le modèle se télécharge au premier lancement
- Les vidéos sont enregistrées localement dans `data/`

## [NOTE] **Fichiers Importants**

```
sentinel-local/
+-- install_local.ps1      # Installation initiale
+-- update_check.ps1       # Mises à jour manuelles
+-- run_fast.ps1          # Lancement rapide
+-- configs/              # Profiles de configuration
|   +-- fast_motion.toml  # [OK] Profil recommandé
|   +-- person.toml       # Profil YOLO (besoin modèle)
+-- scripts/
|   +-- benchmark_fps.py  # Test de performance
|   +-- measure_cam.py    # Test webcam
+-- data/                 # Données enregistrées
```

## [SOS] **Support**

Problèmes courants:
1. **Git non installé**: `winget install Git.Git`
2. **Python non installé**: `winget install Python.Python.3.11`
3. **Permissions PowerShell**: Exécutez en tant qu'administrateur

Pour réinstaller complètement:
```powershell
Remove-Item -Recurse -Force sentinel-local
# Puis recommencer depuis l'Étape 1
```

## [OK] **Checklist de Démarrage**

- [ ] Git installé (`git --version`)
- [ ] Python 3.11+ installé (`python --version`)
- [ ] Installation lancée avec `install_local.ps1`
- [ ] Testé avec `.\run_fast.ps1`
- [ ] Webcam fonctionne
- [ ] FPS > 20 (vérifier dans le HUD)

**Bonne utilisation de Sentinel! [VIDEO]**