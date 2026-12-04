# Une fourmilière simulée en Python

Ce projet dessine une fourmilière et fait marcher des fourmis dedans.
Il suffit de Python 3 avec `tkinter`. Il n'y a rien d'autre à installer.

## Lancer

```bash
python main.py
```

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
3. Réglez le nombre de fourmis de chaque type par nid, de 0 à 100.
4. Cliquez sur **Lancer Simulation**.
5. Réglez la **Vitesse** de 0 à 20. La position 0 met en pause.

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

| Type | Repère | Ce qu'elle fait |
|---|---|---|
| Exploratrice | petite | cherche la nourriture et la rapporte |
| Pompier | grande avec un point bleu | va vers l'acide et l'éteint |
| Guerrière | grande avec un point vert | pose de l'acide près des nids ennemis |

La guerrière perd son point vert après l'attaque. Elle retourne alors se
recharger à son nid. Avec un seul nid, elle reste chez elle.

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
simulation/moteur_simulation.py   fait avancer les fourmis
ui/graphe_view.py                 les boutons et la modification du graphe
ui/dessin_graphe.py               le dessin du graphe et des phéromones
ui/sprite_fourmi.py               le dessin d'une fourmi
```

## Tester

```bash
python test_chargement.py
```

## Les limites

Les ajouts faits dans la fenêtre ne sont pas sauvegardés.
Une fourmi reste bloquée sur un noeud sans arête de sortie.
