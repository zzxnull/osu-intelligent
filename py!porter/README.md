### pyporter

`pyporter` permet de convertir des beatmaps individuellement ou de traiter récursivement un dossier complet en mode batch. Puisque `osu!py` n'utilise pas les fichiers `.osu` ou `.txt` natifs (limitations de l'engin de jeu).

**Lancements possibles :**

- `python3 -u pyporter.py` — Lancement normal : sélectionner un fichier `.osu` ou `.txt` valide à la fois.

- `python3 -u pyporter.py --batch` — Lancement en mode batch : sélectionner un dossier à traiter récursivement.

- `python3 -u pyporter.py --batch "/directory/vers/beatmaps"` — Même mode batch, mais en spécifiant directement le dossier, sans ouvrir le sélecteur graphique.