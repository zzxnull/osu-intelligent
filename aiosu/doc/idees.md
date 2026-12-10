variables/recompenses

```
agent:
  algorithm: PPO

  objectives:
    performance:
      enabled: true
      metric: pp
      target: 100
      tolerance: 10
      weight: 1.0

    accuracy:
      enabled: true
      target: 95.0
      weight: 0.5

    smoothness:
      enabled: true
      metric: jerk
      weight: 0.8

    human_likeness:
      enabled: true
      weight: 1.2

    consistency:
      enabled: true
      weight: 0.4
```

---

| Phase | Objectif | Fonctionnalités |
|---|---|---|
| **1 — Infrastructure** | Rendre l'IA indépendante du jeu | Gymnasium, environnement abstrait, adaptateur Pygame, observations, actions |
| **2 — Agent fonctionnel** | Obtenir un agent capable de jouer | PPO, entraînement, hits, misses, récompenses de base |
| **3 — Reward Engine** | Rendre les objectifs configurables | PP, précision, fluidité, human-likeness, consistance, pondération |
| **4 — Expérimentation** | Comparer les performances | Configurations multiples, sauvegardes, TensorBoard, trajectoires, graphiques |
| **5 — Généralisation** | Vérifier que l'IA apprend réellement | Beatmaps jamais vues, difficulté variable, tests de robustesse |

---

more etapes

| Étape | Travail | Résultat attendu |
|---|---|---|
| 1 | [x] Installer Gymnasium et Stable-Baselines3 | Environnement IA fonctionnel |
| 2 | [x] Créer `osupy_adapter.py` | Conversion de ton contexte en observations |
| 3 | [x] Créer `base_env.py` | Interface Gymnasium standardisée |
| 4 | [x] Implémenter les actions | L'IA peut déplacer le curseur et cliquer |
| 5 | [-] Créer un Reward Engine minimal | Récompenses pour hits et pénalités pour misses |
| 6 | [-] Entraîner un premier PPO | Premier agent fonctionnel |
| 7 | [-] Ajouter les snapshots | Sauvegarde et reprise |
| 8 | [-] Ajouter les configurations personnalisées | Plusieurs IA indépendantes |

Gymnasium et Stable-Baselines3?