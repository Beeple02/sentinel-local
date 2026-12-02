# [VIDEO] VIDÉOS DE TEST SENTINEL

## [FOLDER] STRUCTURE

### Sur GITHUB (dans le repo):
- Code source et scripts
- Fichiers de configuration
- Ground truth JSON (Ostrich v2)
- Documentation

### Localement seulement (PAS sur GitHub):
- Vidéos MP4 originales (videos/)
- Modèles .pt (trop volumineux)

## [START] UTILISATION
1. Place tes vidéos dans `.\videos\`
2. Le système les trouve automatiquement
3. Les vidéos ne seront pas commitées sur GitHub

## [FIX] POUR LES TESTS
Le système de benchmark cherche automatiquement:
83 - Les vidéos dans `videos/{nom}.mp4`
- Les ground truth dans `datasets/ground_truth_v2/ostrich_v2_gt_{nom}.json`

## [WARN] IMPORTANT
Les vidéos MP4 sont trop volumineuses pour GitHub (>10MB chacune).
Utilise le script `CLEAN_REINSTALL_FROM_GITHUB.ps1` pour:
- Supprimer complètement l'installation actuelle
- Télécharger les dernières sources depuis GitHub
- Réinstaller proprement