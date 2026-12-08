# Une fourmilière simulée en Python

Ce projet simule des équipes de fourmis dans une fourmilière.
Chaque équipe cherche de la nourriture, se défend et attaque les autres.

La fenêtre principale est en 2D (`pygame-ce`). Une vue 3D (Panda3D) peut s'ouvrir
à côté. Un rendu Blender existe aussi.

## Installer

Faites ces étapes une seule fois, depuis le dossier du projet.

### Linux

1. Créez un environnement Python. Si le dossier `.venv` existe déjà, passez à l'étape 2.

   ```bash
   /usr/bin/python3 -m venv .venv
   ```

2. Installez les bibliothèques.

   ```bash
   .venv/bin/python -m pip install -r requirements.txt
   ```

Si l'étape 1 échoue sur Ubuntu, installez d'abord le paquet `python3-venv`.

### Windows

```bash
python -m pip install -r requirements.txt
```

## Lancer

Les commandes ci-dessous sont pour Linux. Sous Windows, remplacez
`.venv/bin/python` par `python`.

Ouvrir l'écran de choix de la carte :

```bash
.venv/bin/python main.py
```

Ouvrir aussi la vue 3D :

```bash
.venv/bin/python main.py --3d
```

Ouvrir directement une carte :

```bash
.venv/bin/python main.py data/graphe_exemple.json
```

Tester la lecture des cartes :

```bash
.venv/bin/python test_chargement.py
```

Si le Python utilisé n'a pas `pygame-ce`, le programme cherche un autre Python
qui l'a. S'il n'en trouve aucun, il affiche la commande d'installation.

## Les cartes

L'écran de départ montre chaque fichier du dossier `data`. Cliquez sur une carte
ou tapez son numéro. Le bouton **Cartes** vous ramène à cet écran.

| Carte | Fichier | Contenu |
|---|---|---|
| Les trois royaumes | `graphe_trois_royaumes.json` | 161 salles, 3 équipes, 3 marécages |
| Le grand terrain | `graphe_grand.json` | 57 salles, 2 équipes, 1 marécage |
| Petit exemple | `graphe_exemple.json` | 4 salles, 1 équipe |

Un fichier de carte peut aussi donner un nom, une description et des effectifs :

```json
"nom": "Les trois royaumes",
"description": "Une phrase affichée sous la miniature.",
"preset": {"exploratrices": 25, "pompiers": 2, "guerrieres": 4, "voleuses": 2}
```

Dans un fichier, un tunnel va dans les deux sens. Ajoutez `"double_sens": false`
pour garder seulement le sens du départ vers l'arrivée.

## Utiliser

### Lancer une partie

1. Choisissez une carte.
2. Réglez le nombre de fourmis par nid, de 0 à 200.
3. Cliquez sur **Lancer la simulation**.
4. Réglez la **Vitesse**.

Les compteurs sont déjà remplis avec les effectifs de la carte. Pour les changer :

- restez appuyé sur **-** ou **+** pour faire défiler.
- faites Maj + clic pour avancer de 10 en 10.
- utilisez la molette.
- ou cliquez sur le nombre, tapez la valeur, puis appuyez sur Entrée.

Le bouton **Un pas** met en pause et avance de 0,5 seconde.

### Modifier le terrain

1. Si une partie tourne, cliquez sur **Arrêter**.
2. Choisissez **Salle**, **Nid** ou **Nourriture**.
3. Cliquez dans le vide pour poser l'élément.
4. Pour un tunnel, choisissez **Arête**.
5. Cliquez sur la salle de départ, puis sur la salle d'arrivée.

La case **Double sens** est cochée au départ. Décochez-la pour créer un tunnel à
sens unique. Une flèche montre alors le sens.

La simulation demande au moins un nid et une nourriture. Le programme ne
sauvegarde pas vos modifications.

### Commandes de la fenêtre 2D

| Commande | Effet |
|---|---|
| Clic droit ou molette enfoncée + glisser, flèches | déplacer la carte |
| Molette | zoomer autour de la souris |
| F | voir tout le terrain |
| D | ouvrir ou fermer la vue 3D |
| Entrée | lancer ou arrêter |
| Espace | mettre en pause ou reprendre |
| N | avancer d'un pas |
| + et - | changer la vitesse : pause, x0,25, x0,5, x0,75, puis x1 à x20 |
| A | poser de l'acide |
| Échap | annuler le tunnel en cours ou le mode acide |
| 1 à 5 | mettre une équipe en avant |
| 0 | montrer toutes les équipes |
| L | montrer ou cacher la légende |
| S | ouvrir ou fermer les statistiques |
| V | cacher les chemins dessinés |
| B | revoir le dernier bilan |
| C | laisser la dernière équipe continuer seule |

