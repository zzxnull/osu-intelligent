# FICHE 2 - Sources des données & Univers de simulation


- **Étudiant(e) :** Alexandre Langlois

- **Dépôt GitHub :** https://github.com/zzxnull/osu-intelligent/tree/main


## 1) Sources disponibles


### A) Sources des projets inspirants


| Projet inspirant | Nom source | Licence | URL(s) |
| :--- | :--- | :--- | :--- |
| Civilisation d'IA dans Minecraft | Project SID | À vérifier selon les composants utilisés. | https://github.com/altera-al/project-sid |
| IA osu! - Neuro-sama | Neuro-sama / osu! | Non applicable au projet original; droits sur les ressources à vérifier. | https://www.youtube.com/watch?v=cAvSV4b1kcg ; https://github.com/VedalAI/neuro-sdk |
| IA Trackmania A01 | IA développée par Yosh | Non applicable au projet original. | https://www.youtube.com/watch?v=zFLQU70QstY&t=334s |


**Origine des données**


**Project SID :**

Le projet utilise un environnement virtuel généré dans Minecraft, dans lequel des agents d'intelligence artificielle évoluent et interagissent.


Selon l'article scientifique :

- Les agents sont placés dans des mondes Minecraft.

- Les cartes peuvent être générées aléatoirement.

- Les agents disposent de personnalités et d'objectifs.

- Ils peuvent récolter des ressources, communiquer et développer des rôles sociaux.

- Les interactions et les expériences des agents alimentent leur mémoire.


**Neuro-sama :**

Neuro-sama est une intelligence artificielle développée initialement pour jouer à osu!.


Le jeu utilise des cartes musicales appelées Beatmaps, créées par la communauté des joueurs. Ces cartes indiquent notamment :

- La position des cercles à cliquer.

- Le moment où chaque cercle doit être touché.

- Les déplacements nécessaires.

- Les séquences de notes.


Les Beatmaps sont une source de données importante pour osu!py. Cependant, le dataset d'entraînement original de Neuro-sama n'est pas publiquement documenté; il ne faut donc pas supposer que les Beatmaps constituent à elles seules son dataset.


| Élément | Résultat |
| :--- | :--- |
| Source | Jeu osu! et Beatmaps communautaires |
| Dataset d'entraînement original | Non publié |
| Nombre d'échantillons | Inconnu |
| Nombre de classes | Non applicable / non documenté |
| Data Augmentation | Non confirmée pour Neuro-sama |
| Fichier de données du jeu | Format .osu |


**IA Trackmania A01 :**

L'IA apprend principalement par elle-même grâce à des essais répétés dans un environnement de simulation. Elle reçoit des récompenses qui lui permettent d'améliorer progressivement ses performances.


Cette approche constitue une inspiration possible pour le système de récompenses de osu!py.


### B) Recherche Internet


| Type de banque | Nom source | Licence | URL(s) |
| :--- | :--- | :--- | :--- |
| Jeu | Site officiel de osu! — Beatmaps au format .osu, contenant les informations des objets du jeu. | Variable selon les créateurs et les contenus utilisés. | https://osu.ppy.sh/beatmapsets |
| Web | Documentation du format des Beatmaps osu! (équipe osu!). | Documentation communautaire osu! | https://osu.ppy.sh/wiki/en/Beatmap |
| BDD ou REST | osu! API v2 (ppy Pty Ltd) — permet d'accéder aux informations des Beatmaps et à leurs métadonnées. | API publique avec authentification OAuth; droits sur les contenus retournés à vérifier séparément. | https://osu.ppy.sh/docs/ |
| Univers / Jeu existant / Inspiration | osu! (ppy Pty Ltd et communauté) — inspiration principale pour les mécaniques de jeu, les cercles, les sliders et le système de difficulté. | Jeu propriétaire; les Beatmaps et ressources appartiennent à leurs créateurs respectifs. | https://osu.ppy.sh/ |
| Librairie graphique / Moteur physique | Pygame — affichage graphique, gestion des événements, entrées utilisateur et audio. | GNU LGPL 2.1 | https://www.pygame.org/docs/ |
| Assets / Générateur procédural | Générateur de Beatmaps augmentées (développé par moi) — miroirs horizontaux/verticaux, rotations et transformations de positions pour multiplier les données disponibles à l'entraînement. | Code original du projet. | Code source du projet (GitHub). |


