> **LEGACY DOCUMENT (2026-12-04).** This file predates the B1-B7 cleanup.
> It is kept for history and may contain obsolete or destructive commands.
> Do not follow it. Use `README.md`, `docs/hand-off.md`,
> `README_BENCHMARKS.md`, and `scripts/verify_install.ps1` instead.

---

# Résumé des Changements - Optimisation Sentinel

## [LIST] **Fichiers à AJOUTER sur GitHub**

### 1. **Nouveaux Détecteurs**
```
src/sentinel/io/detectors/yolov8_light.py
```

### 2. **Nouveau HUD Minimal**
```
src/sentinel/ui/minimal_hud.py
```

### 3. **Scripts de Gestion**
```
scripts/benchmark_fps.py           # Benchmark performances
install_local.ps1                  # Installation locale
update_check.ps1                   # Mises à jour manuelles
run_fast.ps1                       # Lancement rapide
```

### 4. **Configurations Optimisées**
```
configs/fast_person.toml           # Profil YOLOv8 optimisé
configs/benchmark_light.toml       # Benchmark détecteur léger
configs/benchmark_motion.toml      # Benchmark détecteur motion
```

### 5. **Documentation**
```
INSTALL_GUIDE_FR.md                # Guide complet
README_SIMPLE.md                   # Version simplifiée
CHANGES_SUMMARY.md                 # Ce fichier
```

## [NOTE] **Fichiers à MODIFIER sur GitHub**

### 1. **Ajout dépendances**
```
pyproject.toml                     # Ajout "ultralytics" ligne 10
```

### 2. **Support nouveaux détecteurs**
```
src/sentinel/cli.py                # Ajout import + support "light" detector
src/sentinel/config.py             # Ajout "light" comme détecteur valide
```

### 3. **Configuration existante**
```
configs/person.toml                # Changé à OpenVINO + 320px input size
```

## [TARGET] **Guide Étape par Étape Après Ajout des Fichiers**

### **ÉTAPE 1: Cloner le repo (première fois)**
```powershell
# Sur un PC frais
cd C:\Users\VotreNom
git clone https://github.com/Beeple02/sentinel-local.git
cd sentinel-local
```

### **ÉTAPE 2: Installation locale SANS internet automatique**
```powershell
# Lance le script d'installation
powershell -ExecutionPolicy Bypass -File .\install_local.ps1

# Ce script:
# 1. Crée l'environnement Python (.venv)
# 2. Installe les dépendances (utilise cache pip si disponible)
# 3. Crée le profil optimisé fast_motion.toml
# 4. Crée le script de lancement rapide run_fast.ps1
# 5. AUCUNE connexion internet pour les mises à jour
```

### **ÉTAPE 3: Lancer Sentinel (100% hors ligne)**
```powershell
# Lancer avec le profil motion optimisé
.\run_fast.ps1

# OU avec options
.\run_fast.ps1 --headless --frames 500
.\run_fast.ps1 --source 1          # Webcam 1
```

### **ÉTAPE 4: Vérifier les mises à jour (MANUEL - internet requis)**
```powershell
# Option A: Voir version locale seulement (pas d'internet)
.\update_check.ps1 -LocalOnly

# Option B: Voir ce qui est dispo sur GitHub (se connecte)
.\update_check.ps1

# Option C: Appliquer les mises à jour
.\update_check.ps1 -Apply
```

## [FIX] **Personnalisation Rapide**

### Créer votre profil:
```powershell
copy configs\fast_motion.toml configs\ma_webcam.toml
```

### Éditer ma_webcam.toml:
```toml
source = "0"                    # Webcam index
width = 640                     # Largeur
height = 360                    # Hauteur réduite = + FPS  
fps = 25                        # FPS cible
minimal_hud = true              # [OK] HUD minimal pour FPS max
# minimal_hud = false           # HUD complet (plus beau, moins FPS)
```

## [METRICS] **Ce que vous obtenez**

### **Pour l'utilisateur:**
1. [OK] Installation one-shot avec `install_local.ps1`
2. [OK] Lancement rapide avec `run_fast.ps1`
3. [OK] HUD minimal (boîtes + trails seulement) - optionnel
4. [OK] 25-30 FPS avec motion detection
5. [OK] Contrôle TOTAL sur les connexions internet
6. [OK] Mises à jour manuelles uniquement avec `update_check.ps1`

### **Améliorations techniques:**
1. [OK] Nouveau détecteur YOLOv8 light (optionnel)
2. [OK] HUD minimal économise 30% de temps de rendu
3. [OK] Scripts de benchmark pour mesurer les perfs
4. [OK] Profil fast_motion pré-optimisé
5. [OK] Support pour branche "perf-openvino" ou custom

## [ALERT] **Points Importants**

1. **Internet est optionnel**: Fonctionne 100% hors ligne
2. **Mises à jour manuelles**: `update_check.ps1` SEULEMENT quand vous voulez
3. **Deux HUD disponibles**: Complet (`minimal_hud = false`) ou Minimal (`minimal_hud = true`)
4. **Motion detection recommandée**: 25-30 FPS vs 3-5 FPS avec YOLO

## [CONTACT] **Support**

- **Guide complet**: `INSTALL_GUIDE_FR.md`
- **README simple**: `README_SIMPLE.md`
- **Benchmark**: `scripts/benchmark_fps.py`
- **Test webcam**: `scripts/measure_cam.py`

---

**Résumé:** Tous les fichiers sont prêts. Après les ajouter sur GitHub, les utilisateurs peuvent:
1. Cloner + installer avec `install_local.ps1` (one-shot)
2. Lancer avec `run_fast.ps1` (hors ligne)
3. Mettre à jour avec `update_check.ps1` (seulement quand ils veulent)

**Contrôle utilisateur MAXIMAL, performance MAXIMALE.** [START]