"""Le décor fixe : galeries, salles, nids, fleurs, pontons, racines et cailloux.

Il est dessiné une seule fois dans une grande image transparente, posée par-dessus
la terre et l'eau. Il est refait seulement quand le zoom ou le graphe change.
"""

import math
import random

import pygame

from model.nid import Nid
from model.nourriture import Nourriture
from ui_pygame import couleurs as C
from ui_pygame.dessin import bande, disque, ellipse, fleur, polygone, texte_ombre

MARGE = 150  # unités autour du graphe, pour l'eau et les racines
RAYONS_SALLE = {Nid: 34, Nourriture: 26}  # les autres salles : RAYON_SALLE
RAYON_SALLE = 22
RAYON_ILE = 19
BORD = 3  # épaisseur du bord sombre d'une salle
DEMI_GALERIE = 12.5  # demi-largeur d'une galerie, bord compris
DEMI_SOL_GALERIE = 9.5
ESPACE_FLEURS = 15
ESPACE_FLECHES = 24
ESPACE_PLANCHES = 5.5


def rayon_salle(noeud):
    if noeud.zone is not None:
        return RAYON_ILE
    return RAYONS_SALLE.get(type(noeud), RAYON_SALLE)


def couleur_equipe(graph, nid):
    return C.COULEURS_EQUIPES[graph.nids.index(nid) % len(C.COULEURS_EQUIPES)]


def bornes(positions):
    """Le rectangle du monde à dessiner : (x0, y0, x1, y1)."""
    if not positions:
        return (0, 0, 800, 600)
    xs = [x for x, _ in positions.values()]
    ys = [y for _, y in positions.values()]
    return (min(xs) - MARGE, min(ys) - MARGE, max(xs) + MARGE, max(ys) + MARGE)