### Mettre une équipe en avant

Cliquez sur une équipe dans la partie **ÉQUIPES** du panneau. Les autres équipes
deviennent presque transparentes. Vous pouvez cocher plusieurs équipes. Si aucune
équipe n'est cochée, toutes sont nettes.

## La vue 3D

Pour l'ouvrir, cochez **Ouvrir aussi la vue 3D (Panda3D)** sur l'écran de départ.
Vous pouvez aussi appuyer sur D pendant une partie.

La fenêtre 3D montre la même partie que la fenêtre 2D. La fenêtre 2D calcule la
simulation. Si vous la mettez en pause, la vue 3D s'arrête aussi.

La fermer ne change pas la partie.

| Commande dans la fenêtre 3D | Effet |
|---|---|
| Clic gauche + glisser | tourner autour du terrain |
| Clic droit + glisser, flèches | se déplacer |
| Molette | zoomer |
| F | tout voir |
| 1 à 5 | suivre une fourmi de cette équipe |
| V | voir par les yeux de la fourmi suivie |
| Échap | arrêter de suivre |
| L | montrer ou cacher la légende |
| S | montrer ou cacher les statistiques |

La légende et les statistiques ont un bouton **Fermer**. Quand un panneau est
fermé, un bouton **Légende (L)** ou **Stats (S)** le rouvre.

Le bouton **Cartes** de la fenêtre 2D garde la même fenêtre 3D. Elle montre
ensuite la carte choisie.

**Statistiques en 3D.** Le panneau donne la comparaison décrite plus bas. Les trois
chemins sont dessinés sur le terrain. Les boutons changent le nid et la
destination.

**Suivre une fourmi.** La caméra se place derrière une fourmi prise au hasard.
Retapez le même chiffre pour suivre une autre fourmi. Une ligne en haut donne son
état. Si la fourmi meurt, la caméra passe à une autre.

La caméra glisse d'une position à l'autre (classe `Ressort`, `ui_3d/vue.py`).

**Vitesse d'affichage.** Elle dépend de la carte graphique. Avec une puce Intel
intégrée, la fenêtre 2D descend vers 10 images par seconde quand la 3D est ouverte.
Fermez la 3D pour retrouver une 2D fluide.

La 3D montre en plus :

- les phéromones comme une brume turquoise ou violette.
- l'acide comme un nuage vert qui grossit avec le taux.
- les fourmis intoxiquées avec un halo vert et des bulles.
- les fourmis bloquées avec un panneau « ! » jaune.
- les fourmis qui nagent dans les marécages.

## Le rendu Blender

Ce rendu est séparé de la fenêtre 2D. Il fait tourner sa propre partie, sans
voleuses. Il est testé avec Blender 5.3 sous Linux.

1. Installez Blender, une seule fois.

   ```bash
   flatpak install --user flathub org.blender.Blender
   ```

2. Depuis le dossier du projet, ouvrez Blender et construisez la fourmilière.

   ```bash
   flatpak run org.blender.Blender --python "$PWD/rendu_3d/blender_fourmiliere.py" -- --generer
   ```

3. Placez la souris sur la vue 3D et appuyez sur **N**.
4. Ouvrez l'onglet **Fourmilière**.
5. Cliquez sur **Lancer la simulation en direct**.

Gardez `"$PWD/` dans la commande. Le Blender de Flathub ne démarre pas dans le
dossier du projet.

Pour voir une autre carte, choisissez son fichier dans le champ **Fichier**. Puis
cliquez sur **Générer depuis le JSON**.

Le détail est dans [rendu_3d/LISEZMOI.md](rendu_3d/LISEZMOI.md).

## Les règles

### Les équipes

Chaque nid forme une équipe avec sa couleur. Les équipes partagent les salles de
nourriture. Chaque équipe a ses propres phéromones. Une fourmi dépose la
nourriture seulement dans son nid.

### Les types de fourmis

