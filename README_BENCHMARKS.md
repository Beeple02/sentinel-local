# 🎯 BENCHMARKS SENTINEL - Guide Complet

Guide pour lancer des benchmarks sérieux qui évaluent réellement les capacités des modèles.

## 🚀 DÉMARAGE RAPIDE

### 1. Installer et tester l'environnement
```powershell
# Installation complète
.\install_local.ps1

# Test rapide du système
.\benchmarks\quick_test.ps1
```

### 2. Préparer les données de test
```powershell
# Option A: Télécharger vidéos de test publiques
.\scripts\download_test_videos.ps1

# Option B: Utiliser tes vidéos Ostrich
# - Place tes vidéos dans .\videos\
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

## 📊 ARCHITECTURE DES BENCHMARKS

J'ai développé un système complet de benchmark avec deux niveaux:

### 🧪 **Fast Benchmark** (`fast_benchmark.py`)
- **Durée**: 60 secondes par défaut
- **Objectif**: Évaluation rapide des 3 modèles
- **Métriques**: FPS, latence, précision, rappel, F1-score
- **Temps**: 2-3 minutes par test

### 🐌 **Slow/Comprehensive Benchmark** (`slow_benchmark.py`)
- **Durée**: 5 minutes par scénario
- **Objectif**: Analyse exhaustive avec 5 scénarios réalistes
- **Métriques avancées**: 
  - AP@0.5 (Average Precision)
  - Distribution latence (5-95 percentile)
  - Stabilité tracking
  - Utilisation CPU/mémoire
  - Analyse faux positifs/négatifs
- **Temps**: 15-30 minutes pour série complète

## 🎯 SCÉNARIOS RÉALISTES IMPLÉMENTÉS

| Scénario | Difficulté | Évaluation |
|----------|------------|------------|
| **Simple Walking** | Facile | Personne seule, fond uniforme |
| **Multiple Persons** | Moyenne | Interactions, occlusions partielles |
| **Low Light** | Difficile | Faible éclairage, bruit, ombres |
| **Dynamic Background** | Difficile | Arbres/feuilles en mouvement |
| **Occlusion Test** | Difficile | Occlusions totales et réapparitions |

Chaque scénario génère:
- Métriques détaillées par modèle
- Rapports comparatifs
- Recommandations spécifiques

## 📈 MÉTRIQUES D'ÉVALUATION SÉRIEUSES

### Performance Temporelle
前景 - **FPS moyen** avec distribution (5-95 percentile)
前景 - **Latence par frame** (moyenne, std, pire cas)
前景 - **Jitter** (variation de latence)

### Qualité de Détection
前景 - **Précision/Recall/F1-Score** avec ground truth
前景 - **AP@0.5** (Average Precision à IoU 0.5)
前景 - **Stabilité tracking** (variation détections frame)

### Utilisation Ressources
前景 - **CPU (%** moyenne et pic)
前景 - **Mémoire (MB** moyenne et pic)

## 🏆 CRITÈRES DE SUCCÈS OBJECTIFS

Pour qu'un modèle soit considéré "bon", il doit atteindre:

### Niveau Production
- **≥ 15 FPS** (temps réel fluide)
- **≥ 0.8 F1-Score** (bonne précision globale)
- **≤ 70% CPU** (efficacité ressources)

### Niveau Acceptable
- **≥ 10 FPS** (utilisable en temps réel)
- **≥ 0.7 F1-Score** (précision correcte)
- **≤ 80% CPU**

### Niveau Baseline
- **≥ 5 FPS** (minimum fonctionnel)
- **≥ 0.6 F1-Score** (détection basique)
- **≤ 90% CPU**

## 📁 STRUCTURE DES RÉSULTATS

```
benchmark_results/
├── benchmark_fast_20261201_143022.csv     # Données agrégées
├── benchmark_fast_20261201_143022.json    # Données complètes JSON
├── benchmark_fast_20261201_143022.md      # Rapport lisible
├── benchmark_comprehensive_...json        # Résultats complets
├── benchmark_summary_...csv               # Tableau récapitulatif
└── benchmark_report_...md                 # Rapport exécutif
```

**Le rapport exécutif inclut:**
- Classement général des modèles
- Analyse par scénario
- Recommandations par use case
- Conclusion avec modèle recommandé

## 🛠️ UTILISATION AVANCÉE

### Via Python Module
```powershell
# Lancer fast benchmark avec vidéo spécifique
.\.venv\Scripts\python.exe -m benchmarks fast --video ".\videos\ostrich_walking.mp4" --duration 120

# Lancer slow benchmark complet
.\.venv\Scripts\python.exe -m benchmarks slow --videos-dir ".\videos" --scenario all

# Analyser résultats existants
.\.venv\Scripts\python.exe -m benchmarks analyze --results-dir ".\benchmark_results" --format report
```

### Via Script PowerShell (recommandé)
```powershell
# Benchmark complet avec ground truth Ostrich v2
.\benchmarks\run_benchmarks.ps1 `
    -VideoPath ".\videos\ostrich_test.mp4" `
    -Scenario all `
    -FastDuration 90 `
    -SlowDuration 300

