# PFA_AUTO_MAROC

Projet d’automatisation de surveillance de prix et de détection d’anomalies.

## Structure

- `app.py` - point d’entrée de l’application
- `scraper/` - scripts de scraping
- `agents/` - agents de surveillance
- `models/` - modèles entraînés et données de référence

## Installation

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Publication sur GitHub

1. Créer un nouveau dépôt sur GitHub
2. Ajouter l’URL distante :
   `git remote add origin https://github.com/<ton-utilisateur>/<nom-depot>.git`
3. Envoyer vers GitHub :
   `git push -u origin master`