| Type | Poids | Allure en 2D | Travail |
|---|---|---|---|
| Exploratrice | 1 | abdomen rayé, antennes à bouts dorés | rapporte la nourriture au nid |
| Voleuse | 1,5 | tenue sombre, masque, sac sur le dos | vole la réserve des nids ennemis |
| Guerrière | 2 | grosse tête, mandibules, glande verte | pose de l'acide près des nids ennemis |
| Pompier | 3 | casque jaune, réservoir bleu | éteint l'acide |

Le poids donne la place qu'une fourmi prend dans une salle. Le corps porte la
couleur de l'équipe.

**Pompier.** Il va vers l'acide le plus proche et l'éteint, quelle que soit son
origine. Si l'acide touche son nid, il y court d'abord. Sans acide, il patrouille.

**Guerrière.** Elle attaque toutes les 5 à 20 secondes. Elle vise une salle proche
d'un nid ennemi qu'elle peut atteindre. Si le chemin est fermé, elle patrouille et
essaie plus tard.

**Voleuse.** Elle prend une unité dans la réserve d'un nid ennemi. Elle la rapporte
par le chemin le moins encombré.

**Fourmi bloquée.** Un « ! » jaune signale une fourmi sans passage. Un tunnel
plein, l'acide, des fleurs, un cadavre ou un sens unique peuvent la bloquer.

**Fourmi morte.** Son corps reste 30 secondes. Il garde sa place dans une salle.
Dans un tunnel, il bloque le passage.

### La nourriture

Une salle de nourriture contient un nombre d'unités, écrit sous elle. Quand elle
est vide, elle devient une salle normale.

1. Une exploratrice vide prend une unité dans la salle.
2. Elle rentre au nid et pose des phéromones violettes.
3. Elle dépose l'unité dans la **réserve** du nid.

La réserve compte la récolte. Elle ne nourrit pas les fourmis.

### La faim

Une fourmi a 300 points d'énergie. Chaque tunnel lui coûte sa longueur.

Au nid, une fourmi mange toujours, et c'est gratuit. Ailleurs, elle mange
seulement sous 90 points, quand elle arrive dans une salle :

1. Si la salle contient de la nourriture, elle en mange une unité.
2. Sinon, si elle porte une unité, elle la mange.

Sous 90 points, les pompiers, les guerrières et les voleuses rentrent au nid.
L'exploratrice ne rentre pas à cause de la faim. Si elle mange l'unité qu'elle
porte, elle repart en chercher une.

Une fourmi sans énergie meurt, sauf si elle peut manger dans la salle où elle arrive.

### Les phéromones

Seules les exploratrices posent et suivent des phéromones. Les autres fourmis
calculent leur chemin.

| Phéromone | Couleur | Posée par une exploratrice qui | Suivie par une exploratrice qui |
|---|---|---|---|
| Déplacement | turquoise | cherche de la nourriture | rentre mais a perdu son chemin |
| Nourriture | violet | rapporte de la nourriture | cherche de la nourriture |

Une exploratrice chargée remonte d'abord son propre chemin. Elle retient ce chemin
sans les boucles.

Une exploratrice chargée peut être enfermée entre deux salles, par exemple par
l'acide. Elle attend alors qu'un passage s'ouvre.

Dans chaque salle, elle choisit le tunnel où la phéromone est la plus forte. Elle
évite le demi-tour. Une fois sur dix, elle choisit au hasard pour découvrir
d'autres chemins.

Une phéromone perd la moitié de sa force en 10 secondes. Sous 0,05, elle
disparaît. La touche L affiche la légende des couleurs.

### L'acide

Pour en poser, cliquez sur **Acide**, puis sur une salle. Toutes les 5 secondes,
le taux monte. Au-delà de 60 %, l'acide gagne les voisins. Il avance jusqu'à ce
qu'un pompier l'éteigne.

L'acide intoxique les fourmis. Une fourmi intoxiquée verdit et fait des bulles. Une
dose trop forte la tue. Loin de l'acide, elle se remet lentement.

L'exploratrice et la voleuse n'entrent pas au-delà de 70 %. La guerrière résiste
mieux. Le pompier ne risque rien tant que son équipe joue.

### Les marécages

Un marécage a une capacité partagée par toutes les équipes. Elle est écrite
au-dessus de lui. Dedans :

- les fourmis marchent au hasard.
- elles ne posent pas de phéromones.
- les tunnels prennent deux fois plus de temps.
- l'acide n'entre pas.

Une exploratrice vide retient ses pas pour retrouver le nid. Une exploratrice
chargée ne les retient pas, sinon elle retournerait dans le marécage.

