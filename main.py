"""Point d'entrée de la simulation de fourmilière.

Lancer avec : python main.py
"""

import tkinter as tk

from model.enums import GameState
from model.graph import Graph
from ui.graphe_view import GrapheView


def main():
    # TODO : lire les fichiers et créer les objets (noeuds et arêtes du graphe)
    graph = Graph()
    state = GameState.MENU

    fenetre = tk.Tk()
    fenetre.title("Simulation Fourmilière")
    fenetre.geometry("900x600")

    vue = GrapheView(fenetre, graph, state)
    vue.pack(fill=tk.BOTH, expand=True)

    fenetre.mainloop()
    # TODO : à la fermeture, sauvegarder la carte et arrêter la simulation


if __name__ == "__main__":
    main()
