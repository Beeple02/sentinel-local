# [TEST] BENCHMARKS SENTINEL

Benchmarks complets pour evaluer les performances des detecteurs Sentinel.

## [START] LANCEMENT RAPIDE

### 1. Installer Sentinel
```powershell
# Dans le dossier sentinel-local
.\install_local.ps1
```

### 2. Fast Benchmark (2-3 minutes)
```powershell
.\benchmarks\run_benchmarks.ps1 -VideoPath ".\videos\simple_walking.mp4"
```

### 3. Slow Benchmark (15-30 minutes)
```powershell
.\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario all
```

## [METRICS] ARCHITECTURE DES BENCHMARKS

### Fast Benchmark (`fast_benchmark.py`)
- **Duree**: 60 secondes par defaut
- **Modeles evalues**: Motion, YOLO, Hybrid
- **Metriques cles**: FPS, latence, precision, rappel, F1-score
- **Sortie**: CSV, JSON, rapport Markdown

#### Ground truth Ostrich v2
Le benchmark charge automatiquement `datasets/ground_truth_v2/ostrich_v2_gt_<video>.json`.
Le format supporte est `{"frames": {"frame_000208": [{"bbox": [x, y, w, h]}, ...]}}`.
Les anciens formats (liste de frames ou index de frame en cle) restent acceptes.
Par defaut, un true positive exige un IoU >= 0.5; les colonnes TP/FP/FN et le
nombre de frames GT evaluees sont ecrits dans le CSV et le JSON.

```powershell
# Ground truth detecte automatiquement
.\.venv\Scripts\python.exe -m benchmarks.fast_benchmark `
    --video ".\videos\BDCdroneE1.mp4" --duration 10 --models motion,yolo,hybrid

# Ground truth explicite et seuil IoU personnalise
.\.venv\Scripts\python.exe -m benchmarks.fast_benchmark `
    --video ".\videos\BDCdroneE1.mp4" --gt ".\datasets\ground_truth_v2\ostrich_v2_gt_BDCdroneE1.json" `
    --iou-threshold 0.3
```

### Slow/Comprehensive Benchmark (`slow_benchmark.py`)
- **Duree**: 5 minutes par scenario
- **Scenarios**: Simple, multiple personnes, faible lumiere, fond dynamique, occlusions
- **Metriques avancees**: AP@0.5, distribution latence, stabilite tracking, utilisation CPU/memoire
- **Sortie**: Rapport executif detaille avec recommandations

## [TARGET] SCENARIOS DE TEST

| Scenario | Difficulte | Caracteristiques |
|----------|------------|------------------|
| `simple_walking` | Facile | Personne seule, fond uniforme, bon eclairage |
| `multiple_persons` | Moyenne | Plusieurs personnes, interactions, occlusions partielles |
| `low_light` | Difficile | Lumiere faible, bruit, ombres |
| `dynamic_background` | Difficile | Fond en mouvement (arbres, drapeaux) |
| `occlusion_test` | Difficile | Occlusions totales/partielles, reapparitions |

## [CHART] METRIQUES EVALUEES

### Performance
- **FPS moyen** et distribution (5-95 percentile)
- **Latence** par frame (moyenne, std, 95th percentile)
- **Jitter** (variation de latence)

### Precision Detection
- **Precision (Precision)** = TP / (TP + FP)
- **Rappel (Recall)** = TP / (TP + FN)
- **F1-Score** = 2 × (Precision × Recall) / (Precision + Recall)
- **AP@0.5** (Average Precision a IoU 0.5)

### Qualite Detection
- **Stabilite** (variation nombre detections/frame)
- **Confiance moyenne** des detections
- **Taille moyenne** des bounding boxes

### Ressources Systeme
- **Utilisation CPU** (%) moyenne et pic
- **Utilisation memoire** (MB) moyenne et pic

## [FOLDER] STRUCTURE DES RESULTATS

```
benchmark_results/
+-- benchmark_fast_20261201_143022.csv     # Donnees agregees
+-- benchmark_fast_20261201_143022.json    # Donnees completes
+-- benchmark_fast_20261201_143022.md      # Rapport lisible
+-- logs/                                  # Logs detailles (optionnel)
```

## [TOOL] UTILISATION AVANCEE

### Via Python Module
```python
# Fast benchmark
python -m benchmarks fast --video ./videos/test.mp4 --duration 120

