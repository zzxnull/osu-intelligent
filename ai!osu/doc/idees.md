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

Gymnasium et Stable-Baselines3?