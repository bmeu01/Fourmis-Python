import math
import time
import tkinter as tk

from model.arete import Arete
from model.enums import GameState, TypePheromone
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture
from simulation.moteur_simulation import MoteurSimulation
from ui.sprite_fourmi import SpriteFourmi

NOIR_FOND = "#222222"
BLEU = "#6495ED"
BLANC = "#FFFFFF"
ROUGE = "#DC143C"
OR = "#FFD700"
VERT = "#32CD32"
VERT_FONCE = "#006400"
GRIS_CLAIR = "#D3D3D3"

# Chaque type de phéromone : (couleur, côté de l'arête où sa trace est dessinée)
TRACES = {
    TypePheromone.DEPLACEMENT: ("#00CED1", -1),
    TypePheromone.NOURRITURE: ("#BA55D3", 1),
}
ECART_TRACE = 4  # distance entre une trace et le milieu de l'arête
QUANTITE_TRACE_MAX = 30  # au-delà, le trait ne s'épaissit plus

INTERVALLE_MS = 30  # pause entre deux images de l'animation
DUREE_IMAGE_MAX = 0.1  # en secondes : évite un grand saut si la fenêtre s'est figée
ECART_FOURMIS = 6  # décalage sur le côté pour que les fourmis ne se cachent pas
VITESSE_PATTES = 0.9  # avancée du mouvement des pattes à chaque image

FOURMIS_PAR_DEFAUT = 5
FOURMIS_MAX = 100  # par nid

DISTANCE_MIN_NOEUDS = 40  # en pixels, pour que deux noeuds ne se chevauchent pas
RAYON_CLIC = 20  # en pixels autour du centre d'un noeud
PIXELS_PAR_LONGUEUR = 25  # sert à calculer la longueur d'une arête dessinée
QUANTITE_NOURRITURE = 100

# Texte des boutons de la barre "Ajouter" : (libellé, mode)
MODES = [
    ("Salle", "salle"),
    ("Nid", "nid"),
    ("Nourriture", "nourriture"),
    ("Arête", "arete"),
]
AIDES = {
    "salle": "Cliquez dans le vide pour ajouter une salle",
    "nid": "Cliquez dans le vide pour ajouter un nid",
    "nourriture": "Cliquez dans le vide pour ajouter de la nourriture",
    "arete": "Cliquez sur le noeud de départ puis sur le noeud d'arrivée",
}


