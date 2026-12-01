# 🧪 BENCHMARKS SENTINEL

Benchmarks complets pour évaluer les performances des détecteurs Sentinel.

## 🚀 LANCEMENT RAPIDE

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

## 📊 ARCHITECTURE DES BENCHMARKS

### Fast Benchmark (`fast_benchmark.py`)
- **Durée**: 60 secondes par défaut
- **Modèles évalués**: Motion, YOLO, Hybrid
- **Métriques clés**: FPS, latence, précision, rappel, F1-score
- **Sortie**: CSV, JSON, rapport Markdown

### Slow/Comprehensive Benchmark (`slow_benchmark.py`)
- **Durée**: 5 minutes par scénario
- **Scénarios**: Simple, multiple personnes, faible lumière, fond dynamique, occlusions
- **Métriques avancées**: AP@0.5, distribution latence, stabilité tracking, utilisation CPU/mémoire
- **Sortie**: Rapport exécutif détaillé avec recommandations

## 🎯 SCÉNARIOS DE TEST

| Scénario | Difficulté | Caractéristiques |
|----------|------------|------------------|
| `simple_walking` | Facile | Personne seule, fond uniforme, bon éclairage |
| `multiple_persons` | Moyenne | Plusieurs personnes, interactions, occlusions partielles |
| `low_light` | Difficile | Lumière faible, bruit, ombres |
| `dynamic_background` | Difficile | Fond en mouvement (arbres, drapeaux) |
| `occlusion_test` | Difficile | Occlusions totales/partielles, réapparitions |

## 📈 MÉTRIQUES ÉVALUÉES

### Performance
- **FPS moyen** et distribution (5-95 percentile)
- **Latence** par frame (moyenne, std, 95th percentile)
- **Jitter** (variation de latence)

### Précision Détection
- **Précision (Precision)** = TP / (TP + FP)
- **Rappel (Recall)** = TP / (TP + FN)
- **F1-Score** = 2 × (Precision × Recall) / (Precision + Recall)
- **AP@0.5** (Average Precision à IoU 0.5)

### Qualité Détection
- **Stabilité** (variation nombre détections/frame)
- **Confiance moyenne** des détections
- **Taille moyenne** des bounding boxes

### Ressources Système
- **Utilisation CPU** (%) moyenne et pic
- **Utilisation mémoire** (MB) moyenne et pic

## 📁 STRUCTURE DES RÉSULTATS

```
benchmark_results/
├── benchmark_fast_20261201_143022.csv     # Données agrégées
├── benchmark_fast_20261201_143022.json    # Données complètes
├── benchmark_fast_20261201_143022.md      # Rapport lisible
└── logs/                                  # Logs détaillés (optionnel)
```

## 🛠️ UTILISATION AVANCÉE

### Via Python Module
```python
# Fast benchmark
python -m benchmarks fast --video ./videos/test.mp4 --duration 120

# Slow benchmark
python -m benchmarks slow --videos-dir ./videos --scenario complex

# Analyser résultats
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

# Durée personnalisée
.\benchmarks\run_benchmarks.ps1 -FastDuration 30 -SlowDuration 180
```

### Télécharger vidéos de test
```powershell
.\scripts\download_test_videos.ps1
.\scripts\download_test_videos.ps1 -OstrichOnly
```

## 🔧 CONFIGURATION

### Variables d'environnement
```powershell
# Cibler FPS spécifique
$env:SENTINEL_TARGET_FPS = "15"

# Activer logs détaillés
$env:SENTINEL_BENCHMARK_DEBUG = "1"

# Dossier ground truth personnalisé
$env:SENTINEL_GROUND_TRUTH_DIR = ".\datasets\ground_truth_v2"
```

### Fichiers de configuration
- `configs/benchmark_light.toml` - Configuration baseline
- `configs/benchmark_motion.toml` - Configuration motion detection
- `configs/hybrid_person.toml` - Configuration hybride

## 🎯 CRITÈRES DE SUCCÈS

| Modèle | FPS Minimum | F1-Score Minimum | CPU Max |
|--------|-------------|------------------|---------|
| **Production** | ≥ 15 FPS | ≥ 0.8 | ≤ 70% |
| **Acceptable** | ≥ 10 FPS | ≥ 0.7 | ≤ 80% |
| **Baseline** | ≥ 5 FPS | ≥ 0.6 | ≤ 90% |

## 📝 EXEMPLE DE RAPPORT

```markdown
# RAPPORT BENCHMARK FAST - Sentinel

## 🏆 RÉSUMÉ DES PERFORMANCES

| Modèle | FPS | Latence | Précision | Rappel | F1 |
|--------|-----|---------|-----------|--------|----|
| hybrid | 18.2 | 55ms | 0.85 | 0.82 | 0.83 |
| yolo | 12.5 | 80ms | 0.88 | 0.80 | 0.84 |
| motion | 45.3 | 22ms | 0.65 | 0.90 | 0.75 |

## 🎯 RECOMMANDATIONS

1. **Pour surveillance temps réel**: hybrid (18 FPS, F1 0.83)
2. **Pour précision maximale**: yolo (F1 0.84, plus lent)
3. **Pour performance brute**: motion (45 FPS, moins précis)
```

## 🔍 DÉPANNAGE

### Problèmes courants
```powershell
# 1. Environnement non installé
❌ Solution: .\install_local.ps1

# 2. Vidéos manquantes
❌ Solution: .\scripts\download_test_videos.ps1

# 3. Modèles YOLO manquants
❌ Solution: Télécharge automatiquement `yolov8n.pt`

# 4. Problèmes mémoire
❌ Solution: Réduire --duration ou --video-buffer-size
```

### Logs détaillés
```powershell
$env:SENTINEL_BENCHMARK_DEBUG = "1"
.\benchmarks\run_benchmarks.ps1 2>&1 | Tee-Object benchmark.log
```

## 📚 RESSOURCES

- [Documentation Sentinel](../README.md)
- [Guide d'installation](../INSTALL_GUIDE_FR.md)
- [Dépannage](../TROUBLESHOOTING_GUIDE.md)

---

*Benchmark Suite v1.0 - Optimisée pour évaluation objective des capacités des modèles de détection*