# Une fourmilière simulée en Python

Ce projet dessine une fourmilière et fait marcher des fourmis dedans.
Il suffit de Python 3 avec `tkinter`. Il n'y a rien d'autre à installer.

## Lancer

```bash
python main.py
```

Sous Linux, utilisez au besoin `/usr/bin/python3 main.py`.

Pour ouvrir un autre graphe :

```bash
python main.py chemin/vers/graphe.json
```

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

## Les fichiers

```
main.py                           ouvre la fenêtre
test_chargement.py                teste la lecture du JSON
data/graphe_exemple.json          le graphe de départ
model/                            les noeuds, les arêtes et les fourmis
simulation/moteur_simulation.py   fait avancer les fourmis
ui/graphe_view.py                 la fenêtre et la modification du graphe
ui/sprite_fourmi.py               le dessin d'une fourmi
```

## Tester

```bash
python test_chargement.py
```

## Les limites

Les ajouts faits dans la fenêtre ne sont pas sauvegardés.
Les fourmis choisissent leur chemin au hasard. Elles ne suivent pas encore de phéromones.
Une fourmi reste bloquée sur un noeud sans arête de sortie.
