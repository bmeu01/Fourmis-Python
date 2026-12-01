# Une fourmilière simulée en Python

Ce projet dessine une fourmilière et fait marcher des fourmis dedans.
Il suffit de Python 3 avec `tkinter`. Il n'y a rien d'autre à installer.

## Lancer

```bash
python main.py
```

Sous Linux, utilisez au besoin `/usr/bin/python3 main.py`.

Le graphe par défaut contient 54 noeuds. Pour ouvrir le petit exemple :

```bash
python main.py data/graphe_exemple.json
```

La même commande ouvre n'importe quel autre fichier JSON.

## Utiliser

1. Choisissez **Salle**, **Nid** ou **Nourriture** puis cliquez dans le vide.
2. Choisissez **Arête** puis cliquez sur le départ et sur l'arrivée.
3. Réglez le nombre de fourmis par nid, de 1 à 100.
4. Cliquez sur **Lancer Simulation**.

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

## Les fichiers

```
main.py                           ouvre la fenêtre
test_chargement.py                teste la lecture du JSON
data/graphe_grand.json            le graphe ouvert par défaut
data/graphe_exemple.json          un petit graphe utilisé par le test
model/                            les noeuds, les arêtes et les fourmis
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
Toutes les équipes partagent les mêmes phéromones.
Une fourmi reste bloquée sur un noeud sans arête de sortie.
