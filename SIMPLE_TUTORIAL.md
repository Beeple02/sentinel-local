# Tutoriel SIMPLE - Installer et Lancer Sentinel

## [TARGET] **CE QUE VOUS OBTIENDREZ**
- Surveillance webcam avec détection de mouvement
- **25-30 FPS** (très fluide)
- 100% local, **pas d'internet automatique**
- Installation en **5 minutes**

---

## [PACKAGE] **ÉTAPE 1 : INSTALLATION (3 minutes)**

### **1.1 Ouvrir PowerShell**
```powershell
# 1. Démarrer PowerShell (menu Démarrer -> PowerShell)
# 2. Autoriser les scripts:
Set-ExecutionPolicy Bypass -Scope Process -Force
```

### **1.2 Télécharger Sentinel**
```powershell
# 3. Aller dans Documents
cd C:\Users\$env:USERNAME\Documents

# 4. Télécharger le programme
git clone https://github.com/Beeple02/sentinel-local.git
cd sentinel-local
```

### **1.3 Installation automatique**
```powershell
# 5. Lancer l'installation
.\install_local.ps1
```

**[NOTE] CE QUI SE PASSE:**
- [OK] Crée un environnement Python propre
- [OK] Installe les dépendances (peut prendre 2-3 minutes)
- [OK] Configure tout automatiquement
- [OK] **Pas de connexion internet automatique**

---

## [DEMO] **ÉTAPE 2 : TEST RAPIDE (30 secondes)**

### **Test sans webcam (garanti de fonctionner)**
```powershell
# Test IMMÉDIAT sans webcam:
.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 50
```

**-> Résultat attendu:** Des logs dans la console, pas d'erreur.

### **Test de la webcam**
```powershell
# Vérifier si la webcam fonctionne:
.venv\Scripts\python.exe scripts\measure_cam.py
```

**-> Résultat attendu:** Quelque chose comme:
```
MSMF  defaut            29.5 fps   image 640x480
MSMF  MJPG 640x480      31.3 fps   image 640x480
```

---

## [START] **ÉTAPE 3 : LANCEMENT (1 minute)**

### **Option A : Lancement ULTRA-SIMPLE**
```powershell
# Un seul clic:
.\run_fast.ps1
```

### **Option B : Lancement avec options**
```powershell
# Pour 100 frames seulement (test rapide):
.\run_fast.ps1 --frames 100

# Avec webcam 2 (si vous avez plusieurs):
.\run_fast.ps1 --source 1

# Sans fenêtre (juste les logs):
.\run_fast.ps1 --headless
```

---

## [OK] **CE QUE VOUS DEVEZ VOIR**

1. **Fenêtre** avec votre webcam
2. **FPS** en haut à gauche (> 20 = bon)
3. **Boîtes vertes** autour des mouvements
4. **Trails** qui montrent les déplacements

### **Si tout fonctionne:**
```
[OK] Installation réussie!
[OK] Webcam détectée
[OK] FPS > 20
[OK] Détection mouvement active
```

---

## [FIX] **PROBLÈMES COURANTS & SOLUTIONS**

### **[ERROR] "git n'est pas reconnu"**
```powershell
# Installer Git:
winget install Git.Git
# Redémarrer PowerShell après
```

### **[ERROR] "Python non trouvé"**
```powershell
# Installer Python 3.11:
winget install Python.Python.3.11
# Redémarrer PowerShell après
```

### **[ERROR] Webcam non détectée**
```powershell
# Essayer webcam 1:
.\run_fast.ps1 --source 1

# OU tester toutes:
0..4 | % { echo "Test webcam $_"; .venv\Scripts\python.exe -m sentinel.cli run --source $_ --frames 10 }
```

### **[ERROR] FPS trop bas (< 10)**
```powershell
# Créer profil ultra-rapide:
@"
source = "0"
width = 640
height = 240
fps = 20
minimal_hud = true
"@ | Out-File configs\ultra_fast.toml -Encoding UTF8

.venv\Scripts\python.exe -m sentinel.cli run --config configs\ultra_fast.toml --frames 100
```

---

## [FOLDER] **STRUCTURE SIMPLIFIÉE**

```
sentinel-local/          # Votre dossier
+-- .venv/              # Python (ne pas toucher)
+-- configs/            # Configurations
|   +-- fast_motion.toml  # Profil optimisé
+-- scripts/            # Outils
|   +-- measure_cam.py   # Test webcam
+-- install_local.ps1   # Installation
+-- run_fast.ps1       # Lancement rapide
```

---

## [SYNC] **MAINTENANCE SIMPLE**

### **Mettre à jour (seulement si VOUS voulez)**
```powershell
cd sentinel-local
.\update_check.ps1           # Voir ce qui est nouveau
.\update_check.ps1 -Apply    # Appliquer (INTERNET requis)
```

### **Réinstaller (si problème)**
```powershell
cd C:\Users\$env:USERNAME\Documents
Remove-Item -Recurse -Force sentinel-local
# Puis recommencer à ÉTAPE 1
```

---

## [TARGET] **COMMANDES ESSENTIELLES**

| Action | Commande |
|--------|----------|
| **Installer** | `.\install_local.ps1` |
| **Lancer** | `.\run_fast.ps1` |
| **Tester webcam** | `.\venv\Scripts\python.exe scripts\measure_cam.py` |
| **Tester sans webcam** | `.\venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 50` |
| **Mettre à jour** | `.\update_check.ps1` |

---

## [CONTACT] **SUPPORT RAPIDE**

### **Si ça ne marche pas du tout:**
```powershell
# 1. Tester SANS installation:
cd sentinel-local
.venv\Scripts\python.exe -m sentinel.cli run --source synthetic --frames 30
# -> Si ça marche: problème webcam
# -> Si ça échoue: problème installation

# 2. Réinstaller SIMPLE:
cd C:\Users\$env:USERNAME\Documents
Remove-Item -Recurse -Force sentinel-local
git clone https://github.com/Beeple02/sentinel-local.git
cd sentinel-local
.\install_local.ps1 -SkipDeps
.venv\Scripts\python.exe -m pip install -e .
```

### **Messages d'erreur courants:**
- **"No module named sentinel"** -> `.\venv\Scripts\python.exe -m pip install -e .`
- **"Webcam error"** -> Utiliser `--source 1` ou `--source synthetic`
- **"git not found"** -> `winget install Git.Git`

---

## [OK] **CHECKLIST FINALE**

- [ ] PowerShell ouvert avec `Set-ExecutionPolicy Bypass`
- [ ] `git clone` terminé sans erreur
- [ ] `.\install_local.ps1` terminé
- [ ] `.\run_fast.ps1` ouvre une fenêtre
- [ ] FPS > 20 visible en haut à gauche
- [ ] Boîtes vertes autour des mouvements

---

## [DONE] **FÉLICITATIONS!**

**Vous avez maintenant:**
```
[OK] Sentinel installé
[OK] Webcam fonctionnelle
[OK] 25-30 FPS avec mouvement
[OK] Contrôle total sur internet
[OK] Commandes simples à retenir
```

**Pour lancer à l'avenir:**
```powershell
cd C:\Users\VOTRENOM\Documents\sentinel-local
.\run_fast.ps1
```

**C'est tout! [START]**