class Terrain:
    def __init__(self, graph, positions):
        self.graph = graph
        self.positions = positions

    def construire(self, zoom, police_nom):
        """Renvoie (image, coin haut-gauche du monde) au zoom demandé."""
        x0, y0, x1, y1 = bornes(self.positions)
        taille = (max(1, math.ceil((x1 - x0) * zoom)), max(1, math.ceil((y1 - y0) * zoom)))
        image = pygame.Surface(taille, pygame.SRCALPHA)
        z = zoom
        # Le même tirage à chaque fois : le décor ne bouge pas quand on zoome
        hasard = random.Random(7)

        def e(p):
            return ((p[0] - x0) * z, (p[1] - y0) * z)

        self._racines_et_cailloux(image, e, z, hasard, (x0, y0, x1, y1))

        aretes_terre = [a for a in self.graph.aretes if a.zone_traversee() is None]
        pontons = [a for a in self.graph.aretes if a.zone_traversee() is not None]

        # Les bords d'abord, puis les sols : les croisements se fondent
        for a in aretes_terre:
            bande(image, C.BORD_GALERIE, e(self.positions[a.depart]), e(self.positions[a.arrive]), DEMI_GALERIE * z)
        for a in aretes_terre:
            self._sol_galerie(image, a, e, z)
        for a in pontons:
            self._ponton(image, a, e, z)
        for noeud in self.graph.noeuds:
            self._salle(image, noeud, e, z, hasard, police_nom)
        for a in aretes_terre:
            if a.est_fleuri():
                self._fleurs_le_long(image, a, e, z, hasard)
        return image, (x0, y0)

    # ---------- Le fond ----------

    def _loin_de_l_eau(self, p, distance):
        for zone in self.graph.zones:
            for noeud in zone.liste_noeuds:
                if math.dist(p, self.positions[noeud]) < distance:
                    return False
        return True

    def _racines_et_cailloux(self, image, e, z, hasard, rect):
        x0, y0, x1, y1 = rect
        # Des racines qui descendent depuis le haut du terrain
        for _ in range(int((x1 - x0) / 220)):
            x, y = hasard.uniform(x0, x1), y0
            epaisseur = hasard.uniform(2.0, 4.0)
            points = [(x, y)]
            for _ in range(hasard.randint(4, 8)):
                x += hasard.uniform(-35, 35)
                y += hasard.uniform(25, 60)
                points.append((x, y))
            for a, b in zip(points, points[1:]):
                if self._loin_de_l_eau(b, 110):
                    bande(image, C.sombre(C.RACINE, 0.3), e(a), e(b), (epaisseur + 0.8) * z)
                    bande(image, C.RACINE, e(a), e(b), epaisseur * z)
                    bande(image, C.clair(C.RACINE, 0.12), e(a), e(b), epaisseur * 0.35 * z)
                    epaisseur = max(1.2, epaisseur * 0.85)
        # Des cailloux un peu partout
        for _ in range(int((x1 - x0) * (y1 - y0) / 26000)):
            p = (hasard.uniform(x0, x1), hasard.uniform(y0, y1))
            if not self._loin_de_l_eau(p, 100):
                continue
            rx, ry = hasard.uniform(3, 9), hasard.uniform(2.5, 6.5)
            teinte = C.melanger(C.CAILLOU, C.SOL, hasard.uniform(0, 0.4))
            ellipse(image, C.sombre(teinte, 0.4), e(p), (rx + 1) * z, (ry + 1) * z)
            ellipse(image, teinte, e(p), rx * z, ry * z)
            ellipse(image, C.clair(teinte, 0.25), e((p[0] - rx * 0.25, p[1] - ry * 0.3)), rx * 0.45 * z, ry * 0.35 * z)

    # ---------- Les galeries ----------

    def _sol_galerie(self, image, arete, e, z):
        a, b = e(self.positions[arete.depart]), e(self.positions[arete.arrive])
        sol = C.melanger(C.FOND_GALERIE, C.MOUSSE, 0.55) if arete.est_fleuri() else C.FOND_GALERIE
        bande(image, sol, a, b, DEMI_SOL_GALERIE * z)
        bande(image, C.clair(sol, 0.12), a, b, 1.8 * z)  # le chemin usé au milieu

        if not arete.double_sens:
            # Des chevrons sombres montrent le seul sens permis
            longueur = math.dist(a, b)
            ux, uy = (b[0] - a[0]) / longueur, (b[1] - a[1]) / longueur
            pas = ESPACE_FLECHES * z
            t = pas
            while t < longueur - pas * 0.5:
                cx, cy = a[0] + ux * t, a[1] + uy * t
                pointe = (cx + ux * 3 * z, cy + uy * 3 * z)
                gauche = (cx - ux * 2 * z - uy * 4 * z, cy - uy * 2 * z + ux * 4 * z)
                droite = (cx - ux * 2 * z + uy * 4 * z, cy - uy * 2 * z - ux * 4 * z)
                pygame.draw.lines(image, C.sombre(sol, 0.45), False, [gauche, pointe, droite], max(2, round(1.8 * z)))
                t += pas

    def _fleurs_le_long(self, image, arete, e, z, hasard):
        a, b = e(self.positions[arete.depart]), e(self.positions[arete.arrive])
        longueur = math.dist(a, b)
        if longueur < 1:
            return
        ux, uy = (b[0] - a[0]) / longueur, (b[1] - a[1]) / longueur
        nombre = int(longueur / (ESPACE_FLEURS * z))
        for i in range(1, nombre):
            t = i / nombre * longueur
            cote = 1 if i % 2 else -1
            ecart = (DEMI_GALERIE + 2.5) * z * cote
            p = (a[0] + ux * t - uy * ecart, a[1] + uy * t + ux * ecart)
            feuille = (p[0] - uy * 3 * z * cote, p[1] + ux * 3 * z * cote)
            ellipse(image, C.FEUILLE, feuille, 2.6 * z, 1.6 * z)
            fleur(image, p, 3.1 * z, hasard.choice(C.PETALES), C.COEUR_FLEUR)

    # ---------- Le marécage ----------

    def _ponton(self, image, arete, e, z):
        """Un ponton de planches au-dessus de l'eau."""
        a, b = e(self.positions[arete.depart]), e(self.positions[arete.arrive])
        longueur = math.dist(a, b)
        if longueur < 1:
            return
        ux, uy = (b[0] - a[0]) / longueur, (b[1] - a[1]) / longueur
        for cote in (-1, 1):
            decal = (-uy * 6 * z * cote, ux * 6 * z * cote)
            bande(image, C.BOIS_FONCE, (a[0] + decal[0], a[1] + decal[1]), (b[0] + decal[0], b[1] + decal[1]), 1.4 * z)
        pas = ESPACE_PLANCHES * z
        t, numero = 0.0, 0
        while t < longueur:
            cx, cy = a[0] + ux * t, a[1] + uy * t
            l, w = 2.1 * z, 7.5 * z
            coins = [
                (cx + ux * l - uy * w, cy + uy * l + ux * w),
                (cx + ux * l + uy * w, cy + uy * l - ux * w),
                (cx - ux * l + uy * w, cy - uy * l - ux * w),
                (cx - ux * l - uy * w, cy - uy * l + ux * w),
            ]
            teinte = C.BOIS if numero % 2 else C.sombre(C.BOIS, 0.12)
            polygone(image, C.BOIS_FONCE, coins)
            interieur = [((x - cx) * 0.8 + cx, (y - cy) * 0.86 + cy) for x, y in coins]
            polygone(image, teinte, interieur)
            t += pas
            numero += 1

    # ---------- Les salles ----------

    def _salle(self, image, noeud, e, z, hasard, police_nom):
        centre = e(self.positions[noeud])
        r = rayon_salle(noeud) * z

        if noeud.zone is not None:
            # Une île de boue couverte de mousse, avec des touffes de roseaux
            disque(image, C.sombre(C.MOUSSE, 0.25), centre, r + 2.5 * z)
            disque(image, C.BOUE, centre, r)
            disque(image, C.clair(C.BOUE, 0.12), (centre[0] - r * 0.2, centre[1] - r * 0.25), r * 0.55)
            for i in range(5):
                angle = i * 2 * math.pi / 5 + 0.4
                bx, by = centre[0] + math.cos(angle) * r, centre[1] + math.sin(angle) * r
                for j in (-1, 0, 1):
                    pointe = (bx + math.cos(angle + j * 0.4) * 7 * z, by + math.sin(angle + j * 0.4) * 7 * z)
                    pygame.draw.line(image, (70, 120, 50), (bx, by), pointe, max(1, round(1.4 * z)))
            return

        fleurie = noeud.est_fleuri()
        disque(image, C.BORD_GALERIE, centre, r + BORD * z)
        # Le sol est plus clair au centre : la salle paraît creusée
        for i in range(10):
            part = i / 9
            bord = C.melanger(C.FOND_SALLE_BORD, C.MOUSSE, 0.45) if fleurie else C.FOND_SALLE_BORD
            milieu = C.melanger(C.FOND_SALLE_CENTRE, C.MOUSSE, 0.45) if fleurie else C.FOND_SALLE_CENTRE
            couleur = C.melanger(bord, milieu, part)
            if i == 0:
                disque(image, couleur, centre, r)
            else:
                # Sans lissage à l'intérieur : le lissage dessinerait des anneaux
                pygame.draw.circle(image, couleur, centre, r * (1 - part * 0.55))
        for _ in range(3):  # quelques graviers
            angle, d = hasard.uniform(0, 2 * math.pi), hasard.uniform(0.3, 0.8) * r
            disque(image, C.sombre(C.FOND_SALLE_BORD, 0.3), (centre[0] + math.cos(angle) * d, centre[1] + math.sin(angle) * d), 1.3 * z)

        if fleurie:
            for i in range(10):
                angle = i * 2 * math.pi / 10
                p = (centre[0] + math.cos(angle) * (r + 6 * z), centre[1] + math.sin(angle) * (r + 6 * z))
                fleur(image, p, 3.4 * z, C.PETALES[i % len(C.PETALES)], C.COEUR_FLEUR)

        if isinstance(noeud, Nid):
            self._nid(image, noeud, centre, r, z, police_nom)

    def _nid(self, image, nid, centre, r, z, police_nom):
        couleur = couleur_equipe(self.graph, nid)
        pygame.draw.circle(image, C.sombre(couleur, 0.2), centre, r - 3 * z, max(2, round(2.5 * z)))
        # Des oeufs et une larve au fond du nid
        for dx, dy, angle in ((-9, 6, 0.3), (-4, 10, -0.2), (-11, 0, 0.6), (-5, 3, 0.1), (1, 9, -0.4)):
            p = (centre[0] + dx * z, centre[1] + dy * z)
            ellipse(image, (214, 204, 182), p, 3.3 * z, 2.3 * z)
            ellipse(image, (250, 246, 232), (p[0] - 0.5 * z, p[1] - 0.5 * z), 2.6 * z, 1.7 * z)
        larve = (centre[0] + 8 * z, centre[1] - 6 * z)
        for i in range(5):
            disque(image, (238, 226, 196), (larve[0] + i * 1.8 * z, larve[1] + math.sin(i) * 1.6 * z), (2.8 - i * 0.3) * z)
        # Le fanion de l'équipe
        pied = (centre[0] + r * 0.55, centre[1] - r * 0.55)
        haut = (pied[0], pied[1] - 26 * z)
        bande(image, C.BOIS_FONCE, pied, haut, 1.2 * z)
        polygone(image, C.sombre(couleur, 0.35), [haut, (haut[0] + 17 * z, haut[1] + 5 * z), (haut[0], haut[1] + 11 * z)])
        polygone(image, couleur, [(haut[0] + 1 * z, haut[1] + 1.5 * z), (haut[0] + 14 * z, haut[1] + 5 * z), (haut[0] + 1 * z, haut[1] + 9 * z)])
        texte_ombre(image, police_nom, nid.nom_equipe, C.clair(couleur, 0.3), (centre[0], centre[1] - r - 34 * z))