### Les fleurs

Une salle ou un tunnel peut porter `"accessibilite": "FLEURI"`. Les guerrières n'y
entrent pas. C'est l'équivalent du chemin PMR du sujet.

Chaque nid doit garder un accès sans fleurs. Sinon, ses guerrières ne peuvent plus
attaquer.

### La fin de la partie

1. Une équipe **perd** quand sa dernière exploratrice meurt.
2. Ses autres fourmis abandonnent. Elles errent et meurent en moins de 30 secondes.
3. Une équipe est **éliminée** quand sa dernière fourmi est morte.
4. La partie s'arrête quand il reste une seule équipe en vie.
5. La fenêtre de bilan s'ouvre.

Une fourmi qui abandonne ne travaille plus et ne mange plus. Un pompier perd alors
sa protection contre l'acide.

Le bilan donne la durée, les fourmis, les morts, la nourriture, les attaques et les
extinctions. **Voir la carte** ferme le bilan. **Nouvelle partie** remet le terrain
comme au départ.

**Continuer** (touche C) laisse la dernière équipe jouer seule. Sur une carte à un
seul nid, la partie va directement jusqu'à la mort de l'équipe. Une équipe lancée
sans exploratrice ne peut pas perdre.

## Les chemins

| Chemin | Qui | Coût d'un tunnel |
|---|---|---|
| Le plus court | pompiers, guerrières | longueur |
| Le moins encombré | voleuses | longueur × (1 + 3 × (occupation du tunnel + occupation de la salle)) |

Les deux utilisent Dijkstra (`deplacementDijkstra`, `model/fourmis.py`), en
O((N + A) log N). Le programme refait le calcul dans chaque salle. Les guerrières
évitent aussi les fleurs.

## Les statistiques

Le bouton **Statistiques** (touche S) répond à une question : les fourmis
trouvent-elles le bon chemin ? L'écran a trois onglets.

### Onglet Comparaison

Il compare trois méthodes pour aller d'un nid à une salle. Il fonctionne avant le
lancement et pendant la partie.

1. Choisissez le nid de départ.
2. Choisissez une destination : une salle de nourriture, ou **Salle lointaine au hasard**.
3. Attendez la fin de l'essai des fourmis. Il dure quelques secondes.

| Méthode | Comment elle trouve le chemin |
|---|---|
| Fourmis + phéromones | 25 exploratrices cherchent sur une copie du terrain, sans acide ni faim |
| Dijkstra : plus court | elle connaît toute la carte et additionne les longueurs |
| Dijkstra : moins encombré | elle ajoute le coût de la foule |

| Ligne du tableau | Sens |
|---|---|
| Longueur, tunnels, occupation | la qualité du chemin trouvé |
| Temps de calcul mesuré | le temps pris sur votre ordinateur |
| Complexité | O(T × d) pour les fourmis, O((N + A) log N) pour Dijkstra |
| Avec les chiffres | la formule remplie avec les valeurs de la carte |
| Opérations | le résultat de ce calcul |

N est le nombre de salles. A est le nombre de tunnels. T est le nombre de pas de
toutes les fourmis. d est le nombre moyen de tunnels regardés à chaque pas. Le
logarithme est en base 2.

La complexité donne un ordre de grandeur. Elle n'est pas un compte exact.

L'essai des fourmis s'arrête après 150 arrivées, ou après 600 secondes simulées.
Leur chemin est le plus pris lors des 30 dernières arrivées, sans les boucles.

### Onglet Toutes les cartes

Il montre comment le travail grandit avec la taille de la carte. Pour chaque carte
du dossier `data`, il lance 7 essais. Chaque essai va du premier nid à sa
nourriture la plus éloignée. Le tableau et les barres donnent les valeurs
médianes.

Le calcul commence à l'ouverture de l'onglet. Il dure moins d'une minute. Il se
met en pause quand vous quittez l'onglet. Les chiffres changent un peu d'une fois
à l'autre, car les fourmis marchent en partie au hasard.

| Colonne | Sens |
|---|---|
| Dijkstra | (N + A) × log2 N |
| Fourmis : 1re arrivée | T × d jusqu'à la première fourmi arrivée |
| Fourmis : essai entier | T × d pour tout l'essai |
| Rapport | essai entier ÷ Dijkstra |
| Chemin en plus | la longueur en trop du chemin des fourmis |
| Arrivées | le nombre d'arrivées pendant l'essai |

