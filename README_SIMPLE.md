# Sentinel Local - Guide simplifié

> **Document historique.** Le guide canonique est [`README.md`](README.md).
> Cette version a été corrigée le 2026-12-04 pour retirer les promesses non
> vérifiées (100 % hors ligne, 30 FPS, licence open source).

Sentinel est un prototype de surveillance vidéo local-first. Le pipeline
principal (source, détection, tracking, règles, enregistrement, HUD) tourne sur
la machine locale, sans cloud ni télémétrie. L'installation initiale et les
téléchargements optionnels de modèles nécessitent une connexion internet.

## Fonctionnalités vérifiées

- [OK] Sources synthétique, webcam/OpenCV et distante ZeroMQ.
- [OK] Détection mouvement MOG2 et tracking Kalman avec identifiants stables.
- [OK] Zones, lignes directionnelles, alertes JSONL et clips AVI.
- [OK] HUD OpenCV, HUD minimal et mode `--headless`.
- [OK] Passerelle Arduino optionnelle (simulateur et firmware de référence).

## Limites connues

- La détection MOG2 signale des zones en mouvement, pas des personnes.
- Le mode hybride/YOLO nécessite `yolov8n.pt`, non versionné. Téléchargez-le
  avec `scripts/download_yolo.py`, qui vérifie son SHA-256.
- Les performances dépendent de la machine. Sur le CPU de développement, le
  benchmark rapide mesure environ 22 FPS pour motion et 6-13 FPS pour hybrid
  selon l'intervalle YOLO. Aucun plafond de 30 FPS n'est garanti.
- La validation matérielle (caméra, Arduino, compass, servo) reste partielle.
- Aucune licence n'a été choisie par le propriétaire du dépôt. La visibilité
  publique ne suffit pas à autoriser la réutilisation.

## Installation

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,bench]"
.\scripts\verify_install.ps1
```

`install_local.ps1` reste disponible, mais la commande ci-dessus est la voie
recommandée. Pour les détecteurs ONNX/OpenVINO, ajoutez `.[onnx,openvino]`.

## Lancement

```powershell
# Démo synthétique avec fenêtre
.\run_fast.ps1 --frames 600

# Sans fenêtre, sans enregistrement
.\run_fast.ps1 --headless --frames 100 --no-record

# Webcam locale
.\.venv\Scripts\python.exe -m sentinel.cli run --source 0 --config configs\laptop.toml
```

## Mises à jour manuelles

```powershell
.\update_check.ps1          # vérifie les nouveautés
.\update_check.ps1 -Apply   # applique après confirmation
```

Sentinel ne contacte rien automatiquement. Une connexion est utilisée seulement
lors d'une installation, d'un téléchargement de modèle ou d'une mise à jour
demandée explicitement.

## Confidentialité

- Vidéos et événements restent dans `data/` sur la machine locale.
- Aucun compte, cloud ou télémétrie.
- Le transport distant ZeroMQ est authentifié par HMAC mais non chiffré.

## Dépannage

- `.venv` absent : recréez-le avec `python -m venv .venv --clear`.
- Modèle manquant : `scripts/download_yolo.py`.
- Installation douteuse : `scripts/verify_install.ps1` (lecture seule).
- Guide détaillé : [`TROUBLESHOOTING_GUIDE.md`](TROUBLESHOOTING_GUIDE.md).

## Documentation

- Installation et architecture : [`README.md`](README.md)
- Benchmarks : [`README_BENCHMARKS.md`](README_BENCHMARKS.md)
- Vidéos et ground truth : [`README_VIDEOS.md`](README_VIDEOS.md)
- Modèles : [`docs/models.md`](docs/models.md)
- État d'acceptation : [`docs/acceptance-status.md`](docs/acceptance-status.md)

## Licence

Aucune licence n'est fournie. Le propriétaire du dépôt doit choisir les termes
de réutilisation avant qu'une licence puisse être annoncée.
