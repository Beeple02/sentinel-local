# Réinstallation et réparation de Sentinel

> **Document historique conservé pour compatibilité.** La procédure destructive
> « clean slate » a été supprimée. Le guide canonique est [`README.md`](README.md).

## Réparation sûre

```powershell
# 1. Vérifier l'état du dépôt sans rien supprimer
git status

# 2. Vérifier l'installation actuelle (lecture seule)
.\scripts\verify_install.ps1

# 3. Si l'environnement Python est cassé, recréer uniquement .venv
python -m venv .venv --clear
.\.venv\Scripts\python.exe -m pip install -e ".[dev,bench]"

# 4. Relancer la vérification
.\scripts\verify_install.ps1

# 5. Tester le pipeline synthétique
.\.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --headless --frames 5 --no-record
```

## Règles de sécurité

- Ne supprimez pas `videos/` ni `datasets/ground_truth_v2/` : les neuf vidéos de
  benchmark et leurs JSON de vérité terrain sont versionnés volontairement.
- N'utilisez pas de remise à zéro forcée du dépôt pour « réparer » : commencez par
  `git status` et `git diff`.
- Si le dépôt est réellement corrompu, clonez-le dans un **nouveau** dossier et
  conservez l'ancien jusqu'à validation.
- Les scripts `CLEAN_REINSTALL*.ps1` sont désormais des vérificateurs en lecture
  seule; ils ne suppriment plus de fichiers.

## Documentation

- Installation : [`README.md`](README.md)
- Dépannage : [`TROUBLESHOOTING_GUIDE.md`](TROUBLESHOOTING_GUIDE.md)
- Modèles : [`docs/models.md`](docs/models.md)
- État d'acceptation : [`docs/acceptance-status.md`](docs/acceptance-status.md)
