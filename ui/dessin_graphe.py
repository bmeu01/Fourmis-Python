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
# Une couleur par équipe, dans l'ordre des nids. Le vert reste réservé à l'acide.
COULEURS_EQUIPES = ("#D2691E", "#E0364A", "#E8C81E", "#FF69B4", "#E8E8E8")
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
RAYON_NOURRITURE = 17
RAYON_JAUGE = 23  # l'arc autour d'une source montre le stock qui reste
RAYON_ATTENTE = 16  # distance entre le centre du nid et une fourmi en attente
VITESSE_PATTES = 0.9  # avance du mouvement des pattes à chaque image

# Le marécage : l'eau change de couleur quand il se remplit de fourmis.
# Chaque palier : (taux de remplissage, couleur de l'eau)
COULEURS_EAU = ((0.0, (43, 108, 176)), (0.75, (122, 143, 46)), (1.0, (150, 60, 30)))
RAYON_EAU = 62  # pixels autour d'un noeud du marécage
LARGEUR_EAU = 85  # pixels de large le long d'un tunnel du marécage
MARGE_DESSIN = 60  # pixels laissés autour du graphe quand on fait défiler

# Les zones fleuries, interdites aux guerrières : des fleurs roses à coeur jaune
ROSE = "#F48FB1"
COEUR_FLEUR = "#FFE066"
ESPACE_FLEURS = 28  # pixels entre deux fleurs le long d'un tunnel fleuri
RAYON_COURONNE = 24  # distance entre le centre d'une salle fleurie et ses fleurs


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
        self.sources = {}  # {source de nourriture: (cercle, jauge, texte)}
        self.reserves = {}  # {nid: texte qui affiche sa réserve}
        self.eaux = {}  # {marécage: (formes de l'eau, texte du compteur)}
        self.sprites = {}  # {fourmi: SpriteFourmi}
        self.angles = {}  # {fourmi: direction dans laquelle elle regarde}
        self.compteur_images = 0
        self.numero_suivant = 0  # numéro donné au prochain sprite

    # ---------- Le graphe ----------

    def afficher_graphe(self, noeud_choisi=None):
        """Efface puis redessine les arêtes et les noeuds.

        "noeud_choisi" reçoit un contour doré.
        """
        self.delete("graphe")
        self.traits.clear()
        self.sources.clear()
        self.reserves.clear()
        self.eaux.clear()

        # L'eau des marécages passe sous tout le reste
        for zone in self.graph.zones:
            self._dessiner_marecage(zone)

        # Les arêtes viennent ensuite : les noeuds passent ainsi par-dessus
        for arete in self.graph.aretes:
            self._dessiner_arete(arete)

        for noeud in self.graph.noeuds:
            self._dessiner_noeud(noeud, noeud is noeud_choisi)

        self.afficher_nuage()
        self.tag_raise("fourmi")  # les fourmis restent au-dessus du graphe

        # Les barres de défilement couvrent tout le graphe, même s'il est grand
        if self.positions:
            largeur = max(x for x, _ in self.positions.values()) + MARGE_DESSIN
            hauteur = max(y for _, y in self.positions.values()) + MARGE_DESSIN
            self.configure(scrollregion=(0, 0, largeur, hauteur))

    def _dessiner_arete(self, arete):
        x1, y1 = self.positions[arete.depart]
        x2, y2 = self.positions[arete.arrive]
        if arete.est_fleuri():
            self.create_line(x1, y1, x2, y2, fill=ROSE, width=3, tags="graphe")
            nombre = max(1, int(math.dist((x1, y1), (x2, y2)) // ESPACE_FLEURS))
            for i in range(1, nombre):
                t = i / nombre
                # Les fleurs alternent d'un côté à l'autre du tunnel
                cote = 7 if i % 2 else -7
                angle = math.atan2(y2 - y1, x2 - x1)
                fx = x1 + (x2 - x1) * t - cote * math.sin(angle)
                fy = y1 + (y2 - y1) * t + cote * math.cos(angle)
                self._dessiner_fleur(fx, fy, 4)
        else:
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

    def _dessiner_fleur(self, x, y, taille):
        """Cinq pétales roses autour d'un coeur jaune."""
        for i in range(5):
            angle = i * 2 * math.pi / 5
            px, py = x + taille * math.cos(angle), y + taille * math.sin(angle)
            r = taille * 0.7
            self.create_oval(px - r, py - r, px + r, py + r, fill=ROSE, width=0, tags="graphe")
        r = taille * 0.55
        self.create_oval(x - r, y - r, x + r, y + r, fill=COEUR_FLEUR, width=0, tags="graphe")

    # ---------- Le marécage ----------

    def _dessiner_marecage(self, zone):
        """Dessine une flaque d'eau sous les noeuds et les tunnels du marécage.

        La flaque est faite de cercles (sur les noeuds) et de traits très épais
        (le long des tunnels) de la même couleur : ensemble, ils forment une mare.
        """
        formes = []
        for arete in zone.aretes_internes():
            x1, y1 = self.positions[arete.depart]
            x2, y2 = self.positions[arete.arrive]
            formes.append(self.create_line(
                x1, y1, x2, y2, width=LARGEUR_EAU, capstyle=tk.ROUND, tags="graphe"
            ))
        for noeud in zone.liste_noeuds:
            x, y = self.positions[noeud]
            r = RAYON_EAU
            formes.append(self.create_oval(
                x - r, y - r, x + r, y + r, width=0, tags="graphe"
            ))

        # Le compteur s'écrit au-dessus du noeud le plus haut
        x_haut, y_haut = min((self.positions[n] for n in zone.liste_noeuds), key=lambda p: p[1])
        texte = self.create_text(
            x_haut, y_haut - RAYON_EAU - 14, fill=BLANC,
            font=("Segoe UI", 11, "bold"), tags="graphe",
        )
        self.eaux[zone] = (formes, texte)
        self._actualiser_marecage(zone)

    def _actualiser_marecage(self, zone):
        """Change la couleur de l'eau et le compteur selon le remplissage."""
        formes, texte = self.eaux[zone]
        couleur = couleur_eau(zone.taux_remplissage())
        for forme in formes:
            # Un trait se colore avec "fill", un cercle aussi : même réglage
            self.itemconfig(forme, fill=couleur)

        message = f"{zone.nom} {zone.nombre_fourmis()}/{zone.capacite_max}"
        if zone.taux_remplissage() >= 1:
            message += "  Plein !"
        elif zone.bientot_plein():
            message += "  Bientôt plein !"
        self.itemconfig(texte, text=message, fill=OR if zone.bientot_plein() else BLANC)

    def couleur_equipe(self, nid):
        # "%" recommence la liste des couleurs s'il y a plus de nids que de couleurs
        return COULEURS_EQUIPES[self.graph.nids.index(nid) % len(COULEURS_EQUIPES)]

    def _dessiner_noeud(self, noeud, choisi):
        if isinstance(noeud, Nid):
            rayon, fond, bordure, epaisseur = 18, self.couleur_equipe(noeud), OR, 3
        elif isinstance(noeud, Nourriture):
            rayon, fond, bordure, epaisseur = RAYON_NOURRITURE, VERT, VERT_FONCE, 3
        else:
            rayon, fond, bordure, epaisseur = 15, BLEU, BLANC, 2

        # tkinter dessine un cercle à partir de deux coins opposés d'un carré
        x, y = self.positions[noeud]
        if noeud.est_fleuri():
            # Une couronne de fleurs entoure la salle
            for i in range(8):
                angle = i * math.pi / 4
                self._dessiner_fleur(
                    x + RAYON_COURONNE * math.cos(angle),
                    y + RAYON_COURONNE * math.sin(angle),
                    4,
                )
        cercle = self.create_oval(
            x - rayon,
            y - rayon,
            x + rayon,
            y + rayon,
            fill=fond,
            outline=bordure,
            width=epaisseur,
            tags="graphe",
        )

        if isinstance(noeud, Nourriture):
            self._creer_jauge(noeud, cercle)
        if isinstance(noeud, Nid):
            self.reserves[noeud] = self.create_text(
                x, y + rayon + 12, fill=OR, font=("TkDefaultFont", 9, "bold"), tags="graphe"
            )
            self._actualiser_reserve(noeud)
        if choisi:
            self.itemconfig(cercle, outline=OR, width=6)

    # ---------- Le stock de nourriture ----------

    def _creer_jauge(self, source, cercle):
        """Ajoute à une source son arc de stock et le nombre d'unités."""
        x, y = self.positions[source]
        r = RAYON_JAUGE
        jauge = self.create_arc(
            x - r, y - r, x + r, y + r,
            start=90, style=tk.ARC, outline=VERT, width=4, tags="graphe",
        )
        texte = self.create_text(
            x, y, fill="#000000", font=("TkDefaultFont", 9, "bold"), tags="graphe"
        )
        self.sources[source] = (cercle, jauge, texte)
        self._actualiser_source(source)

    def _actualiser_source(self, source):
        """Raccourcit l'arc selon le stock. Une source vide devient une salle."""
        cercle, jauge, texte = self.sources[source]
        x, y = self.positions[source]
        vide = source.quantite <= 0

        if vide:
            r, fond, bordure, epaisseur = 15, BLEU, BLANC, 2
        else:
            r, fond, bordure, epaisseur = RAYON_NOURRITURE, VERT, VERT_FONCE, 3
        self.coords(cercle, x - r, y - r, x + r, y + r)
        self.itemconfig(cercle, fill=fond, outline=bordure, width=epaisseur)

        part = source.quantite / max(1, source.quantite_initiale)
        etat = tk.HIDDEN if vide else tk.NORMAL
        # Une valeur négative tourne comme une montre. Un tour complet de 360
        # s'afficherait vide, d'où la limite à 359.9.
        self.itemconfig(jauge, extent=-min(359.9, 360 * part), state=etat)
        self.itemconfig(texte, text=str(source.quantite), state=etat)

    def _actualiser_reserve(self, nid):
        self.itemconfig(self.reserves[nid], text=f"réserve {nid.stock}")

    # ---------- La simulation ----------

    def afficher_image(self, en_mouvement=True):
        """Met à jour les phéromones, les fourmis et l'acide pour une image."""
        # En pause, le compteur s'arrête : les pattes et les nuages se figent
        if en_mouvement:
            self.compteur_images += 1
        self._actualiser_pheromones()
        for source in self.sources:
            self._actualiser_source(source)
        for nid in self.reserves:
            self._actualiser_reserve(nid)
        for zone in self.eaux:
            self._actualiser_marecage(zone)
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
        self.numero_suivant = 0

    def _actualiser_pheromones(self):
        """Épaissit chaque trait selon la quantité et cache les traits vides."""
        for (arete, type_pheromone), trait in self.traits.items():
            quantite = arete.quantite_totale(type_pheromone)
            self.itemconfig(
                trait,
                state=tk.NORMAL if quantite > 0 else tk.HIDDEN,
                width=1 + min(quantite, QUANTITE_AFFICHEE_MAX) / 6,
            )

    def _effacer_disparues(self):
        """Efface le dessin des fourmis qui ne sont plus dans le graphe."""
        presentes = set(self.graph.fourmis)
        # list() fait une copie : le dictionnaire change pendant la boucle
        for fourmi in list(self.sprites):
            if fourmi not in presentes:
                self.sprites.pop(fourmi).effacer()
                self.angles.pop(fourmi, None)

    def _actualiser_fourmis(self):
        self._effacer_disparues()

        for fourmi in self.graph.fourmis:
            if fourmi not in self.sprites:
                self.sprites[fourmi] = SpriteFourmi(
                    self,
                    self.numero_suivant,
                    self.couleur_equipe(fourmi.nid),
                    fourmi.type_fourmi,
                    fourmi.poid,
                )
                self.numero_suivant += 1
            # Le numéro reste le même quand d'autres fourmis meurent
            numero = self.sprites[fourmi].numero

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

            self.sprites[fourmi].placer(
                x,
                y,
                angle,
                phase,
                fourmi.est_vivante,
                fourmi.a_nourriture,
                fourmi.intoxication,
                self.compteur_images + numero,
                # Une guerrière sans charge perd son point vert, un pompier
                # qui abandonne perd son point bleu
                getattr(fourmi, "a_acide", True) and not getattr(fourmi, "abandon", False),
            )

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


def couleur_eau(taux):
    """Mélange les couleurs de COULEURS_EAU selon le taux de remplissage (0 à 1).

    Renvoie une couleur tkinter comme "#2b6cb0".
    """
    for (taux_a, couleur_a), (taux_b, couleur_b) in zip(COULEURS_EAU, COULEURS_EAU[1:]):
        if taux <= taux_b:
            t = (taux - taux_a) / (taux_b - taux_a)  # de 0 à 1 entre les deux paliers
            break
    else:
        t = 1.0  # au-delà du dernier palier
    rouge, vert, bleu = (round(a + (b - a) * t) for a, b in zip(couleur_a, couleur_b))
    return f"#{rouge:02x}{vert:02x}{bleu:02x}"
