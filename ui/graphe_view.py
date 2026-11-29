import tkinter as tk

from model.nid import Nid
from model.nourriture import Nourriture
from simulation.moteur_simulation import MoteurSimulation

NOIR_FOND = "#222222"
BLEU = "#6495ED"
BLANC = "#FFFFFF"
ROUGE = "#DC143C"
OR = "#FFD700"
VERT = "#32CD32"
VERT_FONCE = "#006400"
GRIS_CLAIR = "#D3D3D3"


class GrapheView(tk.Frame):
    """Affiche un graphe déjà rempli et permet de lancer la simulation."""

    def __init__(self, parent, graph, positions, state):
        super().__init__(parent)
        self.graph = graph
        self.positions = positions  # {noeud: (x, y)}
        self.game_state = state

        self._construire_fenetre()
        self._afficher_graphe()
        self._actualiser_etat()

    def _construire_fenetre(self):
        barre_haut = tk.Frame(self, padx=10, pady=10)
        barre_haut.pack(side=tk.TOP, fill=tk.X)

        self.btn_start = tk.Button(
            barre_haut, text="Lancer Simulation", command=self._lancer_simulation
        )
        self.btn_start.pack(side=tk.LEFT, padx=(0, 10))

        self.texte_info = tk.Label(barre_haut, anchor="w")
        self.texte_info.pack(side=tk.LEFT, fill=tk.X)

        self.zone_dessin = tk.Canvas(self, bg=NOIR_FOND, highlightthickness=0)
        self.zone_dessin.pack(fill=tk.BOTH, expand=True)

    def _afficher_graphe(self):
        # Les arêtes d'abord : les cercles dessinés ensuite passent par-dessus
        for arete in self.graph.aretes:
            self._dessiner_arete(arete)

        for noeud in self.graph.noeuds:
            self._dessiner_noeud(noeud)

    def _dessiner_arete(self, arete):
        x1, y1 = self.positions[arete.depart]
        x2, y2 = self.positions[arete.arrive]
        self.zone_dessin.create_line(x1, y1, x2, y2, fill=GRIS_CLAIR, width=2)

    def _dessiner_noeud(self, noeud):
        if isinstance(noeud, Nid):
            rayon, fond, bordure, epaisseur = 18, ROUGE, OR, 3
        elif isinstance(noeud, Nourriture):
            rayon, fond, bordure, epaisseur = 17, VERT, VERT_FONCE, 3
        else:
            rayon, fond, bordure, epaisseur = 15, BLEU, BLANC, 2

        # Tkinter dessine un cercle à partir de deux coins opposés
        x, y = self.positions[noeud]
        self.zone_dessin.create_oval(
            x - rayon,
            y - rayon,
            x + rayon,
            y + rayon,
            fill=fond,
            outline=bordure,
            width=epaisseur,
        )

    def _actualiser_etat(self):
        # La simulation a besoin d'au moins un nid et une nourriture
        a_un_nid = len(self.graph.nids) > 0
        a_de_la_nourriture = any(isinstance(n, Nourriture) for n in self.graph.noeuds)

        if a_un_nid and a_de_la_nourriture:
            self.btn_start.config(state=tk.NORMAL)
            self.texte_info.config(text="Graphe chargé (Prêt à lancer !)")
        else:
            self.btn_start.config(state=tk.DISABLED)
            self.texte_info.config(text="Il manque un nid ou de la nourriture dans le JSON")

    def _lancer_simulation(self):
        self.btn_start.config(state=tk.DISABLED)
        self.texte_info.config(text="Simulation en cours...")

        MoteurSimulation(self.graph, self.game_state)
        # TODO : le moteur est créé, mais la simulation n'est pas encore démarrée
