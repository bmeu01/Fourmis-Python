# Une fourmilière simulée en Python

Ce projet dessine une fourmilière et fait marcher des fourmis dedans.
L'affichage utilise `pygame-ce`, plus fluide et plus joli que `tkinter`.

## Installer puis lancer

```bash
python -m pip install -r requirements.txt
python main.py
```

L'ancienne fenêtre `tkinter` existe toujours, sans rien à installer :

```bash
python main.py --tk
```

`python main.py` ouvre toujours la fenêtre pygame. Si le Python utilisé n'a pas
`pygame-ce` (par exemple celui de MSYS2 qu'utilisent certains éditeurs), le
programme se relance tout seul avec un autre Python de l'ordinateur qui l'a. S'il
n'en trouve aucun, il affiche la commande d'installation.

Sous Linux, utilisez au besoin:
```
/usr/bin/python3 main.py
```

Le graphe par défaut contient 54 noeuds. Pour ouvrir le petit exemple :

```bash
python main.py data/graphe_exemple.json
```

La même commande ouvre n'importe quel autre fichier JSON.

## Utiliser

1. Choisissez **Salle**, **Nid** ou **Nourriture** puis cliquez dans le vide.
2. Choisissez **Arête** puis cliquez sur le départ et sur l'arrivée.
3. Réglez le nombre de fourmis de chaque type par nid, de 0 à 100
   (Maj + clic : de 10 en 10, ou la molette sur le compteur).
4. Cliquez sur **Lancer la simulation**.
5. Réglez la **Vitesse** de 0 à 20. **Pause** arrête le temps.
6. **Un pas** met en pause puis avance la simulation de 0,5 seconde à chaque clic.

| Commande | Effet |
|---|---|
| clic droit (ou molette enfoncée) + glisser, flèches | déplacer la carte |
| molette sur la carte | zoomer autour de la souris |
| F | voir tout le terrain |
| Espace | pause / reprendre |
| N | un pas |
| Entrée | lancer / arrêter |
| A | poser de l'acide |
| + / - | vitesse |
| Échap | annuler la galerie en cours ou le mode acide |

La case **Double sens** est cochée au départ. Décochez la pour créer une arête à
sens unique. Une flèche montre alors le sens.

Dans un fichier JSON une arête est à double sens. Ajoutez `"double_sens": false`
pour la limiter au sens du départ vers l'arrivée.

La simulation demande au moins un nid et une nourriture. Pour modifier le graphe
pendant qu'elle tourne, cliquez d'abord sur **Arrêter Simulation**.

## Les phéromones

| Type | Posée par une fourmi qui | Suivie par une fourmi qui | Couleur |
|---|---|---|---|
| Déplacement | cherche de la nourriture | rentre sans retrouver son chemin | turquoise |
| Nourriture | rentre au nid avec de la nourriture | cherche de la nourriture | violet |

Une fourmi chargée remonte son propre chemin jusqu'au nid. Les autres prennent le
plus souvent la trace la plus forte. Une fois sur dix elles choisissent au hasard.
Chaque trace perd la moitié de sa force en 10 secondes.

## Les équipes

Chaque nid forme une équipe avec sa couleur. Ajoutez un nid pour ajouter une
équipe. Les équipes partagent la nourriture mais pas leurs phéromones. Une fourmi
rapporte et mange seulement dans son propre nid.

## Les types de fourmis

| Type | Poids | Son allure | Ce qu'elle fait |
|---|---|---|---|
| Exploratrice | 1 | fine, abdomen rayé, longues antennes à bouts dorés | cherche la nourriture et la rapporte à la réserve du nid |
| Voleuse | 1,5 | tenue sombre, masque de bandit, sac de butin sur le dos | vole la réserve des nids ennemis par le chemin le moins encombré |
| Guerrière | 2 | grosse tête, mandibules en faucille, épines, glande à acide verte | pose de l'acide près des nids ennemis |
| Pompier | 3 | casque jaune, réservoir d'eau bleu et tuyau | éteint l'acide à moins de 4 noeuds de son nid ; accourt au nid si le nid est touché |

Le corps prend la couleur de l'équipe. Une fourmi chargée tient une graine verte
(la voleuse la met dans son sac, qui gonfle). Une fourmi intoxiquée verdit et fait
des bulles ; une morte devient grise, pattes repliées.

Chaque fourmi est dessinée un peu plus grosse quand son poids augmente : 15 % de
plus par unité de poids. Le poids compte aussi dans la place prise dans une salle.

Tant qu'elles n'ont pas d'attaque ou d'acide à traiter, les guerrières et les
pompiers patrouillent au hasard sans faire demi-tour. La glande de la guerrière
s'éteint après l'attaque.

**Alerte au nid** : dès qu'il y a de l'acide sur un nid, tous les pompiers de cette
équipe laissent le reste et y vont par le plus court chemin.

**Zone de défense** : un pompier éteint seulement l'acide à moins de 4 noeuds
(3 arêtes au plus) de son nid. Il éteint tout, même l'acide posé par une équipière.
Plus loin, il laisse faire et patrouille.

**Abandon** : le pompier ne meurt jamais de l'acide, seulement de faim. Mais si les
pompiers sont les seuls survivants de leur équipe, ils abandonnent : ils perdent
leur casque et leur réservoir, n'éteignent plus, ne mangent plus et l'acide les intoxique. Ils
errent jusqu'à en mourir.

Une guerrière attaque toutes les 5 à 20 secondes, si elle a assez d'énergie pour
traverser le terrain.

Sous chaque nid, **réserve** compte la nourriture rapportée. Les voleuses ennemies
y prennent une unité à la fois.

## Les trois chemins

| Chemin | Qui | Coût d'un tunnel |
|---|---|---|
| Le plus court | pompiers, guerrières, retour au nid | longueur |
| Le moins encombré | voleuses | longueur × (1 + 3 × (occupation du tunnel + occupation de la salle)) |
| Accessible | guerrières | longueur, sans les salles et tunnels fleuris |

Les trois utilisent Dijkstra (`deplacementDijkstra` dans `model/fourmis.py`), en
O((N + A) log N). Le calcul est refait à chaque salle, donc un lieu qui se remplit
ou devient trop acide est évité tout de suite.

## Les zones fleuries

Une salle ou un tunnel avec `"accessibilite": "FLEURI"` est couvert de fleurs. Les
guerrières n'y entrent pas : elles piétineraient les fleurs. Les autres fourmis
y passent normalement. C'est l'équivalent du chemin PMR du sujet.

Les fleurs ne doivent jamais couper un nid du reste du terrain : chaque nid garde
un accès sans fleurs, sinon ses guerrières ne pourraient plus attaquer.

## Le marécage

Au milieu du terrain, il relie les deux camps. Toutes les équipes partagent sa
capacité. Dedans, les fourmis marchent au hasard, sans poser de phéromone, et
traversent les tunnels deux fois moins vite. L'acide n'y entre jamais.

## La nourriture et la faim

Une source affiche le nombre d'unités qui restent avec un arc autour d'elle.
Une source vide devient une salle normale. Une fourmi chargée porte une miette verte.

Chaque arête coûte à la fourmi autant d'énergie que sa longueur. Sans énergie,
elle meurt. Une fourmi mange à son nid. Quand elle a faim, elle mange aussi à une
source ou elle mange la nourriture qu'elle transporte.

## L'acide

Cliquez sur **Poser de l'acide** puis sur un noeud, avant ou pendant la simulation.
Toutes les 5 secondes de simulation, le taux monte. Au-delà de 60 %, l'acide
gagne les voisins. Il avance ainsi de noeud en noeud jusqu'à ce qu'un pompier
l'éteigne.

Une exploratrice n'entre plus là où le taux dépasse 70 %. En dessous, l'acide
l'intoxique peu à peu. Une fourmi intoxiquée vire au vert avec des bulles. Elle
meurt quand la dose est trop forte. Loin de l'acide, elle se remet lentement.
La guerrière résiste mieux et le pompier ne risque rien.

## Les fichiers

```
main.py                           ouvre la fenêtre
test_chargement.py                teste la lecture du JSON
data/graphe_grand.json            le graphe ouvert par défaut
data/graphe_exemple.json          un petit graphe utilisé par le test
model/                            les noeuds, les arêtes et le graphe
model/fourmis.py                  ce que toutes les fourmis savent faire
model/exploratrice.py             la fourmi qui rapporte la nourriture
model/pompier.py                  la fourmi qui éteint l'acide
model/guerriere.py                la fourmi qui pose de l'acide
model/voleuse.py                  la fourmi qui vole les réserves ennemies
model/marecage.py                 la zone partagée au milieu du terrain
simulation/moteur_simulation.py   fait avancer les fourmis
ui_pygame/application.py          la fenêtre pygame : panneau, carte, souris, clavier
ui_pygame/sprites.py              le dessin des quatre styles de fourmis
ui_pygame/decor.py                galeries, salles, nids, fleurs, pontons
ui_pygame/effets.py               eau, phéromones, acide, nourriture, réserves
ui_pygame/widgets.py              boutons, compteurs et curseur
ui/                               l'ancienne fenêtre tkinter (python main.py --tk)
```

## Tester

```bash
python test_chargement.py
```

## Les limites

Les ajouts faits dans la fenêtre ne sont pas sauvegardés.
Une fourmi reste bloquée sur un noeud sans arête de sortie.
