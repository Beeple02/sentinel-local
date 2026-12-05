# Tutoriel simple - Installer et lancer Sentinel

> **Document historique.** Le guide canonique est [`README.md`](README.md).
> Cette version a été corrigée le 2026-12-04 : elle ne recommande plus de
> supprimer le dépôt et ne promet plus 25-30 FPS.

## Ce que vous obtenez

- Surveillance webcam ou source synthétique, en local.
- Détection de mouvement, tracking et alertes.
- HUD complet ou minimal, ou mode `--headless`.
- Aucun cloud ni télémétrie en fonctionnement normal.

## Installation (internet requis)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,bench]"
.\scripts\verify_install.ps1
```

## Lancement

```powershell
# Démo synthétique avec fenêtre
.\run_fast.ps1 --frames 600

# Sans fenêtre
.\run_fast.ps1 --headless --frames 100

# Webcam locale
.\.venv\Scripts\python.exe -m sentinel.cli run --source 0 --config configs\laptop.toml
```

## Modèles optionnels

Aucun poids n'est versionné. Pour le mode hybride/YOLO :

```powershell
.\.venv\Scripts\python.exe scripts\download_yolo.py
```

Le script vérifie un SHA-256 épinglé. Les modèles ONNX/OpenVINO nécessitent un
SHA-256 fourni par l'opérateur via `scripts/get_models.py`.

## Dépannage

- `.venv` cassé : `python -m venv .venv --clear`, puis réinstallez.
- Vérification : `.\scripts\verify_install.ps1` (lecture seule).
- Ne supprimez pas `videos/` ni `datasets/ground_truth_v2/` : ces fichiers sont
  versionnés volontairement.
- Guide complet : [`TROUBLESHOOTING_GUIDE.md`](TROUBLESHOOTING_GUIDE.md).

## Licence

Aucune licence n'a été choisie. Le propriétaire du dépôt doit décider des termes
de réutilisation.
