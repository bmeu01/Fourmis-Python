"""Point d'entrée de la simulation de fourmilière.

Choisir la carte à l'écran :   python main.py
Ouvrir directement un graphe : python main.py chemin/vers/graphe.json
Avec la vue 3D (Panda3D) :     python main.py --3d   (ou la case à cocher de l'accueil)
Ancienne fenêtre tkinter :     python main.py --tk
"""

import shutil
import subprocess
import sys
from pathlib import Path

from model.chargement import charger_json
from model.enums import GameState

# Le chemin part de ce fichier : le programme marche depuis n'importe quel dossier
GRAPHE_PAR_DEFAUT = Path(__file__).parent / "data" / "graphe_grand.json"


def lancer_pygame(chemin=None, avec_3d=False):
    from ui_pygame.lanceur import lancer

    lancer(chemin, avec_3d)


def lancer_tkinter(graph, positions):
    import tkinter as tk

    from ui.graphe_view import GrapheView

    fenetre = tk.Tk()
    fenetre.title("Simulation Fourmilière")
    fenetre.geometry("1280x800")
    try:
        fenetre.state("zoomed")  # plein écran sous Windows : le terrain est grand
    except tk.TclError:
        pass  # les autres systèmes gardent 1280 x 800
    vue = GrapheView(fenetre, graph, positions, GameState.MENU)
    vue.pack(fill=tk.BOTH, expand=True)
    fenetre.mainloop()


def pygame_disponible(python):
    """True si cet interpréteur Python sait importer pygame."""
    try:
        resultat = subprocess.run(
            [*python, "-c", "import pygame"], capture_output=True, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return resultat.returncode == 0


def relancer_avec_pygame():
    """Relance ce programme avec un autre Python de l'ordinateur qui a pygame.

    Plusieurs Python peuvent être installés (par exemple celui de MSYS2, utilisé
    par certains éditeurs). Renvoie False si aucun n'a pygame.
    """
    candidats = []
    if shutil.which("py"):
        candidats.append(["py", "-3"])  # le lanceur Python officiel de Windows
    for nom in ("python", "python3"):
        chemin = shutil.which(nom)
        if chemin and Path(chemin).resolve() != Path(sys.executable).resolve():
            candidats.append([chemin])
    for python in candidats:
        if pygame_disponible(python):
            print(f"pygame manque pour {sys.executable} : relance avec {' '.join(python)}")
            sys.exit(subprocess.run([*python, *sys.argv]).returncode)
    return False


def main():
    # sys.argv contient les mots écrits après "python", par exemple
    # ["main.py", "fichier.json", "--tk"]
    options = [a for a in sys.argv[1:] if a.startswith("--")]
    fichiers = [a for a in sys.argv[1:] if not a.startswith("--")]
    chemin = fichiers[0] if fichiers else None

    if "--tk" in options:
        lancer_tkinter(*charger_json(chemin or GRAPHE_PAR_DEFAUT))
        return
    try:
        import pygame  # noqa: F401
    except ImportError:
        relancer_avec_pygame()
        print(f"pygame-ce n'est pas installé pour ce Python : {sys.executable}")
        print(f'Installez-le avec :  "{sys.executable}" -m pip install pygame-ce')
        print("(ou lancez l'ancienne fenêtre avec : python main.py --tk)")
        sys.exit(1)
    lancer_pygame(chemin, "--3d" in options)


# Ce test est vrai seulement si ce fichier est lancé directement
if __name__ == "__main__":
    main()
