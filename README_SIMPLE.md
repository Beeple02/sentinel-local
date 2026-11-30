# Sentinel Local - Surveillance Vidéo Autonome

🚀 **Système de surveillance vidéo intelligent 100% local - Contrôle total sur les connexions internet**

## ✨ **Fonctionnalités Clés**

✅ **100% LOCAL** - Pas d'internet nécessaire pour fonctionner  
✅ **CONTRÔLE TOTAL** - Vous décidez QUAND se connecter pour les mises à jour  
✅ **OPTIMISÉ FPS** - Jusqu'à 30 FPS avec le HUD minimal  
✅ **DÉTECTION INTELLIGENTE** - Mouvement + tracking + alertes  
✅ **OPEN SOURCE** - Code ouvert, auditable, modifiable  

## 🚀 **Démarrage Rapide**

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

## 📊 **Performances**

| Mode | FPS | Détection | Internet | Recommandé |
|------|-----|-----------|----------|------------|
| **Fast Motion** | 25-30 FPS | Mouvement | ❌ Non requis | ✅ OUI |
| OpenVINO YOLO | 5-10 FPS | Personnes | ❌ Non requis* | Si besoin de précision |
| HUD Complet | 15-20 FPS | Mouvement | ❌ Non requis | Pour toutes les infos |

*Besoin d'un modèle ONNX (téléchargement une seule fois)

## 🛡️ **Vie Privée & Sécurité**

🔒 **Vos données restent chez vous:**
- Vidéos enregistrées localement (`data/` dossier)
- Aucune connexion cloud automatique  
- Pas de télématique, pas de tracking
- Mises à jour MANUELLES uniquement

## 🎮 **Commandes Pratiques**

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

## 📁 **Structure**

```
sentinel-local/
├── 📄 install_local.ps1    # Installation (une fois)
├── 📄 run_fast.ps1         # Lancement rapide
├── 📄 update_check.ps1     # Mises à jour manuelles
├── 📂 configs/             # Profiles
│   └── fast_motion.toml   # ✅ Profil optimisé
├── 📂 data/               # Enregistrements locaux
└── 📂 src/sentinel/       # Code source
```

## 🔧 **Personnalisation**

1. Créez votre profil:
```powershell
copy configs\fast_motion.toml configs\mon_profil.toml
```

2. Éditez `mon_profil.toml`:
```toml
source = "0"      # Webcam index
width = 640       # Résolution
height = 480      # 
minimal_hud = true  # ✅ HUD léger pour FPS max
```

3. Lancez:
```powershell
.\.venv\Scripts\python.exe -m sentinel.cli run --config configs\mon_profil.toml
```

## ❓ **FAQ**

**Q: Est-ce que ça se connecte à internet automatiquement?**  
**R: NON.** Internet est utilisé UNIQUEMENT quand vous lancez `update_check.ps1`.

**Q: J'ai besoin du réseau pour quelque chose?**  
**R: NON.** Fonctionne 100% hors ligne après installation.

**Q: Où sont les vidéos?**  
**R:** Dans le dossier `data/` localement.

**Q: Compatible avec quelles webcams?**  
**R:** Toutes les webcams USB standard (testez avec `scripts/measure_cam.py`).

## 📞 **Support & Documentation**

- 📚 **Guide complet:** [INSTALL_GUIDE_FR.md](INSTALL_GUIDE_FR.md)
- 🐛 **Problèmes:** Vérifiez le guide de dépannage
- 🔧 **Advanced:** Consultez les fichiers dans `configs/`

## 📄 **Licence**

Open Source - Libre d'utilisation, modification et distribution.

---

**Développé pour la vie privée, la performance et le contrôle utilisateur.** 🛡️🎥

*"Votre surveillance, votre contrôle, votre choix."*