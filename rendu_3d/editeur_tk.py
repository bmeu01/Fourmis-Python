"""Lance l'éditeur habituel avec un bouton « Exporter pour Blender ».

Depuis le dossier du projet :
    python rendu_3d/editeur_tk.py                    (grand graphe)
    python rendu_3d/editeur_tk.py autre_graphe.json

Ajoute ou retire des salles et des tunnels à la souris, puis clique sur
« Exporter pour Blender ». Le graphe est écrit dans rendu_3d/graphe_blender.json,
le fichier que Blender lit par défaut.
"""

import sys
import tkinter as tk
from pathlib import Path

DOSSIER_PROJET = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DOSSIER_PROJET))

from model.chargement import charger_json  # noqa: E402
from model.enums import GameState  # noqa: E402
from rendu_3d.sauvegarde import ecrire_json, graphe_vers_dict  # noqa: E402
from ui.graphe_view import GrapheView  # noqa: E402

FICHIER_EXPORT = Path(__file__).resolve().parent / "graphe_blender.json"


def main():
    if len(sys.argv) > 1:
        chemin = Path(sys.argv[1])
    elif FICHIER_EXPORT.exists():
        chemin = FICHIER_EXPORT  # on reprend la dernière version exportée
    else:
        chemin = DOSSIER_PROJET / "data" / "graphe_grand.json"
    graph, positions = charger_json(chemin)

    fenetre = tk.Tk()
    fenetre.title(f"Simulation Fourmilière : édition pour Blender ({chemin.name})")
    fenetre.geometry("1280x840")

    barre = tk.Frame(fenetre, padx=10, pady=4, bg="#3a2a1a")
    barre.pack(side=tk.TOP, fill=tk.X)
    message = tk.Label(barre, bg="#3a2a1a", fg="white", anchor="w")

    vue = GrapheView(fenetre, graph, positions, GameState.MENU)

    def exporter():
        ecrire_json(graphe_vers_dict(vue.graph, vue.positions), FICHIER_EXPORT)
        message.config(
            text=f"Exporté : {len(vue.graph.noeuds)} salles, "
            f"{len(vue.graph.aretes)} tunnels -> {FICHIER_EXPORT.name}. "
            "Dans Blender : Fourmilière > Générer."
        )

    tk.Button(barre, text="Exporter pour Blender", command=exporter).pack(side=tk.LEFT)
    message.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)

    vue.pack(fill=tk.BOTH, expand=True)
    fenetre.mainloop()


if __name__ == "__main__":
    main()
