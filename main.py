"""Point d'entrée de la simulation de fourmilière.

Lancer avec le grand graphe :  python main.py
Lancer avec un autre graphe :  python main.py chemin/vers/graphe.json
"""

import sys
import tkinter as tk
from pathlib import Path

from model.chargement import charger_json
from model.enums import GameState
from ui.graphe_view import GrapheView

# Le chemin part de ce fichier : le programme marche depuis n'importe quel dossier
GRAPHE_PAR_DEFAUT = Path(__file__).parent / "data" / "graphe_grand.json"


def main():
    # sys.argv contient les mots écrits après "python", par exemple
    # ["main.py", "fichier.json"]
    chemin = sys.argv[1] if len(sys.argv) > 1 else GRAPHE_PAR_DEFAUT
    graph, positions = charger_json(chemin)

    fenetre = tk.Tk()
    fenetre.title("Simulation Fourmilière")
    fenetre.geometry("1280x800")
    try:
        fenetre.state("zoomed")  # plein écran sous Windows : le terrain est grand
    except tk.TclError:
        pass  # les autres systèmes gardent 1280 x 800

    vue = GrapheView(fenetre, graph, positions, GameState.MENU)
    vue.pack(fill=tk.BOTH, expand=True)

    # mainloop attend les actions de l'utilisateur jusqu'à la fermeture
    fenetre.mainloop()
    # TODO : à la fermeture, sauvegarder la carte et arrêter la simulation


# Ce test est vrai seulement si ce fichier est lancé directement
if __name__ == "__main__":
    main()
