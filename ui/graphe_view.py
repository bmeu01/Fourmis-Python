import tkinter as tk

from model.arete import Arete
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture
from simulation.moteur_simulation import MoteurSimulation

MODE_AUCUN = 0
MODE_NOEUD = 1
MODE_ARETE = 2
MODE_NID = 3
MODE_NOURRITURE = 4

NOIR_FOND = "#222222"
BLEU = "#6495ED"
BLANC = "#FFFFFF"
ROUGE = "#DC143C"
OR = "#FFD700"
VERT = "#32CD32"
VERT_FONCE = "#006400"
GRIS_CLAIR = "#D3D3D3"
ORANGE = "#FFA500"


class GrapheView(tk.Frame):
    def __init__(self, parent, graph, state):
        super().__init__(parent)
        self.graph = graph
        self.game_state = state

        # Associe chaque noeud au numéro de son cercle sur la zone de dessin
        self.cercles_par_noeud = {}

        self.mode_actuel = MODE_AUCUN
        self.premier_noeud = None
        self.nb_nids = 0
        self.nb_nourritures = 0

        self._construire_fenetre()
        self._configurer_boutons()
        self._configurer_clic_terrain()

    def _construire_fenetre(self):
        barre_haut = tk.Frame(self, padx=10, pady=10)
        barre_haut.pack(side=tk.TOP, fill=tk.X)

        self.btn_noeud = tk.Button(barre_haut, text="Ajouter Noeud")
        self.btn_arete = tk.Button(barre_haut, text="Ajouter Arête")
        self.btn_nid = tk.Button(barre_haut, text="Ajouter Nid")
        self.btn_nourriture = tk.Button(barre_haut, text="Ajouter Nourriture")
        self.btn_start = tk.Button(barre_haut, text="Lancer Simulation")

        self.boutons = [
            self.btn_noeud,
            self.btn_arete,
            self.btn_nid,
            self.btn_nourriture,
            self.btn_start,
        ]
        for bouton in self.boutons:
            bouton.pack(side=tk.LEFT, padx=(0, 10))

        # Le message est sur sa propre ligne pour ne pas être coupé
        self.texte_info = tk.Label(self, anchor="w", padx=10)
        self.texte_info.pack(side=tk.TOP, fill=tk.X, pady=(0, 8))

        self.zone_dessin = tk.Canvas(self, bg=NOIR_FOND, highlightthickness=0)
        self.zone_dessin.pack(fill=tk.BOTH, expand=True)

        self._actualiser_etat_et_message("Choisis une action en haut")

    def _configurer_boutons(self):
        # "lambda:" veut dire : n'exécute ceci que lorsqu'on clique
        self.btn_noeud.config(
            command=lambda: self._choisir_mode(
                MODE_NOEUD, "Clique dans la zone noire pour poser un noeud"
            )
        )
        self.btn_arete.config(
            command=lambda: self._choisir_mode(MODE_ARETE, "Clique sur un premier noeud")
        )
        self.btn_nid.config(
            command=lambda: self._choisir_mode(
                MODE_NID, "Clique dans la zone noire pour poser un nid"
            )
        )
        self.btn_nourriture.config(
            command=lambda: self._choisir_mode(
                MODE_NOURRITURE, "Clique dans la zone noire pour poser de la nourriture"
            )
        )
        self.btn_start.config(command=self._lancer_simulation)

    def _choisir_mode(self, mode, message):
        self.mode_actuel = mode
        self._annuler_selection_arete()
        self._actualiser_etat_et_message(message)

    def _lancer_simulation(self):
        if self.nb_nids == 0 or self.nb_nourritures == 0:
            self._actualiser_etat_et_message("Impossible de lancer")
            return

        self.mode_actuel = MODE_AUCUN
        self._annuler_selection_arete()
        for bouton in self.boutons:
            bouton.config(state=tk.DISABLED)
        self.texte_info.config(text="Simulation en cours...")

        MoteurSimulation(self.graph, self.game_state)
        # TODO : le moteur est créé, mais la simulation n'est pas encore démarrée

    def _configurer_clic_terrain(self):
        # <Button-1> = clic gauche
        self.zone_dessin.bind("<Button-1>", self._clic_terrain)

    def _clic_terrain(self, event):
        sommet = self._sommet_sous_le_clic(event.x, event.y)

        # Un clic sur un cercle ne crée jamais un nouveau sommet
        if sommet is not None:
            if self.mode_actuel == MODE_ARETE:
                self._clic_sur_noeud_pour_arete(sommet)
            return

        if self.mode_actuel == MODE_NOEUD:
            noeud = Noeud()
            self._ajouter_sommet_visuel(noeud, event.x, event.y, 15, BLEU, BLANC, 2)
            self._actualiser_etat_et_message("Noeud ajouté")

        elif self.mode_actuel == MODE_NID:
            self.nb_nids += 1
            nid = Nid(f"Equipe {self.nb_nids}")
            self._ajouter_sommet_visuel(nid, event.x, event.y, 18, ROUGE, OR, 3)
            self._actualiser_etat_et_message(f"Nid ajouté ({nid.nom_equipe})")
            # TODO : le nid n'est pas encore ajouté à la liste des nids du graphe

        elif self.mode_actuel == MODE_NOURRITURE:
            self.nb_nourritures += 1
            nourriture = Nourriture(100)
            self._ajouter_sommet_visuel(
                nourriture, event.x, event.y, 17, VERT, VERT_FONCE, 3
            )
            self._actualiser_etat_et_message("Nourriture ajoutée")

    def _sommet_sous_le_clic(self, x, y):
        """Renvoie le sommet dessiné à cet endroit, ou None."""
        elements = self.zone_dessin.find_overlapping(x, y, x, y)
        # Les éléments sont donnés du dessous vers le dessus
        for element in reversed(elements):
            for sommet, cercle in self.cercles_par_noeud.items():
                if cercle == element:
                    return sommet
        return None

    def _ajouter_sommet_visuel(
        self, sommet, x, y, rayon, couleur_fond, couleur_bordure, epaisseur_bordure
    ):
        self.graph.ajouter_noeud(sommet)

        # Tkinter dessine un cercle à partir de deux coins opposés
        cercle = self.zone_dessin.create_oval(
            x - rayon,
            y - rayon,
            x + rayon,
            y + rayon,
            fill=couleur_fond,
            outline=couleur_bordure,
            width=epaisseur_bordure,
        )
        self.cercles_par_noeud[sommet] = cercle

    def _centre(self, sommet):
        x1, y1, x2, y2 = self.zone_dessin.coords(self.cercles_par_noeud[sommet])
        return (x1 + x2) / 2, (y1 + y2) / 2

    def _texte_manquant(self):
        manque_nid = self.nb_nids == 0
        manque_nourriture = self.nb_nourritures == 0

        if manque_nid and manque_nourriture:
            return " (Manque : 1 nid et 1 nourriture)"
        if manque_nid:
            return " (Manque : 1 nid)"
        if manque_nourriture:
            return " (Manque : 1 nourriture)"
        return " (Prêt à lancer !)"

    def _actualiser_etat_et_message(self, action_en_cours):
        pret = self.nb_nids > 0 and self.nb_nourritures > 0
        self.btn_start.config(state=tk.NORMAL if pret else tk.DISABLED)
        self.texte_info.config(text=action_en_cours + self._texte_manquant())

    def _clic_sur_noeud_pour_arete(self, noeud_clique):
        if self.premier_noeud is None:
            self.premier_noeud = noeud_clique
            self._changer_bordure(noeud_clique, ORANGE)
            self._actualiser_etat_et_message("Clique sur le deuxième noeud")
            return

        if self.premier_noeud is not noeud_clique:
            nouvelle_arete = Arete(self.premier_noeud, noeud_clique)
            self.graph.ajouter_arete(nouvelle_arete)

            x1, y1 = self._centre(self.premier_noeud)
            x2, y2 = self._centre(noeud_clique)
            trait = self.zone_dessin.create_line(x1, y1, x2, y2, fill=GRIS_CLAIR, width=2)
            # Place le trait derrière les cercles
            self.zone_dessin.tag_lower(trait)

            self._annuler_selection_arete()
            self._actualiser_etat_et_message(
                "Arête ajoutée ! Clique sur un noeud pour continuer"
            )

    def _annuler_selection_arete(self):
        if self.premier_noeud is not None:
            if isinstance(self.premier_noeud, Nid):
                couleur_bordure = OR
            elif isinstance(self.premier_noeud, Nourriture):
                couleur_bordure = VERT_FONCE
            else:
                couleur_bordure = BLANC
            self._changer_bordure(self.premier_noeud, couleur_bordure)
        self.premier_noeud = None

    def _changer_bordure(self, sommet, couleur):
        self.zone_dessin.itemconfig(self.cercles_par_noeud[sommet], outline=couleur)