class GrapheView(tk.Frame):
    """Affiche le graphe, permet de le modifier et de lancer la simulation."""

    def __init__(self, parent, graph, positions, state):
        super().__init__(parent)
        self.graph = graph
        self.positions = positions  # {noeud: (x, y)}
        self.game_state = state
        self.moteur = None
        self.prochaine_image = None  # identifiant donné par "after"
        self.sprites = {}  # {fourmi: SpriteFourmi}
        self.angles = {}  # {fourmi: direction dans laquelle elle regarde}
        self.compteur_images = 0
        self.instant_precedent = 0.0  # heure de la dernière image
        self.noeud_depart = None  # premier noeud choisi pour une nouvelle arête
        self.traces = {}  # {(arete, type de phéromone): ligne dans le canvas}

        self.mode = tk.StringVar(value="arete")
        self.double_sens = tk.BooleanVar(value=True)
        self.nombre_fourmis = tk.StringVar(value=str(FOURMIS_PAR_DEFAUT))

        self._construire_fenetre()
        self._afficher_graphe()
        self._actualiser_etat()

    # ---------- Construction de la fenêtre ----------

    def _construire_fenetre(self):
        barre_haut = tk.Frame(self, padx=10, pady=6)
        barre_haut.pack(side=tk.TOP, fill=tk.X)

        self.btn_start = tk.Button(barre_haut, width=18, command=self._basculer_simulation)
        self.btn_start.pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(barre_haut, text="Fourmis par nid :").pack(side=tk.LEFT)
        self.choix_fourmis = tk.Spinbox(
            barre_haut,
            from_=1,
            to=FOURMIS_MAX,
            width=5,
            textvariable=self.nombre_fourmis,
        )
        # Spinbox remet "from_" à sa création : on replace la valeur par défaut
        self.nombre_fourmis.set(str(FOURMIS_PAR_DEFAUT))
        self.choix_fourmis.pack(side=tk.LEFT, padx=(5, 0))

        barre_edition = tk.Frame(self, padx=10)
        barre_edition.pack(side=tk.TOP, fill=tk.X)
        self.controles_edition = [self.choix_fourmis]

        tk.Label(barre_edition, text="Ajouter :").pack(side=tk.LEFT)
        for libelle, mode in MODES:
            bouton = tk.Radiobutton(
                barre_edition,
                text=libelle,
                value=mode,
                variable=self.mode,
                indicatoron=False,  # ressemble à un bouton qui reste enfoncé
                padx=8,
                pady=3,
                command=self._choisir_mode,
            )
            bouton.pack(side=tk.LEFT, padx=2)
            self.controles_edition.append(bouton)

        case = tk.Checkbutton(barre_edition, text="Double sens", variable=self.double_sens)
        case.pack(side=tk.LEFT, padx=(10, 0))
        self.controles_edition.append(case)

        self.texte_info = tk.Label(self, anchor="w", padx=10, pady=4)
        self.texte_info.pack(side=tk.TOP, fill=tk.X)

        self.zone_dessin = tk.Canvas(self, bg=NOIR_FOND, highlightthickness=0)
        self.zone_dessin.pack(fill=tk.BOTH, expand=True)
        self.zone_dessin.bind("<Button-1>", self._clic)

    # ---------- Dessin du graphe ----------

    def _afficher_graphe(self):
        self.zone_dessin.delete("graphe")
        self.traces.clear()

        # Les arêtes d'abord : les cercles dessinés ensuite passent par-dessus
        for arete in self.graph.aretes:
            self._dessiner_arete(arete)

        for noeud in self.graph.noeuds:
            self._dessiner_noeud(noeud)

    def _dessiner_arete(self, arete):
        x1, y1 = self.positions[arete.depart]
        x2, y2 = self.positions[arete.arrive]
        self.zone_dessin.create_line(
            x1, y1, x2, y2, fill=GRIS_CLAIR, width=2, tags="graphe"
        )

        # Une flèche indique le sens quand on ne peut pas revenir
        if not arete.double_sens:
            self.zone_dessin.create_line(
                x1,
                y1,
                x1 + (x2 - x1) * 0.65,
                y1 + (y2 - y1) * 0.65,
                fill=GRIS_CLAIR,
                width=2,
                arrow=tk.LAST,
                arrowshape=(14, 16, 6),
                tags="graphe",
            )

        # Les traces de phéromones longent l'arête, cachées tant qu'elles sont vides
        angle = math.atan2(y2 - y1, x2 - x1)
        for type_pheromone, (couleur, cote) in TRACES.items():
            dx = -cote * ECART_TRACE * math.sin(angle)
            dy = cote * ECART_TRACE * math.cos(angle)
            self.traces[arete, type_pheromone] = self.zone_dessin.create_line(
                x1 + dx,
                y1 + dy,
                x2 + dx,
                y2 + dy,
                fill=couleur,
                state=tk.HIDDEN,
                tags="graphe",
            )

    def _dessiner_noeud(self, noeud):
        if isinstance(noeud, Nid):
            rayon, fond, bordure, epaisseur = 18, ROUGE, OR, 3
        elif isinstance(noeud, Nourriture):
            rayon, fond, bordure, epaisseur = 17, VERT, VERT_FONCE, 3
        else:
            rayon, fond, bordure, epaisseur = 15, BLEU, BLANC, 2

        # Le noeud choisi comme départ d'une arête est entouré
        if noeud is self.noeud_depart:
            bordure, epaisseur = OR, 6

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
            tags="graphe",
        )

    # ---------- Modification du graphe ----------

    def _choisir_mode(self):
        self.noeud_depart = None
        self._afficher_graphe()
        self.texte_info.config(text=AIDES[self.mode.get()])

    def _clic(self, evenement):
        if self.game_state == GameState.SIMULATION:
            return

        x, y = evenement.x, evenement.y
        if self.mode.get() == "arete":
            self._clic_arete(self._noeud_proche(x, y, RAYON_CLIC))
        else:
            self._ajouter_noeud(x, y)

    def _noeud_proche(self, x, y, distance_max):
        """Renvoie le noeud le plus proche du point, ou None s'ils sont tous loin."""
        proches = [
            noeud
            for noeud in self.graph.noeuds
            if math.dist((x, y), self.positions[noeud]) <= distance_max
        ]
        return min(
            proches,
            key=lambda noeud: math.dist((x, y), self.positions[noeud]),
            default=None,
        )

    def _ajouter_noeud(self, x, y):
        if self._noeud_proche(x, y, DISTANCE_MIN_NOEUDS) is not None:
            self.texte_info.config(text="Trop près d'un autre noeud")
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
        self._afficher_graphe()
        self._actualiser_etat()

    def _clic_arete(self, noeud):
        # Clic dans le vide ou deux fois sur le même noeud : on annule
        if noeud is None or noeud is self.noeud_depart:
            self._choisir_mode()
            return

        if self.noeud_depart is None:
            self.noeud_depart = noeud
            self._afficher_graphe()
            self.texte_info.config(text="Cliquez maintenant sur le noeud d'arrivée")
            return

        depart, self.noeud_depart = self.noeud_depart, None
        message = self._relier(depart, noeud, self.double_sens.get())
        self._afficher_graphe()
        self.texte_info.config(text=message)

    def _relier(self, depart, arrive, double_sens):
        """Relie deux noeuds par une seule arête. Renvoie le message à afficher."""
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

        # Une arête à sens unique s'ouvre si on demande un passage qu'elle n'a pas
        if not arete.double_sens and (double_sens or arete.depart is not depart):
            self.graph.rendre_double_sens(arete)
            return "Arête passée à double sens"

        return "Cette arête existe déjà"

    # ---------- Simulation ----------

    def _actualiser_etat(self):
        # La simulation a besoin d'au moins un nid et une nourriture
        a_un_nid = len(self.graph.nids) > 0
        a_de_la_nourriture = any(isinstance(n, Nourriture) for n in self.graph.noeuds)
        pret = a_un_nid and a_de_la_nourriture

        self.btn_start.config(
            text="Lancer Simulation", state=tk.NORMAL if pret else tk.DISABLED
        )
        if pret:
            self.texte_info.config(text=AIDES[self.mode.get()])
        else:
            self.texte_info.config(text="Ajoutez au moins un nid et de la nourriture")

    def _basculer_simulation(self):
        if self.game_state == GameState.SIMULATION:
            self._arreter_simulation()
        else:
            self._lancer_simulation()

    def _lire_nombre_fourmis(self):
        """Renvoie le nombre choisi, ou None si la saisie n'est pas valable."""
        try:
            nombre = int(self.nombre_fourmis.get())
        except ValueError:
            return None
        return nombre if 1 <= nombre <= FOURMIS_MAX else None

    def _lancer_simulation(self):
        nombre = self._lire_nombre_fourmis()
        if nombre is None:
            self.texte_info.config(
                text=f"Choisissez un nombre de fourmis entre 1 et {FOURMIS_MAX}"
            )
            return

        self.noeud_depart = None
        self._afficher_graphe()
        self.game_state = GameState.SIMULATION
        self.btn_start.config(text="Arrêter Simulation")
        for controle in self.controles_edition:
            controle.config(state=tk.DISABLED)
        self.texte_info.config(text="Simulation en cours...")

        self.moteur = MoteurSimulation(self.graph, self.game_state, nombre)
        self.moteur.start_sim()
        self.instant_precedent = time.monotonic()
        self._animer()

    def _arreter_simulation(self):
        if self.prochaine_image is not None:
            self.after_cancel(self.prochaine_image)
            self.prochaine_image = None

        self.moteur.stop_sim()
        self.game_state = GameState.CONSTRUCTION
        self.zone_dessin.delete("fourmi")
        self.sprites.clear()
        self.angles.clear()
        for controle in self.controles_edition:
            controle.config(state=tk.NORMAL)
        self._afficher_graphe()  # les traces de phéromones disparaissent
        self._actualiser_etat()

    # Une image de l'animation, puis se reprogramme avec "after"
    def _animer(self):
        # On mesure le temps écoulé : la vitesse reste la même avec beaucoup de fourmis
        maintenant = time.monotonic()
        self.moteur.tick(min(maintenant - self.instant_precedent, DUREE_IMAGE_MAX))
        self.instant_precedent = maintenant
        self.compteur_images += 1
        self._dessiner_pheromones()
        self._dessiner_fourmis()

        if any(fourmi.est_vivante for fourmi in self.graph.fourmis):
            self.prochaine_image = self.after(INTERVALLE_MS, self._animer)
        else:
            self.prochaine_image = None
            self.texte_info.config(text="Simulation terminée : plus de fourmis vivantes")

    # Plus une trace est forte, plus son trait est épais
    def _dessiner_pheromones(self):
        for (arete, type_pheromone), ligne in self.traces.items():
            quantite = min(arete.quantite_pheromone(type_pheromone), QUANTITE_TRACE_MAX)
            self.zone_dessin.itemconfig(
                ligne,
                state=tk.NORMAL if quantite > 0 else tk.HIDDEN,
                width=1 + quantite / 6,
            )

    def _dessiner_fourmis(self):
        for numero, fourmi in enumerate(self.graph.fourmis):
            # Le sprite est créé une seule fois, ensuite on le déplace
            if fourmi not in self.sprites:
                self.sprites[fourmi] = SpriteFourmi(self.zone_dessin)

            x, y, angle = self._placement_fourmi(numero, fourmi)
            self.angles[fourmi] = angle

            marche = fourmi.est_vivante and fourmi.attente <= 0
            phase = (self.compteur_images * VITESSE_PATTES + numero) if marche else 0
            self.sprites[fourmi].placer(x, y, angle, phase, fourmi.est_vivante)

    def _placement_fourmi(self, numero, fourmi):
        """Renvoie la position (x, y) de la fourmi et la direction où elle regarde."""
        if isinstance(fourmi.position, Arete):
            # Point entre le noeud quitté et le noeud visé, selon la progression
            origine = fourmi.neud_origine
            x1, y1 = self.positions[origine]
            x2, y2 = self.positions[fourmi.position.get_autre_noeud(origine)]
            angle = math.atan2(y2 - y1, x2 - x1)
            ecart = (numero % 3 - 1) * ECART_FOURMIS
            x = x1 + (x2 - x1) * fourmi.progression - ecart * math.sin(angle)
            y = y1 + (y2 - y1) * fourmi.progression + ecart * math.cos(angle)
            return x, y, angle

        x, y = self.positions[fourmi.position]
        if fourmi.attente > 0:
            # En attente au nid : réparties tout autour, tournées vers l'extérieur
            angle = numero * 2.4
            return x + 16 * math.cos(angle), y + 16 * math.sin(angle), angle

        return x, y, self.angles.get(fourmi, 0.0)
