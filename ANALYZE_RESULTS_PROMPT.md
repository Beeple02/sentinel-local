> **LEGACY DOCUMENT (2026-12-04).** This file predates the B1-B7 cleanup.
> It is kept for history and may contain obsolete or destructive commands.
> Do not follow it. Use `README.md`, `docs/hand-off.md`,
> `README_BENCHMARKS.md`, and `scripts/verify_install.ps1` instead.

---

# [METRICS] PROMPT: Analyser les résultats du benchmark et créer des graphiques

## [TARGET] OBJECTIF
Prends les résultats CSV/JSON générés par le benchmark Sentinel et produit des **graphiques professionnels** et une **analyse détaillée**.

## [FOLDER] FICHIERS D'ENTRÉE (après exécution du benchmark)
Tu auras des fichiers comme :
```
benchmark_results/
+-- benchmark_fast_20261202_143022.csv     # Données tabulées
+-- benchmark_fast_20261202_143022.json    # Données complètes
+-- benchmark_fast_20261202_143022.md      # Rapport lisible
+-- benchmark_results_ostrich_v2/          # Résultats sur tes vidéos Ostrich
```

## [CHART] ANALYSES À PRODUIRE

### 1. Graphiques de performance
```python
# 1. Bar chart: FPS moyen par modèle
# 2. Line chart: FPS au cours du temps (si données disponibles)
# 3. Scatter plot: FPS vs F1-Score (compromis performance/précision)
# 4. Heatmap: Performance par type de vidéo (drone vs personne)
# 5. Radar chart: Métriques multiples par modèle
```

### 2. Graphiques de précision
```python
# 1. Bar chart: Precision/Recall/F1 par modèle
# 2. Confusion matrix: TP/FP/FN par modèle (si données détaillées)
# 3. PR curve: Courbe Precision-Recall
# 4. ROC curve: Si données de confiance disponibles
```

### 3. Graphiques ressources
```python
# 1. Stacked bar: CPU usage par modèle
# 2. Line chart: CPU/ mémoire au cours du temps
# 3. Box plot: Distribution latence par modèle
```

## [TOOL] OUTILS À UTILISER
- **Matplotlib** ou **Seaborn** pour graphiques
- **Pandas** pour analyse données
- **Plotly** pour graphiques interactifs (optionnel)

## [METRICS] SORTIES ATTENDUES

### 1. **Dashboard HTML** avec :
- Graphiques interactifs
- Tableaux récapitulatifs
- Filtres par modèle/vidéo

### 2. **Rapport PDF/PNG** avec :
- 6-8 graphiques clés
- Analyse textuelle
- Recommandations

### 3. **Fichiers images** séparés :
- `fps_comparison.png`
- `precision_recall_chart.png`
- `latency_distribution.png`
- `cpu_usage_heatmap.png`

## [SEARCH] ANALYSES SPÉCIFIQUES POUR TES DONNÉES OSTRICH

### A. Comparaison drone vs personne
```python
# Séparer vidéos BDCdroneE* (drone) et CRSbdcE* (personne)
# Analyse: Les modèles performant-ils différemment selon le type?
```

### B. Évolution difficulté
```python
# Les vidéos BDCdroneE1 à E7 ont des difficultés croissantes
# Tracer: Performance vs numéro de vidéo (E1 à E7)
```

### C. Comparaison avec ground truth Ostrich v2
```python
# Analyser l'écart entre détections Sentinel et annotations Ostrich
# Calculer: AP@0.5, mAP, etc.
```

## [DESIGN] STYLE DES GRAPHIQUES
- Palette: `viridis` ou `plasma` pour heatmaps
- Thème: `seaborn-darkgrid` ou `ggplot`
- Taille: 12x8 pouces minimum pour lisibilité
- Labels: Français de préférence
- Légendes: Positionnées pour éviter chevauchement

## [NOTE] EXEMPLE DE CODE DE BASE
```python
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Charger données
df = pd.read_csv("benchmark_results/benchmark_fast_*.csv")

# Graphique 1: FPS par modèle
plt.figure(figsize=(12, 6))
sns.barplot(data=df, x='model', y='avg_fps', hue='video')
plt.title('FPS moyen par modèle et vidéo')
plt.xlabel('Modèle')
plt.ylabel('FPS moyen')
plt.legend(title='Vidéo', bbox_to_anchor=(1.05, 1))
plt.tight_layout()
plt.savefig('fps_comparison.png', dpi=300, bbox_inches='tight')
```

## [TARGET] COMMANDES POUR DÉMARRER L'ANALYSE
```bash
# 1. Installer dépendances si nécessaire
pip install pandas matplotlib seaborn plotly jupyter

# 2. Explorer les données
python -c "
import pandas as pd
import glob
files = glob.glob('benchmark_results/*.csv')
print('Fichiers CSV trouvés:', files)
for f in files:
    df = pd.read_csv(f)
    print(f'\n{f}: {len(df)} lignes, colonnes:', list(df.columns))
"

# 3. Créer notebook d'analyse
# Ou exécuter un script Python qui génère tous les graphiques
```

## [LIST] CHECKLIST DE LIVRABLES
- [ ] **Dashboard HTML** interactif
- [ ] **Rapport PDF** avec graphiques
- [ ] **Fichiers images** séparés (PNG haute résolution)
- [ ] **Code source** de l'analyse (Jupyter notebook ou script Python)
- [ ] **Données agrégées** (CSV nettoyé pour partage)
- [ ] **Métriques calculées** (tableaux Excel/CSV)

## [LINK] INTÉGRATION AVEC AUTRES OUTILS
Si tu veux aller plus loin :
- **Power BI** dashboard
- **Grafana** pour monitoring temps réel
- **Streamlit** pour application web
- **LaTeX** pour rapport académique

## [IDEA] IDÉES DE VISUALISATIONS AVANCÉES
1. **Timeline animée** des détections vs ground truth
2. **Carte thermique** des zones de détection fréquentes
3. **Graphique réseau** des faux positifs/négatifs
4. **Visualisation 3D** de l'espace FPS/Précision/Latence

## [FINISH] PROMPT SIMPLE POUR CLAUDE
"Prends les fichiers CSV dans `benchmark_results/`, analyse les performances des 3 modèles Sentinel (motion, yolo, hybrid) sur les 9 vidéos Ostrich, et produit :
1. Un dashboard HTML avec graphiques interactifs
2. Un rapport PDF avec 6-8 graphiques clés
3. Les fichiers images séparés
Inclus des analyses spécifiques sur la différence drone/personne et l'évolution de la difficulté (BDCdroneE1 à E7)."