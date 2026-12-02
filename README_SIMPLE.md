# Sentinel Local - Surveillance Vidéo Autonome

[START] **Système de surveillance vidéo intelligent 100% local - Contrôle total sur les connexions internet**

## [NEW] **Fonctionnalités Clés**

- [OK] **100% LOCAL** - Pas d'internet nécessaire pour fonctionner
- [OK] **CONTRÔLE TOTAL** - Vous décidez QUAND se connecter pour les mises à jour
- [OK] **OPTIMISÉ FPS** - Jusqu'à 30 FPS avec le HUD minimal
- [OK] **DÉTECTION INTELLIGENTE** - Mouvement + tracking + alertes
- [OK] **OPEN SOURCE** - Code ouvert, auditable, modifiable

## [START] **Démarrage Rapide**

### 1. **Installation (une seule fois)**
```powershell
# Téléchargez le script d'installation
# OU si vous avez déjà le dépôt:

cd sentinel-local
powershell -ExecutionPolicy Bypass -File .\install_local.ps1
```

### 2. **Lancement (hors ligne)**
```powershell
.\run_fast.ps1
```

### 3. **Mises à jour (quand VOUS voulez)**
```powershell
# Voir ce qui est disponible (connexion internet)
.\update_check.ps1

# Appliquer si vous voulez
.\update_check.ps1 -Apply
```

## [METRICS] **Performances**

| Mode | FPS | Détection | Internet | Recommandé |
|------|-----|-----------|----------|------------|
| **Fast Motion** | 25-30 FPS | Mouvement | [ERROR] Non requis | [OK] OUI |
| OpenVINO YOLO | 5-10 FPS | Personnes | [ERROR] Non requis* | Si besoin de précision |
| HUD Complet | 15-20 FPS | Mouvement | [ERROR] Non requis | Pour toutes les infos |

*Besoin d'un modèle ONNX (téléchargement une seule fois)

## [PROTECT] **Vie Privée & Sécurité**

[LOCK] **Vos données restent chez vous:**
- Vidéos enregistrées localement (`data/` dossier)
- Aucune connexion cloud automatique  
- Pas de télématique, pas de tracking
- Mises à jour MANUELLES uniquement

## [DEMO] **Commandes Pratiques**

```powershell
# Lancer avec webcam 0 (recommandé)
.\run_fast.ps1

# Lancer sans fenêtre (headless)
.\run_fast.ps1 --headless --frames 1000

# Tester la webcam
.\.venv\Scripts\python.exe scripts\measure_cam.py

# Benchmark performance
.\.venv\Scripts\python.exe scripts\benchmark_fps.py --webcam
```

## [FOLDER] **Structure**

```
sentinel-local/
+-- [FILE] install_local.ps1    # Installation (une fois)
+-- [FILE] run_fast.ps1         # Lancement rapide
+-- [FILE] update_check.ps1     # Mises à jour manuelles
+-- [FOLDER] configs/             # Profiles
|   +-- fast_motion.toml   # [OK] Profil optimisé
+-- [FOLDER] data/               # Enregistrements locaux
+-- [FOLDER] src/sentinel/       # Code source
```

## [FIX] **Personnalisation**

1. Créez votre profil:
```powershell
copy configs\fast_motion.toml configs\mon_profil.toml
```

2. Éditez `mon_profil.toml`:
```toml
source = "0"      # Webcam index
width = 640       # Résolution
height = 480      # 
minimal_hud = true  # [OK] HUD léger pour FPS max
```

3. Lancez:
```powershell
.\.venv\Scripts\python.exe -m sentinel.cli run --config configs\mon_profil.toml
```

## [?] **FAQ**

**Q: Est-ce que ça se connecte à internet automatiquement?**  
**R: NON.** Internet est utilisé UNIQUEMENT quand vous lancez `update_check.ps1`.

**Q: J'ai besoin du réseau pour quelque chose?**  
**R: NON.** Fonctionne 100% hors ligne après installation.

**Q: Où sont les vidéos?**  
**R:** Dans le dossier `data/` localement.

**Q: Compatible avec quelles webcams?**  
**R:** Toutes les webcams USB standard (testez avec `scripts/measure_cam.py`).

## [CONTACT] **Support & Documentation**

- [DOCS] **Guide complet:** [INSTALL_GUIDE_FR.md](INSTALL_GUIDE_FR.md)
- [BUG] **Problèmes:** Vérifiez le guide de dépannage
- [FIX] **Advanced:** Consultez les fichiers dans `configs/`

## [FILE] **Licence**

Open Source - Libre d'utilisation, modification et distribution.

---

**Développé pour la vie privée, la performance et le contrôle utilisateur.** [PROTECT][VIDEO]

*"Votre surveillance, votre contrôle, votre choix."*