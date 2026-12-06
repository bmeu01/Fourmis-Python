"""La fenêtre : les boutons, la modification du graphe et la boucle d'animation."""

import math
import time
import tkinter as tk
from tkinter import messagebox

from model.arete import Arete
from model.enums import GameState
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture
from simulation.bilan import Bilan
from simulation.moteur_simulation import MoteurSimulation
from ui.dessin_graphe import DessinGraphe

INTERVALLE_MS = 30  # pause entre deux images de l'animation
DUREE_IMAGE_MAX = 0.1  # en secondes : évite un grand saut si la fenêtre se fige

# Nombre de fourmis proposé au départ, pour chaque nid
FOURMIS_PAR_DEFAUT = 10  # exploratrices
POMPIERS_PAR_DEFAUT = 2
GUERRIERES_PAR_DEFAUT = 1
VOLEUSES_PAR_DEFAUT = 1
FOURMIS_MAX = 200  # par type et par nid
VITESSE_MAX = 20  # valeur la plus haute du curseur de vitesse
PAS_MANUEL = 0.5  # secondes simulées par clic sur "Un pas"

DISTANCE_MIN_NOEUDS = 40  # en pixels, pour que deux noeuds ne se touchent pas
RAYON_CLIC = 20  # en pixels autour du centre d'un noeud
PIXELS_PAR_LONGUEUR = 25  # convertit la taille à l'écran en longueur d'arête
QUANTITE_NOURRITURE = 100  # pour une source ajoutée à la souris

# Les boutons de la barre "Ajouter" : (texte du bouton, mode)
MODES = [
    ("Salle", "salle"),
    ("Nid", "nid"),
    ("Nourriture", "nourriture"),
    ("Arête", "arete"),
]
# Le message affiché pour chaque mode
AIDES = {
    "salle": "Cliquez dans le vide pour ajouter une salle",
    "nid": "Cliquez dans le vide pour ajouter un nid",
    "nourriture": "Cliquez dans le vide pour ajouter de la nourriture",
    "arete": "Cliquez sur le noeud de départ puis sur le noeud d'arrivée",
}


