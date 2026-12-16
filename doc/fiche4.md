# FICHE 4 - Test

- **Étudiant(e) :** Alexandre Langlois
- **Dépôt GitHub :** https://github.com/zzxnull/osu-intelligent/tree/main

## MESURES de QUALITÉ

### Sensibilité
- **Concept :** Capacité de l'IA à appuyer sur une touche quand un clic est requis (fenêtre de 300 ouverte autour d'un cercle ou d'une tête de slider). Classe 1 = « appuyer ». Mesure : parmi tous les objets à cliquer, combien ont reçu un clic.
- **Formule :** Sensibilité = VP / (VP + FN)

| No essai - génération | Objets cliqués (VP) | Objets sans clic (FN) | Sensibilité |
| :--- | :--- | :--- | :--- |
| 1er essai | 225 | 0 | 100.00 % |
| 2ème essai | 159 | 1 | 99.38 % |
| 3ème essai | 243 | 4 | 98.38 % |
| Total - Moyenne | 627 | 5 | 99.25 % |

### Spécificité
- **Concept :** Capacité de l'IA à ne PAS appuyer quand aucun clic n'est requis. Classe 2 = « ne pas appuyer ». Mesure : parmi tous les pas de simulation sans objet à cliquer, combien se sont passés sans clic.
- **Formule :** Spécificité = VN / (VN + FP)

| No essai - génération | Pas sans clic (VN) | Clics fantômes (FP) | Spécificité |
| :--- | :--- | :--- | :--- |
| 1er essai | 6750 | 330 | 95.34 % |
| 2ème essai | 3968 | 263 | 93.78 % |
| 3ème essai | 3528 | 356 | 90.83 % |
| Total - Moyenne | 14246 | 949 | 93.32 % |

### Matrice de confusion
| Réel \ Prédit | Classe 1 (Prédit) | Classe 2 (Prédit) |
| :--- | :--- | :--- |
| Classe 1 (Réel) | 627 | 5 |
| Classe 2 (Réel) | 949 | 14246 |

- **Bonne ou mauvaise matrice et pourquoi :** Les faux négatifs sont presque nuls (5 objets sans clic sur 632) : l'IA clique pratiquement à chaque fois qu'il le faut. Les faux positifs sont plus nombreux (949) : elle appuie encore parfois sans objet à frapper. Une première version, sans pénalité, avait seulement ~57 % de spécificité (plus de 1 clic fantôme par objet).
- **Cause probable :** La récompense ne punissait pas les clics inutiles : appuyer ne coûtait rien, donc l'IA « mitraillait » les touches. J'ai ajouté une pénalité par clic fantôme (objectif tapping_efficiency) et l'ai fait compter dans le choix du meilleur modèle. La spécificité est passée de ~57 % à ~93 %. Il reste des clics fantômes surtout sur les cartes plus rapides.

## ÉLÉMENTS VISUELS

![ÉLÉMENT VISUEL 1](/doc/illustrations/f4-1.png)

![ÉLÉMENT VISUEL 2](/doc/illustrations/f4-2.png)

## AMÉLIORATION

### Pièges
#### Analyse 1
Classes très déséquilibrées : ~15 200 pas sans clic requis (VN + FP) contre ~630 objets à cliquer (VP + FN). Une IA qui ne cliquerait jamais aurait quand même ~96 % de pas « corrects » : la précision globale est trompeuse, il faut regarder sensibilité ET spécificité.

#### Analyse 2
Unités mélangées : VP et FN comptent des objets, VN et FP comptent des pas de simulation (60 par seconde). Les deux ratios ne sont donc pas directement comparables.

#### Analyse 3
Test sur des chansons jamais vues à l'entraînement (Moon-gate, Balalaika), à vitesse 1.0x sans mod, et IA déterministe : sinon les résultats seraient gonflés.

#### Analyse 4
Le « meilleur modèle » choisi sur la précision de jeu seule favorisait l'IA qui mitraille : le critère doit inclure les clics fantômes.

#### Analyse 5
Trois essais = trois cartes différentes (une IA déterministe donne le même résultat sur la même carte) ; 3 essais restent peu pour une statistique solide.

### Appréciation
- **Satisfaction de l'apprentissage :** Plutôt satisfait : ~99 % de sensibilité, ~93 % de spécificité et ~95 % de précision de jeu sur des chansons inédites, avec ses propres clics. Pas encore humain : quelques clics fantômes et plus d'erreurs sur les cartes rapides. (À ajuster selon ton propre ressenti.)
- **Prochaine étape du projet :** Entraîner plus longtemps avec une pénalité de clic fantôme plus forte, puis monter le plafond de difficulté (étoiles) et de vitesse progressivement ; ensuite tester dans l'interface graphique avec les modes autoplay et les playlists.