Le rapport baisse sur la grande carte, mais ce n'est pas une preuve. L'essai est
coupé à 600 secondes simulées, avec peu d'arrivées.

### Onglet Allers de la partie

Il mesure les trajets de la partie en cours. Une étape est un tunnel traversé.

1. Lancez la simulation.
2. Choisissez une équipe en haut.
3. Choisissez une salle de nourriture à gauche, avec la souris ou les flèches haut et bas.

| Partie | Ce qu'elle montre |
|---|---|
| Étapes des fourmis | la moyenne des 20 derniers allers, détours compris |
| Le moins possible | le chemin avec le moins de tunnels |
| Efficacité | le moins possible ÷ les étapes des fourmis |
| Allers mesurés | le nombre d'allers et le meilleur |
| Barres | les étapes de chaque méthode : fourmis, phéromones, parcours en largeur, Dijkstra, Kruskal, moins encombré |
| Courbe | les étapes de chaque aller, pour voir les fourmis apprendre |

**Voir sur la carte** dessine les chemins sur le terrain.

Sur la carte des trois royaumes, beaucoup de chemins de même longueur mènent au
grand grenier. Les phéromones en choisissent un.

## Les effectifs conseillés

Ces effectifs viennent d'environ 900 parties jouées sans affichage. Les huit
meilleures combinaisons de chaque carte ont été rejouées huit fois.

| Carte | Exploratrices | Pompiers | Guerrières | Voleuses | Durée moyenne simulée |
|---|---|---|---|---|---|
| Les trois royaumes | 25 | 4 | 8 | 4 | 19 min |
| Le grand terrain | 25 | 2 | 8 | 4 | 9 min |
| Petit exemple | 8 | 1 | 0 | 0 | la partie ne finit pas |

Ces tests ont été faits avant les corrections des allers-retours.

Les tests montrent que :

- il faut 6 à 8 guerrières par nid pour que l'acide tue.
- 2 pompiers suffisent à deux équipes, 4 à trois équipes.
- il faut 18 à 25 exploratrices.
- 2 à 4 voleuses suffisent.

## Les fichiers

```
main.py                           point de départ
test_chargement.py                teste la lecture du JSON
data/                             les trois cartes
model/                            les salles, les tunnels et le graphe
model/fourmis.py                  ce que toutes les fourmis savent faire
model/exploratrice.py             la fourmi qui rapporte la nourriture
model/pompier.py                  la fourmi qui éteint l'acide
model/guerriere.py                la fourmi qui pose l'acide
model/voleuse.py                  la fourmi qui vole les réserves
model/marecage.py                 la zone de marécage
model/statistiques.py             les chiffres d'une équipe
simulation/moteur_simulation.py   fait avancer la partie
simulation/bilan.py               le bilan de fin
simulation/analyse_chemins.py     les comparaisons de chemins
simulation/duel.py                fourmis contre Dijkstra
simulation/etude_cartes.py        le même essai sur chaque carte
ui_pygame/lanceur.py              ouvre la fenêtre 2D
ui_pygame/accueil.py              le choix de la carte
ui_pygame/application.py          le panneau, la carte, la souris et le clavier
ui_pygame/ecran_stats.py          l'écran de statistiques
ui_pygame/onglet_duel.py          l'onglet Comparaison
ui_pygame/onglet_cartes.py        l'onglet Toutes les cartes
ui_pygame/legende.py              la légende
ui_pygame/sprites.py              le dessin des fourmis
ui_pygame/decor.py                les tunnels, salles, nids, fleurs et pontons
ui_pygame/effets.py               l'eau, les phéromones, l'acide et la nourriture
ui_pygame/widgets.py              les boutons et les compteurs
ui_pygame/fenetre_bilan.py        la fenêtre de bilan
ui_3d/vue.py                      la fenêtre 3D
ui_3d/diorama.py                  le décor 3D
ui_3d/maillages.py                les formes envoyées à Panda3D
ui_3d/formes.py                   les formes de base
ui_3d/brume.py                    la brume, avec un shader GLSL
ui_3d/fourmis_3d.py               les fourmis en 3D
ui_3d/panneau_stats.py            les statistiques dans la vue 3D
rendu_3d/                         le rendu Blender et le calcul du relief
```

## Les limites

Le programme ne sauvegarde pas les modifications du terrain.
Une fourmi reste bloquée dans une salle sans tunnel de sortie.
