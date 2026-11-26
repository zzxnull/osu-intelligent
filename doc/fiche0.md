# FICHES 0 - Projets INSPIRANTS

- **Étudiant(e) :** Alexandre Langlois
- **Dépôt GitHub :** https://github.com/zzxnull/osu-intelligent/tree/main

## Les 10 URLs de ma recherche d'inspiration (1 point)

1. **IA osu! - Neuro-sama (Démonstration)** : https://www.youtube.com/watch?v=cAvSV4b1kcg
2. **Civilisation d'IA dans Minecraft** : https://www.youtube.com/watch?v=uRDBco-cSK4
3. **IA Mario** : https://www.youtube.com/watch?v=zy-ZowzY8rI
4. **IA apprend Minesweeper** : https://www.youtube.com/watch?v=ehAStJmx_Fo
5. **IA Trackmania A01** : https://www.youtube.com/watch?v=zFLQU70QstY&t=334s
6. **IA qui apprend à courrir** : https://www.youtube.com/watch?v=u647osOlrHQ
7. **Détection de triche YOLO** : https://www.youtube.com/watch?v=5rBprIDv2sQ
8. **Robot intélligent** : https://www.youtube.com/watch?v=IT1uBUsOmUY
9. **IA Rocket Jump TF2** : https://www.youtube.com/watch?v=3kf_Hu14LOQ
10. **Expérience d'IA sur différents jeux Mario** : https://www.youtube.com/watch?v=zmrZu_n8N2s

---

## Projet inspirant 1 : Civilisation d'IA dans Minecraft (Fiche courte (0,5 point))

### RÉSUMÉ
- **Nom du projet :** Civilisation d'IA dans Minecraft
- **URLs du projet :**
  - https://www.youtube.com/watch?v=uRDBco-cSK4
- **Sources de données ou Univers virtuels :** https://github.com/altera-al/project-sid

#### ILLUSTRER LE PROJET

![Illustration du projet](/doc/illustrations/f0-i1-1.jpeg)

#### Résumer le projet
Le projet SID consiste à créer une civilisation complète dans Minecraft. Le but est de construire une société organisée et réaliste dans laquelle les joueurs peuvent vivre, travailler, commercer et participer au développement de leur communauté.

La civilisation sera composée de plusieurs villes et villages, chacun ayant ses propres bâtiments, infrastructures et particularités. Les joueurs pourront construire des maisons, des commerces, des fermes, des routes et des bâtiments publics pour faire évoluer leur territoire.

Lobjectif du projet SID est de créer une expérience Minecraft immersive où les joueurs peuvent bâtir une civilisation ensemble, développer leur territoire et créer une véritable société avec son histoire, ses règles et son identité.

#### Caractériser le projet (estimés)
| Critère | Estimé |
| :--- | :--- |
| **Niveau de difficulté** | Avancé, des intelligences complexes et sociales dans un environnement 3D avec des gestions de ressources et architecture sociale. |
| **Temps de la réalisation** | Non-spécifié |
| **Temps d'entraînement** | Pas d'entrainement, utilisation d'IA pré-entraînées |

---

## Projet inspirant 2 : IA osu! - Neuro-sama (Démonstration (Fiche longue (2 points))

