# FICHE 4 - Test

- **Étudiant(e) :** Alexandre Langlois
- **Dépôt GitHub :** https://github.com/zzxnull/osu-intelligent/tree/main

## MESURES de QUALITÉ

### Sensibilité
- **Concept :** La sensibilité mesure la capacité d'un modèle à détecter correctement les éléments appartenant à la classe positive. Dans mon projet, cela pourrait représenter la capacité de l'IA à reconnaître les notes qu'elle est capable de réussir.
- **Formule :** Sensibilité = VP / (VP + FN) × 100

| No essai - génération | Vrais positifs (VP) | Faux négatifs (FN) | Sensibilité |
| :--- | :--- | :--- | :--- |
| 1er essai | N/D | N/D | Non mesuré |
| 2ème essai | N/D | N/D | Non mesuré |
| 3ème essai | N/D | N/D | Non mesuré |
| Total - Moyenne | N/D | N/D | Non calculable avec les données actuelles |

### Spécificité
- **Concept :** La spécificité mesure la capacité d'un modèle à reconnaître correctement les éléments appartenant à la classe négative. Dans mon projet, cela pourrait représenter la capacité de l'IA à identifier les notes qu'elle ne devrait pas considérer comme réussies.
- **Formule :** Spécificité = VN / (VN + FP) × 100

| No essai - génération | Vrais négatifs (VN) | Faux positifs (FP) | Spécificité |
| :--- | :--- | :--- | :--- |
| 1er essai | N/D | N/D | Non mesuré |
| 2ème essai | N/D | N/D | Non mesuré |
| 3ème essai | N/D | N/D | Non mesuré |
| Total - Moyenne | N/D | N/D | Non calculable avec les données actuelles |

### Matrice de confusion
| Réel \ Prédit | Classe 1 (Prédit) | Classe 2 (Prédit) |
| :--- | :--- | :--- |
| Classe 1 (Réel) | N/D | N/D |
| Classe 2 (Réel) | N/D | N/D |

- **Bonne ou mauvaise matrice et pourquoi :** Une matrice de confusion permettrait de comparer les résultats attendus aux résultats prédits. Cependant, mon projet utilise actuellement l'apprentissage par renforcement avec PPO et ne produit pas directement de prédictions binaires. Les données nécessaires pour construire cette matrice ne sont donc pas disponibles.
- **Cause probable :** L'agent apprend principalement par essais et erreurs grâce à un système de récompenses. Il reçoit des observations sur la position du curseur, les objets à venir et son état de jeu, puis choisit des actions. Les résultats sont mesurés par les notes réussies, les erreurs, les combos et les récompenses plutôt que par des classifications positives ou négatives.

## ÉLÉMENTS VISUELS

![Éléments visuels](/doc/illustrations/f4-1.png)

![Éléments visuels](/doc/illustrations/f4-2.png)

## AMÉLIORATION

### Pièges
#### Analyse 1
L'apprentissage par renforcement est différent de l'apprentissage supervisé : l'agent ne reçoit pas simplement des réponses correctes ou incorrectes pour chaque prédiction.

#### Analyse 2
Une récompense élevée ne signifie pas nécessairement une meilleure précision : les différentes récompenses peuvent encourager des comportements différents.

#### Analyse 3
Un agent performant sur les cartes utilisées pendant l'entraînement ne sera pas nécessairement performant sur des cartes qu'il n'a jamais vues.

#### Analyse 4
La sensibilité et la spécificité ne peuvent pas être calculées sans définir des classes et enregistrer les prédictions correspondantes.

#### Analyse 5
Les performances peuvent varier selon la difficulté des cartes, la vitesse de simulation et les paramètres d'entraînement.

### Appréciation
- **Satisfaction de l'apprentissage :** Je suis satisfait de la progression du projet. Après plusieurs essais avec PPO, j'ai constaté que l'apprentissage initial était difficile, notamment parce que l'agent devait apprendre simultanément à viser et à cliquer. J'ai donc séparé les compétences avec un mode Relax, où l'IA apprend principalement à déplacer le curseur pendant que l'environnement gère les clics. Le dernier entraînement disponible contient 220 épisodes et affiche une précision moyenne d'environ 90,7 %. C'est une amélioration encourageante, même si les performances doivent encore être validées sur des cartes jamais utilisées pendant l'entraînement.
- **Prochaine étape du projet :** Continuer le développement du mode Relax et améliorer la capacité de l'agent à viser correctement les objets. Ensuite, développer le mode Autopilot (potentiellement) pour entraîner séparément le timing des clics, puis réunir les deux compétences dans le mode Standard. Enfin, effectuer des évaluations sur des beatmaps inconnues et comparer les résultats entre plusieurs configurations.