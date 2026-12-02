# [TARGET] BENCHMARKS SENTINEL - Guide Complet

Guide pour lancer des benchmarks serieux qui evaluent reellement les capacites des modeles.

## [START] DEMARAGE RAPIDE

### 1. Installer et tester l'environnement
```powershell
# Installation complete
.\install_local.ps1

# Test rapide du systeme
.\benchmarks\quick_test.ps1
```

### 2. Preparer les donnees de test
```powershell
# Option A: Telecharger videos de test publiques
.\scripts\download_test_videos.ps1

# Option B: Utiliser tes videos Ostrich
# - Place tes videos dans .\videos\
# - Place le ground truth v2 dans .\datasets\ground_truth_v2\
```

### 3. Lancer les benchmarks complets
```powershell
# Benchmark complet (Fast + Slow)
.\benchmarks\run_benchmarks.ps1 -Scenario all

# Seulement Fast Benchmark (2-3 min)
.\benchmarks\run_benchmarks.ps1 -FastOnly -VideoPath ".\videos\simple_walking.mp4"

# Seulement Slow Benchmark (15-30 min)
.\benchmarks\run_benchmarks.ps1 -SlowOnly -Scenario complex
```

## [METRICS] ARCHITECTURE DES BENCHMARKS

J'ai developpe un systeme complet de benchmark avec deux niveaux:

### [TEST] **Fast Benchmark** (`fast_benchmark.py`)
- **Duree**: 60 secondes par defaut
- **Objectif**: Evaluation rapide des 3 modeles
- **Metriques**: FPS, latence, precision, rappel, F1-score
- **Temps**: 2-3 minutes par test

### [SLOW] **Slow/Comprehensive Benchmark** (`slow_benchmark.py`)
- **Duree**: 5 minutes par scenario
- **Objectif**: Analyse exhaustive avec 5 scenarios realistes
- **Metriques avancees**: 
  - AP@0.5 (Average Precision)
  - Distribution latence (5-95 percentile)
  - Stabilite tracking
  - Utilisation CPU/memoire
  - Analyse faux positifs/negatifs
- **Temps**: 15-30 minutes pour serie complete

## [TARGET] SCENARIOS REALISTES IMPLEMENTES

| Scenario | Difficulte | Evaluation |
|----------|------------|------------|
| **Simple Walking** | Facile | Personne seule, fond uniforme |
| **Multiple Persons** | Moyenne | Interactions, occlusions partielles |
| **Low Light** | Difficile | Faible eclairage, bruit, ombres |
| **Dynamic Background** | Difficile | Arbres/feuilles en mouvement |
| **Occlusion Test** | Difficile | Occlusions totales et reapparitions |

Chaque scenario genere:
- Metriques detaillees par modele
- Rapports comparatifs
- Recommandations specifiques

## [CHART] METRIQUES D'EVALUATION SERIEUSES

### Performance Temporelle
前景 - **FPS moyen** avec distribution (5-95 percentile)
前景 - **Latence par frame** (moyenne, std, pire cas)
前景 - **Jitter** (variation de latence)

### Qualite de Detection
前景 - **Precision/Recall/F1-Score** avec ground truth
前景 - **AP@0.5** (Average Precision a IoU 0.5)
前景 - **Stabilite tracking** (variation detections frame)

### Utilisation Ressources
前景 - **CPU (%** moyenne et pic)
前景 - **Memoire (MB** moyenne et pic)

## [WINNER] CRITERES DE SUCCES OBJECTIFS

Pour qu'un modele soit considere "bon", il doit atteindre:

### Niveau Production
- **≥ 15 FPS** (temps reel fluide)
- **≥ 0.8 F1-Score** (bonne precision globale)
- **≤ 70% CPU** (efficacite ressources)

### Niveau Acceptable
- **≥ 10 FPS** (utilisable en temps reel)
- **≥ 0.7 F1-Score** (precision correcte)
- **≤ 80% CPU**

### Niveau Baseline
- **≥ 5 FPS** (minimum fonctionnel)
- **≥ 0.6 F1-Score** (detection basique)
- **≤ 90% CPU**

## [FOLDER] STRUCTURE DES RESULTATS

```
benchmark_results/
├── benchmark_fast_20261201_143022.csv     # Donnees agregees
├── benchmark_fast_20261201_143022.json    # Donnees completes JSON
├── benchmark_fast_20261201_143022.md      # Rapport lisible
├── benchmark_comprehensive_...json        # Resultats complets
├── benchmark_summary_...csv               # Tableau recapitulatif
└── benchmark_report_...md                 # Rapport executif
```

**Le rapport executif inclut:**
- Classement general des modeles
- Analyse par scenario
- Recommandations par use case
- Conclusion avec modele recommande

## 🛠️ UTILISATION AVANCEE

### Via Python Module
```powershell
# Lancer fast benchmark avec video specifique
.\.venv\Scripts\python.exe -m benchmarks fast --video ".\videos\ostrich_walking.mp4" --duration 120

# Lancer slow benchmark complet
.\.venv\Scripts\python.exe -m benchmarks slow --videos-dir ".\videos" --scenario all

# Analyser resultats existants
.\.venv\Scripts\python.exe -m benchmarks analyze --results-dir ".\benchmark_results" --format report
```

