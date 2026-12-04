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

phases

```
Phase 1 — Agent fonctionnel
- Connexion au jeu.
- Observations.
- Actions.
- PPO.
- Récompense basée sur les hits et les misses.

Phase 2 — Reward Engine
- PP cible.
- Précision.
- Fluidité.
- Pénalités configurables.
- Human-likeness.

Phase 3 — Expérimentation
- Plusieurs configurations.
- Comparaison des agents.
- Visualisation des trajectoires.
- Graphiques d'évolution des récompenses.
```

Gymnasium et Stable-Baselines3?