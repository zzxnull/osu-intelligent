# FICHE 3 - Apprentissage

- **Étudiant(e) :** Alexandre Langlois
- **Dépôt GitHub :** https://github.com/zzxnull/osu-intelligent/tree/main

## IO = Input et Output

### INPUT
Observations numériques structurées (vecteur de 47 valeurs prévu dans le premier adapter) issues de get_game_context() : position du curseur, statistiques et objets proches. Pas de Conv2D/CNN pour cette première version.

### OUTPUT
Politique PPO produisant une action continue : position X, position Y et valeur de clic (interprétée par un seuil). Le réseau de valeur estime également le retour attendu pour PPO.

## OPTIMISATION
Optimiseur Adam utilisé par PPO via Stable-Baselines3/PyTorch. Les paramètres exacts (learning rate, batch size, n_steps, etc.) seront définis dans la configuration d'entraînement.

## ALGORITHME

### Étapes de l'algorithme
1. OsuPy fournit l'état de la partie : curseur, combo, précision, misses et objets de la beatmap.
2. get_game_context() sélectionne les informations utiles : objet précédent et prochains objets.
3. OsuPyAdapter normalise ces informations et les transforme en vecteur numérique de taille fixe.
4. L'environnement Gymnasium expose l'observation à l'agent et reçoit ses actions avec reset() et step().
5. La politique PPO (réseau MLP à couches Dense) calcule une action : déplacement du curseur et clic.
6. Le jeu applique l'action et le système de récompense évalue les hits, misses, le timing et la progression.
7. PPO ajuste les poids du réseau avec PyTorch/Adam ; les checkpoints permettent de sauvegarder et reprendre l'entraînement.

![ILLUSTRATION DE L'ALGORITHME](/doc/illustrations/f3-1.jpg)

## CODE

### Construction
```python
Architecture prévue pour le projet osu-intelligent : OsuPy sert de jeu/environnement simulé et fournit les données via get_game_context(). Le module aiosu/environment/osupy_adapter.py convertit ce contexte en observation numérique de taille fixe. Un environnement Gymnasium fera l'interface reset()/step() avec Stable-Baselines3. L'agent utilisera PPO avec une politique MLP (MlpPolicy, donc des couches Dense, et non Conv2D) pour produire les coordonnées du curseur et l'action de clic. PyTorch effectue le calcul du réseau et l'optimisation Adam. Cette description correspond à l'architecture choisie pour le projet ; le modèle entraîné et ses hyperparamètres définitifs restent à construire.
```

### Exécution
```python
État actuel : les dépendances Gymnasium, Stable-Baselines3 et PyTorch CPU sont installées dans le venv de aiosu. Les imports entre aiosu et osupy ont été corrigés. L'adapter est en cours de test avec un contexte simulé. L'environnement Gymnasium complet, la boucle PPO, l'entraînement et les checkpoints ne sont pas encore validés. Aucun résultat de performance ne peut donc être annoncé pour le moment.
```