### Via Script PowerShell (recommande)
```powershell
# Benchmark complet avec ground truth Ostrich v2
.\benchmarks\run_benchmarks.ps1 `
    -VideoPath ".\videos\ostrich_test.mp4" `
    -Scenario all `
    -FastDuration 90 `
    -SlowDuration 300

# Personnaliser modeles testes
.\.venv\Scripts\python.exe -m benchmarks fast `
    --video ".\videos\your_video.mp4" `
    --models motion hybrid  # Seulement motion et hybrid
```

## [TOOL] CONFIGURATION PERSONNALISEE

### Variables d'environnement
```powershell
# Cibler FPS specifique
$env:SENTINEL_TARGET_FPS = "20"

# Activer logs detailles
$env:SENTINEL_BENCHMARK_DEBUG = "1"

# Chemin ground truth personnalise
$env:SENTINEL_GROUND_TRUTH_DIR = ".\datasets\ground_truth_v2"
```

### Fichiers de configuration existants
- `configs/benchmark_light.toml` - Configuration baseline YOLO
- `configs/benchmark_motion.toml` - Configuration motion detection
- `configs/hybrid_person.toml` - Configuration hybride optimisee

## [NOTE] EXEMPLE DE SORTIE ATTENDUE

```
[START] BENCHMARK COMPLET TERMINE!
[METRICS] 15 tests effectues avec succes

[WINNER] CLASSEMENT GENERAL:
| Modele  | Score | FPS Moyen | F1 Moyen | Recommandation |
|---------|-------|-----------|----------|----------------|
| hybrid  | 0.87  | 18.2      | 0.83     | [WINNER] MEILLEUR    |
| yolo    | 0.79  | 12.5      | 0.84     | [OK] TRES BON    |
| motion  | 0.62  | 45.3      | 0.75     | [WARN] ACCEPTABLE  |

[TARGET] RECOMMANDATIONS:
• Surveillance temps reel: hybrid (18 FPS, F1 0.83)
• Precision maximale: yolo (F1 0.84, plus lent)
• Performance brute: motion (45 FPS, moins precis)
```

## [TARGET] POUR TON CAS (Ostrich Ground Truth v2)

### Etape 1: Preparer les donnees
```powershell
# 1. Extraire resultats Ostrich v2 de Colab
# 2. Placer videos dans .\videos\
# 3. Placer JSON ground truth dans .\datasets\ground_truth_v2\
```

### Etape 2: Lancer evaluation serieuse
```powershell
# Evaluation complete avec ground truth v2
.\benchmarks\run_benchmarks.ps1 -Scenario all -SlowDuration 300

# Ou script par script
.\.venv\Scripts\python.exe -m benchmarks slow `
    --videos-dir ".\videos" `
    --scenario all `
    --duration 300 `
    --output-dir ".\benchmark_results_ostrich_v2"
```

### Etape 3: Analyser resultats
```powershell
# Generer rapport executif
.\.venv\Scripts\python.exe -m benchmarks analyze `
    --results-dir ".\benchmark_results_ostrich_v2" `
    --format report > evaluation_finale.md
```

## [FIND] DEPANNAGE

### Problemes courants
```powershell
# 1. Python non trouve
[ERROR] Solution: .\install_local.ps1

# 2. Videos manquantes
[ERROR] Solution: .\scripts\download_test_videos.ps1 -OstrichOnly

# 3. Memory error
[ERROR] Solution: Reduire --duration ou buffer size

# 4. Import errors
[ERROR] Solution: .\benchmarks\quick_test.ps1 pour diagnostiquer
```

### Logs detailles
```powershell
$env:SENTINEL_BENCHMARK_DEBUG = "1"
.\benchmarks\run_benchmarks.ps1 2>&1 | Tee-Object benchmark_complet.log
```

## [DOCS] RESSOURCES

- `./benchmarks/README.md` - Documentation detaillee
- `./benchmarks/test_benchmark.py` - Tests unitaires
- `./benchmarks/quick_test.ps1` - Test rapide systeme
- `./scripts/download_test_videos.ps1` - Telechargement donnees
- `./configs/` - Configurations benchmark

## [FINISH] PROCHAINES ETAPES APRES BENCHMARK

1. **[METRICS] Analyser resultats**: Comparer FPS vs F1-Score
2. **[CONFIG] Optimiser modeles**: Ajuster parametres dans `configs/`
3. **[TOOL] Ameliorer detecteurs**: Base sur analyse faux positifs
4. **🏭 Deployer meilleur modele**: Configuration production

---

## [TARGET] COMMANDES FINALES POUR TOI

```powershell
# 1. Tester le systeme
.\benchmarks\quick_test.ps1

# 2. Lancer benchmark complet (attends-toi a 20-30 min)
.\benchmarks\run_benchmarks.ps1 -Scenario all

# 3. Analyser resultats
.\.venv\Scripts\python.exe -m benchmarks analyze `
    --results-dir ".\benchmark_results" `
    --format report
```

**Ce benchmark serieux te donnera une evaluation objective et complete des capacites reelles de tes modeles Sentinel!** [OK]

---

*Systeme de benchmark v1.0 - Developpe pour des evaluations objectives et reproductibles*