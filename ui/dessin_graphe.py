"""La zone de dessin : le graphe, les phéromones et les fourmis."""

import math
import tkinter as tk

from model.arete import Arete
from model.enums import TypePheromone
from model.nid import Nid
from model.nourriture import Nourriture
from ui.sprite_fourmi import SpriteFourmi

NOIR_FOND = "#222222"
BLEU = "#6495ED"
BLANC = "#FFFFFF"
ROUGE = "#DC143C"
OR = "#FFD700"
VERT = "#32CD32"
VERT_FONCE = "#006400"
GRIS_CLAIR = "#D3D3D3"
VERT_ACIDE = "#ADFF2F"

# Le nuage d'acide : trois taches superposées, de la plus sombre à la plus claire
COULEURS_NUAGE = ("#5F8A1E", "#8DC63F", "#B5F04C")
RAYON_NUAGE_MIN = 22  # pixels, pour un taux d'acide presque nul
RAYON_NUAGE_PAR_TAUX = 45  # pixels ajoutés quand le taux monte à 1
VITESSE_NUAGE = 0.12  # rotation du nuage à chaque image

# Pour chaque type de phéromone : (couleur du trait, côté de l'arête)
TRAITS_PHEROMONES = {
    TypePheromone.DEPLACEMENT: ("#00CED1", -1),
    TypePheromone.NOURRITURE: ("#BA55D3", 1),
}
ECART_PHEROMONE = 4  # pixels entre un trait de phéromone et le milieu de l'arête
QUANTITE_AFFICHEE_MAX = 30  # au-delà, le trait ne s'épaissit plus

ECART_FOURMIS = 6  # pixels de côté pour que les fourmis ne se cachent pas
RAYON_ATTENTE = 16  # distance entre le centre du nid et une fourmi en attente
VITESSE_PATTES = 0.9  # avance du mouvement des pattes à chaque image


