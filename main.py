"""Point d'entrée de la simulation de fourmilière.

Lancer avec le graphe d'exemple : python main.py
Lancer avec un autre graphe :     python main.py chemin/vers/graphe.json
"""

import sys
import tkinter as tk
from pathlib import Path

from model.chargement import charger_json
from model.enums import GameState
from ui.graphe_view import GrapheView

# Chemin calculé à partir de ce fichier : fonctionne depuis n'importe quel dossier
GRAPHE_PAR_DEFAUT = Path(__file__).parent / "data" / "graphe_exemple.json"


def main():
    # sys.argv contient ce qui est écrit après "python" : ["main.py", "fichier.json"]
    chemin = sys.argv[1] if len(sys.argv) > 1 else GRAPHE_PAR_DEFAUT
    graph, positions = charger_json(chemin)
    state = GameState.MENU

    fenetre = tk.Tk()
    fenetre.title("Simulation Fourmilière")
    fenetre.geometry("900x600")

    vue = GrapheView(fenetre, graph, positions, state)
    vue.pack(fill=tk.BOTH, expand=True)

    fenetre.mainloop()
    # TODO : à la fermeture, sauvegarder la carte et arrêter la simulation


if __name__ == "__main__":
    main()