# Slow benchmark
python -m benchmarks slow --videos-dir ./videos --scenario complex

# Analyser resultats
python -m benchmarks analyze --results-dir ./benchmark_results
```

### Via Script PowerShell
```powershell
# Benchmark complet
.\benchmarks\run_benchmarks.ps1 -VideoPath ".\videos\simple_walking.mp4"

# Fast benchmark seulement
.\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath ".\videos\test.mp4"

# Slow benchmark seulement
.\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario simple

# Duree personnalisee
.\benchmarks\run_benchmarks.ps1 -FastDuration 30 -SlowDuration 180
```

### Telecharger videos de test
```powershell
.\scripts\download_test_videos.ps1
.\scripts\download_test_videos.ps1 -OstrichOnly
```

## [TOOL] CONFIGURATION

### Variables d'environnement
```powershell
# Cibler FPS specifique
$env:SENTINEL_TARGET_FPS = "15"

# Activer logs detailles
$env:SENTINEL_BENCHMARK_DEBUG = "1"

# Dossier ground truth personnalise
$env:SENTINEL_GROUND_TRUTH_DIR = ".\datasets\ground_truth_v2"
```

### Fichiers de configuration
- `configs/benchmark_light.toml` - Configuration baseline
- `configs/benchmark_motion.toml` - Configuration motion detection
- `configs/hybrid_person.toml` - Configuration hybride

## [TARGET] CRITERES DE SUCCES

| Modele | FPS Minimum | F1-Score Minimum | CPU Max |
|--------|-------------|------------------|---------|
| **Production** | >= 15 FPS | >= 0.8 | <= 70% |
| **Acceptable** | >= 10 FPS | >= 0.7 | <= 80% |
| **Baseline** | >= 5 FPS | >= 0.6 | <= 90% |

## [NOTE] EXEMPLE DE RAPPORT

```markdown
# RAPPORT BENCHMARK FAST - Sentinel

## [WINNER] RESUME DES PERFORMANCES

| Modele | FPS | Latence | Precision | Rappel | F1 |
|--------|-----|---------|-----------|--------|----|
| hybrid | 18.2 | 55ms | 0.85 | 0.82 | 0.83 |
| yolo | 12.5 | 80ms | 0.88 | 0.80 | 0.84 |
| motion | 45.3 | 22ms | 0.65 | 0.90 | 0.75 |

## [TARGET] RECOMMANDATIONS

1. **Pour surveillance temps reel**: hybrid (18 FPS, F1 0.83)
2. **Pour precision maximale**: yolo (F1 0.84, plus lent)
3. **Pour performance brute**: motion (45 FPS, moins precis)
```

## [FIND] DEPANNAGE

### Problemes courants
```powershell
# 1. Environnement non installe
[ERROR] Solution: .\install_local.ps1

# 2. Videos manquantes
[ERROR] Solution: .\scripts\download_test_videos.ps1

# 3. Modeles YOLO manquants
[ERROR] Solution: Telecharge automatiquement `yolov8n.pt`

# 4. Problemes memoire
[ERROR] Solution: Reduire --duration ou --video-buffer-size
```

### Logs detailles
```powershell
$env:SENTINEL_BENCHMARK_DEBUG = "1"
.\benchmarks\run_benchmarks.ps1 2>&1 | Tee-Object benchmark.log
```

## [DOCS] RESSOURCES

- [Documentation Sentinel](../README.md)
- [Guide d'installation](../INSTALL_GUIDE_FR.md)
- [Depannage](../TROUBLESHOOTING_GUIDE.md)

---

*Benchmark Suite v1.0 - Optimisee pour evaluation objective des capacites des modeles de detection*