class DessinGraphe(tk.Canvas):
    """Un Canvas tkinter qui sait dessiner la fourmilière.

    tkinter garde chaque forme dessinée. Le programme peut donc la déplacer ou
    la recolorer sans la créer une deuxième fois. Une étiquette ("tags") permet
    d'effacer un groupe de formes d'un seul coup.
    """

    def __init__(self, parent, graph, positions):
        super().__init__(parent, bg=NOIR_FOND, highlightthickness=0)
        self.graph = graph
        self.positions = positions  # {noeud: (x, y)}
        self.traits = {}  # {(arete, type de phéromone): trait dessiné}
        self.sprites = {}  # {fourmi: SpriteFourmi}
        self.angles = {}  # {fourmi: direction dans laquelle elle regarde}
        self.compteur_images = 0

    # ---------- Le graphe ----------

    def afficher_graphe(self, noeud_choisi=None):
        """Efface puis redessine les arêtes et les noeuds.

        "noeud_choisi" reçoit un contour doré.
        """
        self.delete("graphe")
        self.traits.clear()

        # Les arêtes viennent en premier : les noeuds passent ainsi par-dessus
        for arete in self.graph.aretes:
            self._dessiner_arete(arete)

        for noeud in self.graph.noeuds:
            self._dessiner_noeud(noeud, noeud is noeud_choisi)

        self.afficher_nuage()

    def _dessiner_arete(self, arete):
        x1, y1 = self.positions[arete.depart]
        x2, y2 = self.positions[arete.arrive]
        self.create_line(x1, y1, x2, y2, fill=GRIS_CLAIR, width=2, tags="graphe")

        if not arete.double_sens:
            # La flèche s'arrête à 65 % de l'arête pour rester hors du noeud
            self.create_line(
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

        self._creer_traits_pheromones(arete, x1, y1, x2, y2)

    def _creer_traits_pheromones(self, arete, x1, y1, x2, y2):
        """Crée un trait caché par type de phéromone, à côté de l'arête."""
        angle = math.atan2(y2 - y1, x2 - x1)

        for type_pheromone, (couleur, cote) in TRAITS_PHEROMONES.items():
            # (dx, dy) décale le trait à angle droit par rapport à l'arête
            dx = -cote * ECART_PHEROMONE * math.sin(angle)
            dy = cote * ECART_PHEROMONE * math.cos(angle)
            self.traits[arete, type_pheromone] = self.create_line(
                x1 + dx,
                y1 + dy,
                x2 + dx,
                y2 + dy,
                fill=couleur,
                state=tk.HIDDEN,
                tags="graphe",
            )

    def _dessiner_noeud(self, noeud, choisi):
        if isinstance(noeud, Nid):
            rayon, fond, bordure, epaisseur = 18, ROUGE, OR, 3
        elif isinstance(noeud, Nourriture):
            rayon, fond, bordure, epaisseur = 17, VERT, VERT_FONCE, 3
        else:
            rayon, fond, bordure, epaisseur = 15, BLEU, BLANC, 2

        if choisi:
            bordure, epaisseur = OR, 6

        # tkinter dessine un cercle à partir de deux coins opposés d'un carré
        x, y = self.positions[noeud]
        self.create_oval(
            x - rayon,
            y - rayon,
            x + rayon,
            y + rayon,
            fill=fond,
            outline=bordure,
            width=epaisseur,
            tags="graphe",
        )

    # ---------- La simulation ----------

    def afficher_image(self):
        """Met à jour les phéromones et les fourmis pour une image."""
        self.compteur_images += 1
        self._actualiser_pheromones()
        self._actualiser_fourmis()
        self.afficher_nuage()

    def afficher_nuage(self):
        """Redessine l'acide : un trait vert sur les arêtes, un nuage sur les noeuds.

        Le nuage est refait à chaque image, car sa forme bouge un peu.
        """
        self.delete("nuage")

        for arete in self.graph.aretes:
            if arete.taux_acide > 0:
                x1, y1 = self.positions[arete.depart]
                x2, y2 = self.positions[arete.arrive]
                self.create_line(
                    x1,
                    y1,
                    x2,
                    y2,
                    fill=VERT_ACIDE,
                    width=3 + arete.taux_acide * 8,
                    tags="nuage",
                )

        temps = self.compteur_images * VITESSE_NUAGE
        for noeud in self.graph.noeuds:
            if noeud.taux_acide > 0:
                self._dessiner_nuage(noeud, temps)

        # L'acide passe derrière les noeuds, les arêtes et les fourmis
        if self.find_withtag("nuage") and self.find_withtag("graphe"):
            self.tag_lower("nuage", "graphe")

    def _dessiner_nuage(self, noeud, temps):
        """Dessine trois taches qui tournent et grossissent avec le taux d'acide."""
        x, y = self.positions[noeud]
        rayon = RAYON_NUAGE_MIN + noeud.taux_acide * RAYON_NUAGE_PAR_TAUX

        for numero, couleur in enumerate(COULEURS_NUAGE):
            # Chaque tache tourne autour du noeud à sa propre vitesse
            angle = temps * (1 + numero * 0.6) + numero * 2.1
            decalage = rayon * 0.25
            cx = x + decalage * math.cos(angle)
            cy = y + decalage * math.sin(angle)
            # Les taches claires sont plus petites. Le rayon "respire" légèrement.
            r = rayon * (1 - numero * 0.22) * (0.9 + 0.1 * math.sin(temps * 2 + numero))
            self.create_oval(
                cx - r,
                cy - r,
                cx + r,
                cy + r,
                fill=couleur,
                outline="",
                tags="nuage",
            )

    def effacer_fourmis(self):
        self.delete("fourmi")
        self.sprites.clear()
        self.angles.clear()

    def _actualiser_pheromones(self):
        """Épaissit chaque trait selon la quantité et cache les traits vides."""
        for (arete, type_pheromone), trait in self.traits.items():
            quantite = arete.quantite_pheromone(type_pheromone)
            self.itemconfig(
                trait,
                state=tk.NORMAL if quantite > 0 else tk.HIDDEN,
                width=1 + min(quantite, QUANTITE_AFFICHEE_MAX) / 6,
            )

    def _actualiser_fourmis(self):
        for numero, fourmi in enumerate(self.graph.fourmis):
            if fourmi not in self.sprites:
                self.sprites[fourmi] = SpriteFourmi(self)

            if isinstance(fourmi.position, Arete):
                x, y, angle = self._placer_sur_arete(numero, fourmi)
            else:
                x, y, angle = self._placer_sur_noeud(numero, fourmi)
            self.angles[fourmi] = angle

            # Les pattes bougent seulement si la fourmi est vivante et partie
            phase = 0
            if fourmi.est_vivante and fourmi.attente <= 0:
                # "numero" évite que toutes les fourmis marchent au même rythme
                phase = self.compteur_images * VITESSE_PATTES + numero

            self.sprites[fourmi].placer(x, y, angle, phase, fourmi.est_vivante)

    def _placer_sur_arete(self, numero, fourmi):
        """Renvoie (x, y, angle) pour une fourmi qui traverse une arête."""
        origine = fourmi.noeud_origine
        x1, y1 = self.positions[origine]
        x2, y2 = self.positions[fourmi.position.get_autre_noeud(origine)]
        angle = math.atan2(y2 - y1, x2 - x1)

        # Le point avance du noeud quitté vers le noeud visé
        x = x1 + (x2 - x1) * fourmi.progression
        y = y1 + (y2 - y1) * fourmi.progression

        # Les fourmis marchent sur trois files : -1, 0 ou 1 fois l'écart
        ecart = (numero % 3 - 1) * ECART_FOURMIS
        return x - ecart * math.sin(angle), y + ecart * math.cos(angle), angle

    def _placer_sur_noeud(self, numero, fourmi):
        """Renvoie (x, y, angle) pour une fourmi qui est sur un noeud."""
        x, y = self.positions[fourmi.position]

        if fourmi.attente > 0:
            # Les fourmis en attente entourent le nid et regardent vers l'extérieur.
            # 2.4 radians entre deux fourmis les répartit sur tout le cercle.
            angle = numero * 2.4
            x += RAYON_ATTENTE * math.cos(angle)
            y += RAYON_ATTENTE * math.sin(angle)
            return x, y, angle

        # La fourmi garde la direction qu'elle avait en arrivant
        return x, y, self.angles.get(fourmi, 0.0)
