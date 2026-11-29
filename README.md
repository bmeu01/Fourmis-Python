# Simulation de fourmilière (version Python)

Copie en Python du projet Java `einkaufcentrum`, au même stade d'avancement (29/11/2026).

## Lancer

Depuis ce dossier :

```powershell
python main.py
```

Aucune installation : la fenêtre utilise `tkinter`, fourni avec Python.

## Utiliser

Le graphe vient d'un fichier JSON : par défaut `data/graphe_exemple.json`.
Pour en charger un autre : `python main.py chemin/vers/graphe.json`.

**Lancer Simulation** est actif si le graphe contient un nid et une nourriture.
Les fourmis ne sont pas encore démarrées.

> Les sections ci-dessous décrivent l'état au moment du portage depuis Java.

## Organisation

| Fichier Python | Fichier Java d'origine |
|---|---|
| `main.py` | `App.java` |
| `model/enums.py` | `GameState`, `Statut`, `TypeFourmis`, `TypeSalle` |
| `model/racine.py` | `Racine.java` |
| `model/noeud.py` | `Noeud.java` |
| `model/arete.py` | `Arete.java` |
| `model/nid.py` | `Nid.java` |
| `model/nourriture.py` | `Nourriture.java` |
| `model/fourmis.py` | `Fourmis.java` |
| `model/graph.py` | `Graph.java` |
| `simulation/moteur_simulation.py` | `MoteurSimulation.java` |
| `ui/graphe_view.py` | `GrapheView.java` |

Les fichiers `__init__.py` indiquent à Python que le dossier contient du code à importer.

## Ce qui a été retiré ou simplifié

- `pom.xml`, `module-info.java`, `run_maven_generic.sh`, les fichiers Eclipse, `target/` et
  l'ancien README (installation de Java) : ils ne servent qu'à Java.
- Les getters et setters simples : en Python, on écrit directement `noeud.aretes`.
- Les doublons `getType` / `setType` de `Noeud` et le `super()` inutile de `Graph`.
- Les doubles constructeurs : remplacés par des valeurs par défaut.
- Les quatre fichiers d'`enum` : regroupés dans `enums.py`.
- Dans l'interface, les quatre boutons de mode partagent la méthode `_choisir_mode`, et le message
  est affiché sous les boutons.

## Avancement

| Fonction | État |
|---|---|
| Fenêtre, boutons, dessin des nœuds et des arêtes | ✅ |
| Classes de données | ✅ |
| Ranger chaque arête dans son nœud de départ | ❌ `model/graph.py` |
| Démarrer la simulation au clic | ❌ `ui/graphe_view.py` |
| Remplir la liste des nids | ❌ `ui/graphe_view.py` et `model/graph.py` |
| Créer la liste des fourmis | ❌ `model/graph.py` |
| Créer les fourmis | 🟡 code écrit, bloqué par les trois lignes précédentes |
| Tick et minuteur | ❌ |
| Dessin des fourmis et sens des arêtes | ❌ |

Les endroits à compléter sont marqués `TODO` dans le code.

## Points à corriger (repris tels quels du Java)

Ils sont marqués `À CORRIGER` ou `À REVOIR` dans le code.

- `Fourmis.changer_position` : depuis une arête, la fourmi peut revenir au départ.
- `Arete.get_autre_noeud` : parcourt une arête dans les deux sens.
- `Arete.__init__` : n'est refusée que si les deux nœuds manquent.

## Feuille de route

1. **Édition du graphe et des entités**
   - Choisir le type de nœud au placement (nid équipe 1, nid équipe 2, nourriture, salle vide).
   - Ajouter les fourmis (nombre par équipe, apparition sur les nids, affichage).
2. **Sauvegarde et chargement (JSON)**, avec le module `json` fourni avec Python
   - Sauvegarder le graphe (nœuds, types, arêtes) à la fermeture ou avec un bouton.
   - Charger au démarrage un terrain par défaut ou sauvegardé.
3. **Moteur de simulation**
   - Boucle de simulation (avec `after` de tkinter).
   - Déplacer les fourmis de nœud en nœud par les arêtes.
   - Choix du chemin : suivre les phéromones (X %) ou explorer au hasard (Y %) selon le rôle.
   - Trois phéromones par équipe : vers le nid, vers la nourriture, plus de nourriture.
   - Évaporation progressive des phéromones à chaque tour.
   - Faim : perte d'énergie à chaque déplacement, mort à 0, ravitaillement si la fourmi porte de la
     nourriture ou atteint son nid.
   - Créer une fourmi quand le stock de nourriture du nid dépasse un seuil.
   - Alerte : une phéromone ennemie croisée attire les guerrières.
   - Respecter la capacité et l'accessibilité des nœuds et des arêtes, sans blocage entre fourmis.
4. **Finitions de l'interface**
   - Écran d'accueil (Jouer, Paramètres pour les taux et le nombre de fourmis).
