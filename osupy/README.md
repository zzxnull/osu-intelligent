# Comment ouvrir

(Dans /osu!py)

source venv/bin/activate

python3 main.py
python3 main.py PARAM

# Paramètres de lancement

## 1. Préréglage de paramètres

| Paramètre | Valeur | Description | Valeur par défaut |
|---|---|---|---|
| `--settings NAME` | Nom du préréglage | Charge un préréglage de paramètres depuis `/config/settings_presets/`. | Aucun |

## 2. Playlist

| Paramètre | Valeur | Description | Valeur par défaut |
|---|---|---|---|
| `--playlist NAME` | Nom de la playlist | Charge et démarre une playlist depuis `/config/playlists/`. | Aucune playlist |

## 3. Autoplay

| Paramètre | Valeur | Description | Valeur par défaut |
|---|---|---|---|
| `--autoplay` | None | Active le mode Autoplay au lancement du jeu. | Désactivé |
| `--autoplay-min-od` | float | OD minimal accepté pour les beatmaps. | `0` |
| `--autoplay-max-od` | float | OD maximal accepté pour les beatmaps. | `999` |
| `--autoplay-min-stars` | float | Difficulté minimale (en étoiles). | `0` |
| `--autoplay-max-stars` | float | Difficulté maximale (en étoiles). | `999` |
| `--autoplay-min-length` | int | (nbr. notes) Longeur minimale des beatmaps. | `1` |
| `--autoplay-max-length` | int | (nbr. notes) Longeur maximale des beatmaps. | `999999` |
| `--autoplay-min-speed` | float | Vitesse de lecture minimale. | `1.0` |
| `--autoplay-max-speed` | float | Vitesse de lecture maximale. | `1.0` |

### Informations supplémentaires

- Les valeurs minimales et maximales définissent les limites de sélection de l'Autoplay.
- La vitesse est exprimée sous forme de multiplicateur : `1.0` = vitesse normale, `1.5` = 150 % de la vitesse normale.
- Les durées sont exprimées en nombre de notes.
- Les paramètres Autoplay peuvent être combinés pour affiner la sélection des beatmaps.
- Si un paramètre facultatif n'est pas spécifié, sa valeur par défaut est utilisée.

### Exemples d'utilisation

```bash
# Lancer le jeu avec un préréglage
python main.py --settings "MonPreset"

# Lancer une playlist
python main.py --playlist "MaPlaylist"

# Activer l'Autoplay avec des limites personnalisées
python main.py --autoplay --autoplay-min-od 5 --autoplay-max-od 9

# Autoplay : difficulté entre 3 et 6 étoiles, vitesse entre 1.0x et 1.5x
python main.py --autoplay --autoplay-min-stars 3 --autoplay-max-stars 6 --autoplay-min-speed 1.0 --autoplay-max-speed 1.5
```