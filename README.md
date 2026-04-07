# JANSA Reporting Tool

Outil de bilan visa pour le projet **P17&CO Tranche 2**.

## Usage rapide

```bash
pip install flask openpyxl jinja2
python app.py
```

L'interface s'ouvre automatiquement sur **http://localhost:5173**.

## Workflow

1. **Upload** — glisser-déposer le fichier ZIP produit par le pipeline GrandFichier Updater
2. **Dashboard** — les 14 fiches consultant s'affichent sous forme de cartes avec les indicateurs clés
3. **Fiche détaillée** — cliquer sur une carte pour voir la fiche complète (Bloc 1, Bloc 2, Bloc 3)
4. **Impression** — bouton "Imprimer cette fiche" (fiche courante, A3) ou "Imprimer tout" (14 fiches, A3)

## Build PyInstaller (déploiement)

```bash
pip install pyinstaller
pyinstaller jansa_reporting.spec
```

Le dossier `dist/jansa_reporting/` contient l'exécutable autonome.
Distribuer le dossier entier — l'EXE ne fonctionne pas seul.

Pour un seul fichier `.exe` (plus lent au démarrage) :
```bash
pyinstaller --onefile app.py --add-data "templates:templates" --name jansa_reporting
```

## Structure des fichiers

```
jansa_reporting/
├── app.py                  # Point d'entrée Flask (remplace main.py)
├── config.py               # Mappings consultants, lots, couleurs
├── ged_reader.py           # Lecture GED dump + DATA_DATE
├── gf_reader.py            # Lecture GrandFichier + RAPPORT_*
├── rapport_merger.py       # Merge RAPPORT → GED (4 consultants)
├── normalizer.py           # Normalisation statuts, dates
├── calculator.py           # Calculs header/Bloc1/Bloc2/Bloc3
├── html_renderer.py        # Rendu Jinja2 des fiches
├── jansa_reporting.spec    # Config PyInstaller
├── requirements.txt
└── templates/
    ├── app.html            # SPA — interface complète (upload+dashboard+fiche)
    └── fiche_consultant.html  # Template Jinja2 des fiches individuelles
```

## API endpoints (usage développeur)

| Endpoint | Méthode | Description |
|---|---|---|
| `/` | GET | Sert l'interface SPA |
| `/process` | POST | Upload ZIP → retourne JSON résumé des 14 consultants |
| `/fiche/<slug>` | GET | Retourne bloc1/bloc2/bloc3 + HTML pré-rendu pour un consultant |
| `/print-all` | GET | HTML A3 combiné des 14 fiches pour impression |
