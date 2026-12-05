> **LEGACY DOCUMENT (2026-12-04).** This file predates the B1-B7 cleanup.
> It is kept for history and may contain obsolete or destructive commands.
> Do not follow it. Use `README.md`, `docs/hand-off.md`,
> `README_BENCHMARKS.md`, and `scripts/verify_install.ps1` instead.

---

# [TARGET] RECOMMENDATION MVP : VOTRE HARDWARE VS EXIGENCES

## [METRICS] VOS RÉSULTATS DE BENCHMARK

| Détecteur | FPS Moyen | Temps/frame | Usage CPU | Recommandation |
|-----------|-----------|-------------|-----------|----------------|
| **Motion-only** | 100 FPS | 10 ms | Faible | [OK] EXCELLENT pour vitesse |
| **Hybrid (YOLO+motion)** | 4.7 FPS | 211 ms | Élevé | [ERROR] TROP LENT pour drone |
| **YOLO-only** | ~1 FPS | 1000+ ms | Très élevé | [ERROR] INUTILISABLE temps réel |

## [SEARCH] PROBLÈME IDENTIFIÉ

**Votre hardware (probablement CPU Intel basse consommation) :**
 Magnus
- YOLOv8n inference : **350-450 ms** (trop lent pour 15-20 FPS)
- Premier chargement YOLO : **8-9 secondes** (bloque le démarrage)
- Détection motion : **10-15 ms** (parfait)

## [START] 3 OPTIONS POUR VOTRE DRONE MVP

### OPTION 1 : MOTION-ONLY (RECOMMANDÉ POUR MVP)
```
[OK] Avantages:
- 25-30 FPS GARANTI
- Simple, fiable
- Pas besoin de modèle lourd
- Fonctionne sur TOUT hardware

[ERROR] Limitations:
- "Quelque chose bouge" vs "C'est une personne"
- Faux positifs (ombres, feuilles)
```

**Configuration :**
```powershell
# Utilisez fast_motion.toml
.\run_fast.ps1 --frames 200
# -> 25-30 FPS garantis
```

### OPTION 2 : HYBRIDE OPTIMISÉ (COMPROMIS)
```
[OK] Avantages:
- Motion: 25 FPS baseline  
- YOLO: vérification occasionnelle
- Meilleure précision que motion-only

[ERROR] Limitations:
- 15 FPS max sur votre hardware
- Complexité accrue
```

**Configuration optimisée :**
```toml
# Dans hybrid_person.toml
yolo_check_interval = 30      # YOLO 1× toutes les 30 frames
track_timeout = 60            # Tracking long
# -> Résultat: ~15-20 FPS
```

### OPTION 3 : HARDWARE DÉDIÉ (INVESTISSEMENT)
```
[OK] Google Coral TPU (~$60):
- YOLO à 30 FPS complet
- Très faible consommation
- Plug & play

[OK] NVIDIA Jetson Nano (~$100):
- YOLO à 15-20 FPS avec TensorRT  
- GPU intégré
- Bon pour développement
```

## [TARGET] RECOMMANDATION FINALE

### **PHASE 1 (2-4 semaines) : MVP MOTION-ONLY**
```powershell
# Drone surveillance basique
# Objectif: "Quelque chose bouge dans la zone"
# FPS: 25-30 garantis
# Hardware: Votre PC actuel

.\run_fast.ps1 --config configs\fast_motion.toml --frames 0
# -> Surveillance continue à 25-30 FPS
```

### **PHASE 2 (1-2 mois) : AJOUTER YOLO AVEC CORAL TPU**
```powershell
# Investissement: $60 Google Coral TPU
# Résultat: 30 FPS YOLO complet
# Précision: 70%+ personnes

# Installation Coral:
pip install pycoral
# Conversion modèle: yolov8n -> .tflite
# Performance: 30 FPS avec 2W consommation
```

### **PHASE 3 (3+ mois) : FINE-TUNE POUR DRONE FRANÇAIS**
```python
# Collecte données drones français
# Fine-tune YOLOv8-nano
# Optimisation pour 1-2.5m altitude
# Réduction faux positifs urbains
```

## [LIST] PLAN D'ACTION IMMÉDIAT

### **JOUR 1 : VALIDER MOTION-ONLY**
```powershell
# 1. Test motion-only sur drone réel
.\run_fast.ps1 --frames 300
# -> Vérifier: FPS > 25? Détection mouvement OK?

# 2. Configuration zones
# Éditer configs\fast_motion.toml
# Ajouter zones d'intérêt
```

### **SEMAINE 1 : ÉVALUER FIABILITÉ**
- **Faux positifs acceptables?** (ombres, arbres)
- **Distance de détection?** (1-2.5m ok?)
- **Alertes utiles?** (mouvement = suffisant?)

### **MOIS 1 : DÉCISION INVESTISSEMENT**
- **Si motion-only suffisant** -> Continuer, optimiser
- **Si besoin reconnaissance personnes** -> Acheter Coral TPU
- **Si budget serré** -> Tester hybrid avec `yolo_check_interval = 50`

## [IDEA] CONSEILS POUR DRONE 1-2.5m

1. **Hauteur fixe** = détection cohérente
2. **Motion detection** excellente à cette altitude
3. **Zones d'exclusion** pour faux positifs (arbres, routes)
4. **Sensibilité réglable** selon environnement

## [ALERT] RÉALITÉ TECHNIQUE

**Votre hardware actuel NE PEUT PAS :**
- Faire du YOLO en temps réel (> 15 FPS)
- Atteindre 15-20 FPS avec hybrid detector
- Charger YOLO rapidement (< 1s)

**Votre hardware actuel PEUT :**
- Faire du motion detection à 25-30 FPS
- Surveiller zones d'intérêt
- Détecter intrusion basique
- Fonctionner hors ligne

## [OK] COMMANDES À EXÉCUTER MAINTENANT

```powershell
# 1. Tester motion-only performance réelle
.\run_fast.ps1 --frames 100
# Notez les FPS (devrait être > 25)

# 2. Tester sur environnements réels
# - Intérieur (couloirs)
# - Extérieur (jardin)
# - Urbain (rue calme)

# 3. Évaluer si "mouvement détecté" est suffisant
# pour votre cas d'usage drone
```

## [TARGET] CONCLUSION

**Pour votre MVP drone à 1-2.5m :**

```
[OK] CHOIX RECOMMANDÉ: Motion-only (fast_motion.toml)
   -> 25-30 FPS
   -> Simple, fiable
   -> Hardware actuel suffisant
   -> "Intrusion détectée" vs "Personne identifiée"

[COST] SI BESOIN DE RECONNAISSANCE: Acheter Google Coral TPU ($60)
   -> Passe à 30 FPS YOLO complet
   -> Meilleure précision
   -> Consommation minimale
```

**Commencez avec motion-only, évaluez si suffisant, upgrade si nécessaire.**