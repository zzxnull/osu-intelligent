# FICHE 1 - Formulation de mon projet

- **Étudiant(e) :** Alexandre Langlois
- **Dépôt GitHub :** https://github.com/zzxnull/osu-intelligent/tree/main

## RÉSUMÉ

### Nom du projet
**osu!intelligent**

### Résumer le projet
Le but de mon projet est de faire un IA qui est capable de jouer à osu! de manière autonome, de manière humaine (pas de téléportation magique du curseur).

Une chose que j'ai remarqué avec l'inspiration est que le mouvement du curseur n'est pas naturel, j'aimerais faire que l'IA qui a une semblance de mouvement humain.

### Pont de dérivation (lien avec la Fiche 0 longue)
- **Projet inspirant avec code dont je pars :** IA osu! - Neuro-sama (Démonstration (https://www.youtube.com/watch?v=cAvSV4b1kcg , https://github.com/VedalAI/neuro-sdk)
- **Ce que je dérive et modifie :** À la place d'utiliser le client officiel de osu! en local, je vais faire une version python, l'IA va reçevoir les données du jeu, je sais pas s'il va recevoir un affichage visuel. (Peut-être faire plusieurs IA?)

### Illustrer le projet
![Illustration du projet](/doc/illustrations/f1-1.jpeg)
*Source : Moi*

---

## DONNÉES OU UNIVERS VIRTUELS (Intentions techniques)

### Sources de données ou Univers virtuels
Les cartes (données d'entraînement) viennent directement du site osu! officiel, faut juste que j'importe plein de cartes. L'IA sera récompensé sur un système de pp (point de performance) inspiré de l'original et sur ses attributs de jeu (trucs hors du score, comme un mouvemenet humain et propre).

### Préparation
Format informatique (base Fiche 0) : Le projet utilise principalement les informations du jeu osu! pour déterminer les actions à effectuer.

Type de données	| Format
Cartes musicales | .txt (importé à partir de .osu)
Informations temporelles | Données de Beatmap
Positions des cercles | Coordonnées numériques
Résultats du jeu | Score, précision, combo et erreurs
Dimensions des images d'entrée | Inconnu pour l'instant, mais si je le fais, ca serait noir et blanc avec precision reduite (utiliser comme 4-16 tons différents, pas besoin de plus)

Les Beatmaps contiennent des informations sur les objets à atteindre et leur chronologie.

Format mathématique (base Fiche 0) :
Le jeu nécessite de traiter plusieurs informations mathématiques :
- Coordonnées X et Y des cercles.
- Temps d'apparition des objets.
- Temps nécessaire pour déplacer le curseur.
- Position actuelle du curseur.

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
Format d'annotation / intelligence (base Fiche 0) : Neuro-sama ne fonctionne pas comme un simple système de classification d'images.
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

---

## ALGORITHME INTELLIGENT - Technologie d'entraînement

### Langages, librairies et run-time utilisés
- ★ pygame - jeu

### Algorithme utilisé et type
- ★ algorithme génétique je présume

### Structure et paramètres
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

### Illustrer l'algorithme (le dedans)
![Illustration du projet](/doc/illustrations/f1-2.jpeg)
*Source : Moi*

---

## VISUALISATION

### Technologies de visualisation
pygame

### Exemple de visualisation visée
![Illustration du projet](/doc/illustrations/f1-3.jpeg)
*Source : mrekk, jynxi et autre*