### RÉSUMÉ
- **Nom du projet :** IA osu! - Neuro-sama (Démonstration
- **URLs du projet :**
  - https://www.youtube.com/watch?v=cAvSV4b1kcg
  - https://github.com/VedalAI/neuro-sdk
- **Sources de données ou Univers virtuels :** https://neurosama.fandom.com/wiki/Osu!

#### ILLUSTRER LE PROJET

![Illustration du projet](/doc/illustrations/f0-i2-1.jpeg)

#### Résumer le projet
Ce projet porte sur l’étude de Neuro-sama, une intelligence artificielle capable de jouer au jeu de rythme osu!. L’objectif est de comprendre comment une IA peut analyser les éléments du jeu, repérer les cercles à l’écran, déterminer le bon moment pour cliquer et améliorer ses performances.

En complément, je réalise une version simplifiée de cette intelligence artificielle en Python. Cette version sert à reproduire certains principes de base du fonctionnement d’une IA pour osu!, notamment la détection des cibles et la synchronisation des clics. Le but est de mieux comprendre les étapes nécessaires pour qu’un programme puisse jouer à un jeu de rythme, tout en utilisant une approche plus simple et accessible que celle de Neuro-sama.

Le projet permet donc de comparer une IA complexe déjà existante avec une version simplifiée développée par moi-même, afin de mieux comprendre les possibilités et les limites de l’intelligence artificielle dans les jeux vidéo.

#### Caractériser le projet (estimés)
| Critère | Estimé |
| :--- | :--- |
| **Niveau de difficulté** | Élevé - création d’une IA capable d’analyser le jeu et de réagir aux éléments à l’écran en temps réel. |
| **Temps de la réalisation** | Quelques jours pour la première version, selon son créateur. Le projet a ensuite été amélioré pendant plusieurs années. |
| **Temps d'entraînement** | Plusieurs sessions de jeu et d’apprentissage. Les diffusions de 2019 montrent une progression rapide, mais la durée totale exacte d’entraînement n’est pas connue. |

### DONNÉES
#### Source des données
- **[LIENS] Sources de données et explications :**
  # Origine des données
Neuro-sama a été initialement développée en 2018-2019 comme une IA spécialisée dans le jeu osu!.

Le jeu utilise des cartes musicales appelées Beatmaps, créées par la communauté des joueurs. Ces cartes indiquent notamment :
- La position des cercles à cliquer.
- Le moment où chaque cercle doit être touché.
- Les déplacements nécessaires.
- Les séquences de notes.
Les Beatmaps sont donc une source de données importante pour le jeu, mais cela ne prouve pas qu'elles constituent à elles seules le dataset d'entraînement de Neuro-sama.

Élément	| Résultat
Source | Jeu osu! et Beatmaps communautaires
Dataset d'entraînement | Non publié
Nombre d'échantillons | Inconnu
Nombre de classes | Non documenté
Data Augmentation | Non confirmée
Fichier de données du jeu | Format .osu pour les Beatmaps
- **[LIENS] Data augmentation :**
  Impossible de déterminer précisément le nombre d'échantillons ou la fonction de Data Augmentation sans le code original.

#### Préparation
- **FORMAT Informatique :** Le projet utilise principalement les informations du jeu osu! pour déterminer les actions à effectuer.

Type de données	| Format
Cartes musicales | .osu
Images du jeu | Non déterminé pour l'IA originale
Informations temporelles | Données de Beatmap
Positions des cercles | Coordonnées numériques
Résultats du jeu | Score, précision, combo et erreurs
Dimensions des images d'entrée | Non confirmées (De sources disponibles, image haut-contrast du jeu simplifié)

Les Beatmaps contiennent des informations sur les objets à atteindre et leur chronologie.
Il ne faut pas confondre les fichiers de cartes musicales avec les données utilisées pour entraîner le réseau neuronal.
- **FORMAT Mathématique (Reshape / encodage) :** Le jeu nécessite de traiter plusieurs informations mathématiques :
- Coordonnées X et Y des cercles.
- Temps d'apparition des objets.
- Temps nécessaire pour déplacer le curseur.
- Position actuelle du curseur.
- Synchronisation avec la musique.

Exemple de représentation mathématique simplifiée :
Information | Exemple
Position X | 250
Position Y | 180
Temps d'apparition | 1250 ms
Position suivante X | 400
Position suivante Y | 300


Ces valeurs sont uniquement des exemples illustratifs, pas des données extraites du projet.
Transformations mathématiques
Transformation | Résultat
Reshape | Non confirmé
Normalisation | Non confirmée
Redimensionnement | Non confirmé
Encodage des coordonnées | Non documenté
Tenseur avant | Inconnu
Tenseur après | Inconnu

Je ne peux donc pas donner une dimension exacte comme (N, 80, 60, 1) sans preuve provenant du code original.
- **FORMAT d'Intelligence (annotations et lien) :** Neuro-sama ne fonctionne pas comme un simple système de classification d'images.
Son objectif est de jouer automatiquement à osu! en déterminant les actions nécessaires pour réussir les cartes musicales.

Format des annotations
Format | Utilisation
Dossiers par classe | Non identifié
YOLO .txt | Non identifié
JSON COCO | Non identifié
One-hot encoding | Non confirmé
Coordonnées X/Y | Informations nécessaires au jeu
Temps des notes | Informations nécessaires au jeu
Fonction de récompense | Non confirmée

Nature de l'apprentissage
L'IA originale a été conçue pour apprendre à jouer à osu! et améliorer ses performances au fil du temps.

Cependant, la méthode exacte d'entraînement (apprentissage supervisé, apprentissage par renforcement ou autre approche) n'est pas suffisamment documentée dans les sources publiques consultées pour que je puisse la déterminer avec certitude.

### ALGORITHME
#### Langages, librairies et run-time utilisés
- ★ Entraînement de l'IA osu! originale - Non communiqué précisément, non vérifiable
- ★ ntelligence conversationnelle - LLM, confirmé par Vedal
- ★ Intégration de jeux (SDK officiel) - C#, confirmé
- ★ Affichage de l'avatar - Technologie exacte non confirmée pour cette démonstration, non vérifiable
- ★ Intégration Unity - C# / Unity, confirmée dans le SDK
- ★ Communication - WebSocket, confirmée dans le SDK

#### Algorithme utilisé et type
- ★ IA osu! originale - Apprendre à jouer à osu!, algorithme exact non documenté
- ★ Neuro-sama conversationnelle - Discuter et répondre aux spectateurs, LLM
- ★ Système d'intégration - Transmettre les informations et les actions, API et communication WebSocket

#### Structure et paramètres
- ★ Couches Conv2D	- Inconnu
- ★ Taille des kernels - Inconnue
- ★ MaxPooling - Non confirmé
- ★ Couches Dense - Inconnues
- ★ Fonctions d'activation - Inconnues
- ★ Fonction Loss - Inconnue
- ★ Optimiseur - Inconnu
- ★ Nombre de neurones - Inconnu
- ★ Taille de population génétique - Non applicable / non documentée
- ★ Taux de mutation - Non documenté

```
Il n'est pas possible de citer honnêtement un extrait construisant le modèle original : aucun code de cette architecture n'a été fourni.

Le dépôt public officiel contient le SDK d'intégration de Neuro, et non le modèle original ayant appris à jouer à osu!.
```

### RÉSULTATS

![Illustration du projet](/doc/illustrations/f0-i2-2.jpeg)

#### Explications
Les résultats obtenus par Neuro-sama montrent une amélioration importante de ses capacités à jouer au jeu osu!. Au début de son apprentissage, l'intelligence artificielle avait de la difficulté à suivre le rythme et à réussir les notes. Cependant, après plusieurs séances d'entraînement et d'amélioration, elle a réussi à atteindre une précision de 87 %, puis de 94 % et finalement de 98 % sur différentes cartes musicales.

En janvier 2023, Neuro-sama a également réalisé une performance remarquable de 3 079pp (Performance Points) avec une précision de 100 %.

Ces résultats démontrent que l'intelligence artificielle est capable d'améliorer ses performances dans un jeu nécessitant de la rapidité, de la coordination et une bonne synchronisation avec la musique.

Il est important de préciser qu'aucune courbe Loss officielle ni aucune mesure de sensibilité ou de spécificité n'est disponible dans les sources consultées. L'évaluation repose plutôt sur les résultats obtenus dans le jeu, notamment la précision, les scores et les performances réalisées sur les cartes musicales.

En conclusion, Neuro-sama constitue un exemple intéressant d'intelligence artificielle capable d'apprendre à maîtriser un jeu vidéo et d'améliorer progressivement ses performances.

---

## Projet inspirant 3 : IA Trackmania A01 (Fiche courte (0,5 point))

### RÉSUMÉ
- **Nom du projet :** IA Trackmania A01
- **URLs du projet :**
  - https://www.youtube.com/watch?v=zFLQU70QstY&t=334s
- **Sources de données ou Univers virtuels :** https://www.dexerto.com/gaming/youtuber-uses-ai-to-shatter-trackmanias-untouchable-record-3246676

#### ILLUSTRER LE PROJET

![Illustration du projet](/doc/illustrations/f0-i3-1.jpeg)

#### Résumer le projet
Yosh a développé une intelligence artificielle capable de conduire de manière autonome dans Trackmania Nations Forever (TMNF). Son objectif était de battre le record du monde de la piste A01, le premier circuit de la campagne officielle, avec un des classement les plus maximisé du jeu.

L'IA utilise l'apprentissage par renforcement (reinforcement learning). Elle effectue des milliers de tentatives sur le circuit et reçoit des récompenses en fonction de ses progrès et de son temps. À force d'essais et d'erreurs, elle apprend à contrôler la voiture, à prendre les virages et à optimiser sa trajectoire.

Sur A01, l'IA a notamment appris à exploiter des techniques de conduite avancées. Yosh a également ajouté des outils d'aide, comme l'auto-drift et l'entraînement séparé de certaines sections, pour améliorer davantage les performances.

Grande découverte: Les joueurs théorisaient depuis longtemps certaines possibilités permettant de réduire le temps passé en l'air afin de conserver davantage de vitesse à la première descente. Yosh a découvert un minuscule défaut dans la route, causé par un décalage entre deux morceaux du circuit. Ce défaut provoque une petite impulsion qui permet à la voiture de décoller plus tôt et d'entamer la descente plus rapidement.

Résultat : L'IA a obtenu un temps de 23,75 secondes, puis a été améliorée jusqu'à atteindre 23,64 secondes avec des outils supplémentaires (TAS).

#### Caractériser le projet (estimés)
| Critère | Estimé |
| :--- | :--- |
| **Niveau de difficulté** | Très élevé - l'IA doit apprendre à conduire avec une grande précision, optimiser ses trajectoires et maîtriser des techniques avancées. |
| **Temps de la réalisation** | Plusieurs mois de travail pour développer et ajuster le système. Yosh travaillait déjà sur des IA pour Trackmania depuis plusieurs années, mais cela ne signifie pas que le développement de la version A01 a duré trois ans. |
| **Temps d'entraînement** | Plus de 400 heures d'entraînement pour atteindre un niveau très proche du record humain, après plus de 3 000 tentatives. |