class GrapheView(tk.Frame):
    """Réagit aux actions de l'utilisateur.

    Le dessin est confié à DessinGraphe. Les règles de la simulation sont
    confiées à MoteurSimulation.
    """

    def __init__(self, parent, graph, positions, state):
        super().__init__(parent)
        self.graph = graph
        self.positions = positions  # {noeud: (x, y)}
        self.game_state = state
        self.moteur = None
        self.prochaine_image = None  # numéro donné par "after", utile pour annuler
        self.instant_precedent = 0.0  # heure de la dernière image
        self.noeud_depart = None  # premier noeud choisi pour une nouvelle arête

        # Les variables tkinter restent liées à leur bouton ou à leur champ
        self.mode = tk.StringVar(value="arete")
        self.double_sens = tk.BooleanVar(value=True)
        self.nombre_fourmis = tk.StringVar()  # les exploratrices
        self.nombre_pompiers = tk.StringVar()
        self.nombre_guerrieres = tk.StringVar()
        self.nombre_voleuses = tk.StringVar()
        self.vitesse = tk.IntVar(value=1)  # 1 est la vitesse normale
        self.mode_acide = tk.BooleanVar(value=False)  # un clic pose de l'acide

        self.controles_edition = []  # bloqués pendant la simulation
        self._construire_barre_simulation()
        self._construire_barre_edition()
        self._construire_zone_dessin(graph, positions)

        self._redessiner()
        self._actualiser_etat()

    # ---------- Construction de la fenêtre ----------

    def _construire_barre_simulation(self):
        barre = tk.Frame(self, padx=10, pady=6)
        barre.pack(side=tk.TOP, fill=tk.X)

        self.btn_start = tk.Button(barre, width=18, command=self._basculer_simulation)
        self.btn_start.pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(barre, text="Par nid :").pack(side=tk.LEFT)
        self._ajouter_champ(
            barre, "Exploratrices", self.nombre_fourmis, FOURMIS_PAR_DEFAUT
        )
        self._ajouter_champ(
            barre, "Pompiers (bleu)", self.nombre_pompiers, POMPIERS_PAR_DEFAUT
        )
        self._ajouter_champ(
            barre, "Guerrières (vert)", self.nombre_guerrieres, GUERRIERES_PAR_DEFAUT
        )
        self._ajouter_champ(
            barre, "Voleuses (orange)", self.nombre_voleuses, VOLEUSES_PAR_DEFAUT
        )

        # Le curseur reste actif pendant la simulation. La position 0 met en pause.
        tk.Label(barre, text="Vitesse :").pack(side=tk.LEFT, padx=(20, 5))
        curseur = tk.Scale(
            barre,
            from_=0,
            to=VITESSE_MAX,
            orient=tk.HORIZONTAL,
            length=220,
            variable=self.vitesse,
        )
        curseur.pack(side=tk.LEFT)

        # Avance la simulation d'un seul pas, puis la laisse en pause
        self.btn_pas = tk.Button(
            barre, text="Un pas", state=tk.DISABLED, command=self._avancer_d_un_pas
        )
        self.btn_pas.pack(side=tk.LEFT, padx=(8, 0))

        # Ce bouton reste actif pendant la simulation pour verser de l'acide en direct
        bouton_acide = tk.Checkbutton(
            barre,
            text="Poser de l'acide",
            variable=self.mode_acide,
            indicatoron=False,  # le bouton choisi reste enfoncé
            padx=8,
            pady=3,
            command=self._choisir_acide,
        )
        bouton_acide.pack(side=tk.LEFT, padx=(20, 0))

    def _ajouter_champ(self, barre, texte, variable, valeur):
        """Ajoute un nom suivi d'un champ qui choisit un nombre de fourmis."""
        tk.Label(barre, text=texte).pack(side=tk.LEFT, padx=(10, 3))
        champ = tk.Spinbox(
            barre, from_=0, to=FOURMIS_MAX, width=4, textvariable=variable
        )
        champ.pack(side=tk.LEFT)
        # À sa création, le Spinbox affiche "from_". La valeur par défaut vient après.
        variable.set(str(valeur))
        self.controles_edition.append(champ)

    def _construire_barre_edition(self):
        barre = tk.Frame(self, padx=10)
        barre.pack(side=tk.TOP, fill=tk.X)

        tk.Label(barre, text="Ajouter :").pack(side=tk.LEFT)
        for texte, mode in MODES:
            bouton = tk.Radiobutton(
                barre,
                text=texte,
                value=mode,
                variable=self.mode,
                indicatoron=False,  # le bouton choisi reste enfoncé
                padx=8,
                pady=3,
                command=self._choisir_mode,
            )
            bouton.pack(side=tk.LEFT, padx=2)
            self.controles_edition.append(bouton)

        case = tk.Checkbutton(barre, text="Double sens", variable=self.double_sens)
        case.pack(side=tk.LEFT, padx=(10, 0))
        self.controles_edition.append(case)

    def _construire_zone_dessin(self, graph, positions):
        # Le message d'aide se place entre les barres et le dessin
        self.texte_info = tk.Label(self, anchor="w", padx=10, pady=4)
        self.texte_info.pack(side=tk.TOP, fill=tk.X)

        self.zone_dessin = DessinGraphe(self, graph, positions)

        # Le terrain est plus grand que la fenêtre : deux barres pour le parcourir
        defiler_x = tk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.zone_dessin.xview)
        defiler_y = tk.Scrollbar(self, orient=tk.VERTICAL, command=self.zone_dessin.yview)
        self.zone_dessin.configure(
            xscrollcommand=defiler_x.set, yscrollcommand=defiler_y.set
        )
        defiler_x.pack(side=tk.BOTTOM, fill=tk.X)
        defiler_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.zone_dessin.pack(fill=tk.BOTH, expand=True)
        self.zone_dessin.bind("<Button-1>", self._clic)  # clic gauche
        # La molette fait défiler (Maj + molette : de gauche à droite)
        self.zone_dessin.bind(
            "<MouseWheel>",
            lambda e: self.zone_dessin.yview_scroll(-e.delta // 120, "units"),
        )
        self.zone_dessin.bind(
            "<Shift-MouseWheel>",
            lambda e: self.zone_dessin.xview_scroll(-e.delta // 120, "units"),
        )

    def _redessiner(self):
        self.zone_dessin.afficher_graphe(self.noeud_depart)

    def _afficher_message(self, message):
        self.texte_info.config(text=message)

    def _actualiser_etat(self):
        """Active le bouton de lancement si le graphe permet une simulation."""
        # La simulation demande au moins un nid et une source de nourriture
        a_un_nid = len(self.graph.nids) > 0
        a_de_la_nourriture = any(isinstance(n, Nourriture) for n in self.graph.noeuds)
        pret = a_un_nid and a_de_la_nourriture

        self.btn_start.config(
            text="Lancer Simulation", state=tk.NORMAL if pret else tk.DISABLED
        )
        if pret:
            self._afficher_message(AIDES[self.mode.get()])
        else:
            self._afficher_message("Ajoutez au moins un nid et de la nourriture")

    # ---------- Modification du graphe ----------

    def _choisir_mode(self):
        """Annule l'arête en cours puis affiche l'aide du mode."""
        self.noeud_depart = None
        self._redessiner()
        self._afficher_message(AIDES[self.mode.get()])

    def _choisir_acide(self):
        """Affiche l'aide du bouton "Poser de l'acide"."""
        self.noeud_depart = None
        self._redessiner()
        if self.mode_acide.get():
            self._afficher_message("Cliquez sur un noeud pour y poser de l'acide")
        else:
            self._afficher_message(AIDES[self.mode.get()])

    def _poser_acide(self, x, y):
        """Pose de l'acide sur le noeud cliqué. La propagation se fait ensuite."""
        noeud = self._noeud_proche(x, y, RAYON_CLIC)
        if noeud is None:
            return
        self.graph.poser_acide(noeud)
        self.zone_dessin.afficher_nuage()

    def _clic(self, evenement):
        # canvasx/canvasy tiennent compte du défilement de la zone de dessin
        x = self.zone_dessin.canvasx(evenement.x)
        y = self.zone_dessin.canvasy(evenement.y)
        if self.mode_acide.get():
            self._poser_acide(x, y)
            return

        if self.game_state == GameState.SIMULATION:
            return  # le graphe ne change pas pendant la simulation

        if self.mode.get() == "arete":
            self._clic_arete(self._noeud_proche(x, y, RAYON_CLIC))
        else:
            self._ajouter_noeud(x, y)

    def _noeud_proche(self, x, y, distance_max):
        """Renvoie le noeud le plus proche du point.

        Renvoie None si ce noeud est à plus de "distance_max" pixels.
        """

        def distance(noeud):
            return math.dist((x, y), self.positions[noeud])

        plus_proche = min(self.graph.noeuds, key=distance, default=None)
        if plus_proche is None or distance(plus_proche) > distance_max:
            return None
        return plus_proche

    def _ajouter_noeud(self, x, y):
        if self._noeud_proche(x, y, DISTANCE_MIN_NOEUDS) is not None:
            self._afficher_message("Trop près d'un autre noeud")
            return

        mode = self.mode.get()
        if mode == "nid":
            noeud = Nid(f"Equipe {len(self.graph.nids) + 1}")
            self.graph.ajouter_nid(noeud)
        elif mode == "nourriture":
            noeud = Nourriture(QUANTITE_NOURRITURE)
        else:
            noeud = Noeud()

        self.graph.ajouter_noeud(noeud)
        self.positions[noeud] = (x, y)
        self._redessiner()
        self._actualiser_etat()

    def _clic_arete(self, noeud):
        """Gère les deux clics qui créent une arête : le départ puis l'arrivée."""
        # Un clic dans le vide ou sur le même noeud annule
        if noeud is None or noeud is self.noeud_depart:
            self._choisir_mode()
            return

        if self.noeud_depart is None:
            self.noeud_depart = noeud
            self._redessiner()
            self._afficher_message("Cliquez maintenant sur le noeud d'arrivée")
            return

        depart, self.noeud_depart = self.noeud_depart, None
        message = self._relier(depart, noeud)
        self._redessiner()
        self._afficher_message(message)

    def _relier(self, depart, arrive):
        """Relie deux noeuds avec une seule arête. Renvoie le message à afficher."""
        double_sens = self.double_sens.get()
        arete = self.graph.arete_entre(depart, arrive)

        if arete is None:
            distance = math.dist(self.positions[depart], self.positions[arrive])
            arete = Arete(
                depart,
                arrive,
                longueur=distance / PIXELS_PAR_LONGUEUR,
                double_sens=double_sens,
            )
            self.graph.ajouter_arete(arete)
            return "Arête ajoutée"

        # Une arête à sens unique s'ouvre si l'utilisateur demande l'autre sens
        sens_inverse = arete.depart is not depart
        if not arete.double_sens and (double_sens or sens_inverse):
            self.graph.rendre_double_sens(arete)
            return "Arête passée à double sens"

        return "Cette arête existe déjà"

    # ---------- Simulation ----------

    def _basculer_simulation(self):
        if self.game_state == GameState.SIMULATION:
            self._arreter_simulation()
        else:
            self._lancer_simulation()

    def _lire_effectifs(self):
        """Renvoie [exploratrices, pompiers, guerrières, voleuses] ou None si invalide."""
        variables = (
            self.nombre_fourmis,
            self.nombre_pompiers,
            self.nombre_guerrieres,
            self.nombre_voleuses,
        )
        try:
            effectifs = [int(variable.get()) for variable in variables]
        except ValueError:  # un champ ne contient pas un nombre entier
            return None
        valides = all(0 <= nombre <= FOURMIS_MAX for nombre in effectifs)
        return effectifs if valides and sum(effectifs) > 0 else None

    def _activer_edition(self, active):
        for controle in self.controles_edition:
            controle.config(state=tk.NORMAL if active else tk.DISABLED)

    def _lancer_simulation(self):
        effectifs = self._lire_effectifs()
        if effectifs is None:
            self._afficher_message(
                f"Choisissez des nombres de 0 à {FOURMIS_MAX} avec au moins une fourmi"
            )
            return

        self.noeud_depart = None
        self._redessiner()
        self.game_state = GameState.SIMULATION
        self.btn_start.config(text="Arrêter Simulation")
        self.btn_pas.config(state=tk.NORMAL)
        self._activer_edition(False)
        self._afficher_message("Simulation en cours...")

        self.moteur = MoteurSimulation(self.graph, self.game_state, *effectifs)
        self.moteur.start_sim()
        self.instant_precedent = time.monotonic()
        self._animer()

    def _arreter_simulation(self):
        if self.prochaine_image is not None:
            self.after_cancel(self.prochaine_image)
            self.prochaine_image = None

        self.moteur.stop_sim()
        self.btn_pas.config(state=tk.DISABLED)
        self.game_state = GameState.CONSTRUCTION
        self.zone_dessin.effacer_fourmis()
        self._activer_edition(True)
        self._redessiner()  # les traits de phéromones disparaissent
        self._actualiser_etat()

    def _avancer_d_un_pas(self):
        """Met en pause puis avance de PAS_MANUEL secondes simulées."""
        if self.moteur is None or self.game_state != GameState.SIMULATION:
            return
        self.vitesse.set(0)
        self.moteur.avancer(PAS_MANUEL)
        self.zone_dessin.afficher_image(en_mouvement=True)
        self._afficher_message(
            f"En pause : chaque clic sur \"Un pas\" avance de {PAS_MANUEL} s"
        )

    def _animer(self):
        """Calcule puis affiche une image. Demande ensuite l'image suivante."""
        # Le temps réel écoulé garde la même vitesse, même avec beaucoup de fourmis
        maintenant = time.monotonic()
        self.moteur.vitesse = self.vitesse.get()
        self.moteur.tick(min(maintenant - self.instant_precedent, DUREE_IMAGE_MAX))
        self.instant_precedent = maintenant
        self.zone_dessin.afficher_image(en_mouvement=self.moteur.vitesse > 0)

        if self.moteur.terminee:
            # Une équipe est éliminée : la partie s'arrête et le bilan s'affiche
            self.prochaine_image = None
            nom = self.moteur.equipe_eliminee.nom_equipe
            self._afficher_message(f"Partie terminée : {nom} est éliminée")
            messagebox.showinfo("Bilan de la simulation", Bilan(self.moteur).texte(), parent=self)
        # Les mortes restent un court moment : la boucle continue jusqu'à leur retrait
        elif self.graph.fourmis:
            # "after" rappelle cette méthode plus tard sans bloquer la fenêtre
            self.prochaine_image = self.after(INTERVALLE_MS, self._animer)
        else:
            self.prochaine_image = None
            self._afficher_message("Simulation terminée : plus de fourmis vivantes")