# Personnaliser modèles testés
.\.venv\Scripts\python.exe -m benchmarks fast `
    --video ".\videos\your_video.mp4" `
    --models motion hybrid  # Seulement motion et hybrid
```

## 🔧 CONFIGURATION PERSONNALISÉE

### Variables d'environnement
```powershell
# Cibler FPS spécifique
$env:SENTINEL_TARGET_FPS = "20"

# Activer logs détaillés
$env:SENTINEL_BENCHMARK_DEBUG = "1"

# Chemin ground truth personnalisé
$env:SENTINEL_GROUND_TRUTH_DIR = ".\datasets\ground_truth_v2"
```

### Fichiers de configuration existants
- `configs/benchmark_light.toml` - Configuration baseline YOLO
- `configs/benchmark_motion.toml` - Configuration motion detection
- `configs/hybrid_person.toml` - Configuration hybride optimisée

## 📝 EXEMPLE DE SORTIE ATTENDUE

```
🚀 BENCHMARK COMPLET TERMINÉ!
📊 15 tests effectués avec succès

🏆 CLASSEMENT GÉNÉRAL:
| Modèle  | Score | FPS Moyen | F1 Moyen | Recommandation |
|---------|-------|-----------|----------|----------------|
| hybrid  | 0.87  | 18.2      | 0.83     | 🏆 MEILLEUR    |
| yolo    | 0.79  | 12.5      | 0.84     | ✅ TRÈS BON    |
| motion  | 0.62  | 45.3      | 0.75     | ⚠️ ACCEPTABLE  |

🎯 RECOMMANDATIONS:
• Surveillance temps réel: hybrid (18 FPS, F1 0.83)
• Précision maximale: yolo (F1 0.84, plus lent)
• Performance brute: motion (45 FPS, moins précis)
```

## 🎯 POUR TON CAS (Ostrich Ground Truth v2)

### Étape 1: Préparer les données
```powershell
# 1. Extraire résultats Ostrich v2 de Colab
# 2. Placer vidéos dans .\videos\
# 3. Placer JSON ground truth dans .\datasets\ground_truth_v2\
```

### Étape 2: Lancer évaluation sérieuse
```powershell
# Évaluation complète avec ground truth v2
.\benchmarks\run_benchmarks.ps1 -Scenario all -SlowDuration 300

# Ou script par script
.\.venv\Scripts\python.exe -m benchmarks slow `
    --videos-dir ".\videos" `
    --scenario all `
    --duration 300 `
    --output-dir ".\benchmark_results_ostrich_v2"
```

### Étape 3: Analyser résultats
```powershell
# Générer rapport exécutif
.\.venv\Scripts\python.exe -m benchmarks analyze `
    --results-dir ".\benchmark_results_ostrich_v2" `
    --format report > evaluation_finale.md
```

## 🔍 DÉPANNAGE

### Problèmes courants
```powershell
# 1. Python non trouvé
❌ Solution: .\install_local.ps1

# 2. Vidéos manquantes
❌ Solution: .\scripts\download_test_videos.ps1 -OstrichOnly

# 3. Memory error
❌ Solution: Réduire --duration ou buffer size

# 4. Import errors
❌ Solution: .\benchmarks\quick_test.ps1 pour diagnostiquer
```

### Logs détaillés
```powershell
$env:SENTINEL_BENCHMARK_DEBUG = "1"
.\benchmarks\run_benchmarks.ps1 2>&1 | Tee-Object benchmark_complet.log
```

## 📚 RESSOURCES

- `./benchmarks/README.md` - Documentation détaillée
- `./benchmarks/test_benchmark.py` - Tests unitaires
- `./benchmarks/quick_test.ps1` - Test rapide système
- `./scripts/download_test_videos.ps1` - Téléchargement données
- `./configs/` - Configurations benchmark

## 🏁 PROCHAINES ÉTAPES APRÈS BENCHMARK

1. **📊 Analyser résultats**: Comparer FPS vs F1-Score
2. **⚙️ Optimiser modèles**: Ajuster paramètres dans `configs/`
3. **🔧 Améliorer détecteurs**: Basé sur analyse faux positifs
4. **🏭 Déployer meilleur modèle**: Configuration production

---

## 🎯 COMMANDES FINALES POUR TOI

```powershell
# 1. Tester le système
.\benchmarks\quick_test.ps1

# 2. Lancer benchmark complet (attends-toi à 20-30 min)
.\benchmarks\run_benchmarks.ps1 -Scenario all

# 3. Analyser résultats
.\.venv\Scripts\python.exe -m benchmarks analyze `
    --results-dir ".\benchmark_results" `
    --format report
```

**Ce benchmark sérieux te donnera une évaluation objective et complète des capacités réelles de tes modèles Sentinel!** ✅

---

*Système de benchmark v1.0 - Développé pour des évaluations objectives et reproductibles*