---


## 2) Jeu de données


### A) Composition de votre jeu de données


Les cartes (données d'entraînement) viennent directement du site officiel de osu!. L'objectif est d'importer plusieurs Beatmaps afin de constituer une banque de données suffisamment grande et variée pour entraîner l'intelligence artificielle.


Les Beatmaps contiennent les informations nécessaires pour jouer :

- Les coordonnées des cercles.

- Le temps auquel chaque objet doit être touché.

- Les types d'objets (cercles, sliders et spinners).

- La difficulté de la carte.

- Les séquences et les distances entre les objets.


L'IA sera évaluée à partir d'un système de récompenses inspiré des Performance Points (pp) de osu!, mais également selon des attributs supplémentaires qui ne sont pas directement liés au score.


Par exemple :

- Précision des clics.

- Respect du rythme.

- Nombre d'erreurs.

- Fluidité des déplacements.

- Ressemblance des mouvements avec ceux d'un joueur humain.

- Absence de déplacements instantanés ou irréalistes du curseur.


L'objectif n'est donc pas seulement d'obtenir le meilleur score possible, mais également de développer une IA qui joue de manière naturelle.


**Composition envisagée :**


| Élément | Description |
| :--- | :--- |
| Source principale | Beatmaps osu! |
| Format | .osu |
| Nombre de cartes | À déterminer selon les téléchargements disponibles |
| Types d'objets | Cercles, sliders et spinners |
| Données principales | Coordonnées X/Y et temps des objets |
| Données secondaires | Difficulté, vitesse et distance entre les objets |
| Données de performance | Score, précision, combo et erreurs |
| Données de mouvement | Position, vitesse et trajectoire du curseur |
| Augmentation des données | Miroirs, rotations et transformations géométriques |


### B) Lien de vos données assemblées ou univers de simulation


- **[RACINE GITHUB]** https://github.com/zzxnull/osu-intelligent/tree/main

- **[RACINE osu!py]** https://github.com/zzxnull/osu-intelligent/tree/main/osu!py

- **[DOSSIER BEATMAPS osu!py]** https://github.com/zzxnull/osu-intelligent/tree/main/osu!py/beatmaps


Les Beatmaps téléchargées seront regroupées dans le dossier prévu à cet effet. Elles serviront de base à l'environnement de simulation et aux expériences d'apprentissage de l'IA.


---


## 3) Préparation des données


### A) Annotations, features, mesures et univers technique


Contrairement à un projet de reconnaissance d'images, osu!py n'a pas principalement besoin d'annotations sous forme de dossiers par classe ou de fichiers YOLO.


Les informations nécessaires sont directement présentes dans les Beatmaps. Elles seront extraites et transformées en données numériques utilisables par l'intelligence artificielle.


**Features principales :**


| Feature | Description |
| :--- | :--- |
| Position X | Position horizontale de l'objet à atteindre. |
| Position Y | Position verticale de l'objet à atteindre. |
| Temps de l'objet | Moment auquel l'objet doit être touché. |
| Position actuelle du curseur | Coordonnées actuelles du curseur. |
| Position suivante | Coordonnées de la prochaine cible. |
| Distance | Distance entre la position actuelle et la prochaine cible. |
| Temps restant | Temps disponible pour atteindre la prochaine cible. |
| Vitesse du curseur | Vitesse de déplacement du curseur. |
| Direction | Direction du déplacement nécessaire. |
| Type d'objet | Cercle, slider ou spinner. |


**Mesures de performance :**


| Mesure | Utilisation |
| :--- | :--- |
| Accuracy | Mesurer la précision des actions. |
| Combo | Mesurer les enchaînements réussis. |
| Score | Évaluer la performance générale. |
| Miss | Compter les objets manqués. |
| Timing Error | Mesurer l'écart entre le clic et le moment attendu. |
| Fluidité | Évaluer la qualité des déplacements du curseur. |
| Human-like Movement | Évaluer la ressemblance des mouvements avec ceux d'un humain. |


**Univers technique :**


L'environnement de simulation sera développé en Python avec Pygame. Il s'agit de l'architecture prévue pour le projet.


Il permettra :

- De charger et lire les Beatmaps.

- D'afficher les objets à l'écran.

- De représenter le curseur.

- De simuler les déplacements et les clics de l'IA.

- De calculer les résultats de chaque partie.

- De transmettre les récompenses à l'algorithme d'apprentissage.


L'environnement permettra ainsi de faire jouer l'IA sans devoir utiliser directement le client officiel de osu!.


### B) Format informatique et structure de données


Le projet utilise principalement les informations contenues dans les fichiers osu! pour déterminer les actions à effectuer.


| Type de données | Format |
| :--- | :--- |
| Cartes musicales | .osu (fichier texte structuré) |
| Informations temporelles | Données de Beatmap |
| Positions des cercles | Coordonnées numériques X/Y |
| Types d'objets | Valeurs numériques / identifiants |
| Résultats du jeu | Score, précision, combo et erreurs |
| Positions du curseur | Coordonnées numériques X/Y |
| Images d'entrée | Non nécessaires dans la première version |
| Visualisation | Pygame |


Les fichiers .osu sont des fichiers texte structurés contenant notamment les informations nécessaires pour reconstruire les objets et leur chronologie. Ils ne doivent pas être renommés en .txt simplement pour les importer.


**Structure envisagée des données :**


Chaque objet pourra être représenté sous forme d'une structure contenant :


| Information | Exemple |
| :--- | :--- |
| Position X | 250 |
| Position Y | 180 |
| Temps d'apparition | 1250 ms |
| Type d'objet | Cercle |
| Temps de disparition | Selon le type d'objet |


L'intelligence artificielle recevra également des informations sur son propre état :


| Information | Exemple |
| :--- | :--- |
| Position actuelle X | 200 |
| Position actuelle Y | 150 |
| Position cible X | 250 |
| Position cible Y | 180 |
| Temps restant | 150 ms |
| Vitesse actuelle | À calculer |


Les valeurs présentées sont uniquement des exemples illustratifs et ne constituent pas des données extraites d'une Beatmap réelle.


**Images d'entrée :**


L'utilisation d'images n'est pas prévue comme méthode principale dans la première version. L'IA utilisera directement les informations numériques des Beatmaps.


Une possibilité future serait d'ajouter une entrée visuelle en noir et blanc, avec une précision réduite de 4 à 16 niveaux de gris, afin de permettre à l'IA d'interpréter également ce qu'elle voit à l'écran.


### C) Format mathématique, taille et augmentations de données


**Format mathématique :**


Le projet nécessite de traiter plusieurs informations mathématiques :

- Coordonnées X et Y des objets.

- Temps d'apparition des objets.

- Temps nécessaire pour déplacer le curseur.

- Position actuelle du curseur.

- Distance entre les objets.

- Vitesse et direction du déplacement.

- Synchronisation avec la musique.


**Exemple de représentation mathématique simplifiée :**


| Information | Exemple |
| :--- | :--- |
| Position X | 250 |
| Position Y | 180 |
| Temps d'apparition | 1250 ms |
| Position suivante X | 400 |
| Position suivante Y | 300 |
| Temps disponible | 150 ms |
| Distance | À calculer |


La distance entre deux objets peut être calculée avec la formule :


d = √((x₂ - x₁)² + (y₂ - y₁)²)


La vitesse moyenne nécessaire pour atteindre une cible peut être estimée avec :


v = d / Δt


Ces informations permettront à l'IA d'anticiper les déplacements nécessaires et d'éviter les mouvements instantanés du curseur.


**Transformations mathématiques envisagées :**


| Transformation | Résultat |
| :--- | :--- |
| Reshape | Non nécessaire pour les données numériques de base |
| Normalisation | Prévue pour les coordonnées et les valeurs temporelles |
| Redimensionnement | Adaptation éventuelle des coordonnées à la fenêtre de jeu |
| Encodage des coordonnées | Valeurs numériques X/Y |
| Encodage du temps | Valeurs numériques en millisecondes |
| Tenseur avant | À déterminer selon l'architecture |
| Tenseur après | À déterminer selon l'architecture |


Les dimensions exactes des entrées de l'IA ne sont pas encore déterminées, car l'architecture du modèle reste à développer.


**Augmentation des données (Data Augmentation) :**


Un générateur de Beatmaps augmentées pourrait être développé afin de multiplier les possibilités d'entraînement sans devoir télécharger une quantité infinie de cartes. Ces augmentations sont envisagées et ne sont pas présentées comme déjà implémentées.


Transformations envisagées :


| Transformation | Description |
| :--- | :--- |
| Miroir horizontal | Inverser les positions X des objets. |
| Miroir vertical | Inverser les positions Y des objets. |
| Rotation | Faire pivoter les positions des objets dans l'espace de jeu. |
| Variation de difficulté | Utiliser différentes Beatmaps avec des difficultés variées. |
| Bruit de position | Ajouter de légères variations de coordonnées pour diversifier les situations. |


Les transformations devront respecter les limites du terrain de jeu et conserver la cohérence temporelle des objets.


**Format d'annotation / intelligence :**


Neuro-sama ne fonctionne pas comme un simple système de classification d'images. Son objectif est de jouer automatiquement à osu! en déterminant les actions nécessaires pour réussir les cartes musicales.


osu!py utilisera une approche similaire dans son objectif, mais avec une structure de données adaptée à son propre fonctionnement.


| Format | Utilisation |
| :--- | :--- |
| Dossiers par classe | Non nécessaire |
| YOLO .txt | Non nécessaire |
| JSON COCO | Non nécessaire |
| One-hot encoding | Éventuellement pour les types d'objets |
| Coordonnées X/Y | Informations nécessaires au jeu |
| Temps des notes | Informations nécessaires au jeu |
| Actions du curseur | Positions et déplacements |
| Actions de clic | Moment et état du clic |
| Fonction de récompense | Performance, précision et qualité des mouvements |


**Nature de l'apprentissage :**


L'objectif est de développer une IA capable d'apprendre à jouer à osu! et d'améliorer ses performances au fil des entraînements.


Une approche possible serait l'apprentissage par renforcement, dans laquelle l'IA effectue des actions dans l'environnement de simulation et reçoit des récompenses selon ses résultats. Cette méthode est une piste envisagée, et non une méthode déjà confirmée ou implémentée.


Le système de récompenses pourrait prendre en compte :

- Les cercles correctement touchés.

- La précision du timing.

- Le nombre d'erreurs.

- La qualité des déplacements.

- La fluidité et le réalisme des mouvements.


Une autre possibilité serait d'utiliser un algorithme génétique pour faire évoluer plusieurs comportements et conserver ceux qui obtiennent les meilleurs résultats.


La méthode définitive reste à déterminer selon les expérimentations et les résultats obtenus pendant le développement.


**LIEN CODE & SCRIPTS :**


- **[DÉPÔT GITHUB]** https://github.com/zzxnull/osu-intelligent/tree/main

- **[CODE osu!py]** https://github.com/zzxnull/osu-intelligent/tree/main/osu!py

- **[BEATMAPS]** https://github.com/zzxnull/osu-intelligent/tree/main/osu!py/beatmaps
