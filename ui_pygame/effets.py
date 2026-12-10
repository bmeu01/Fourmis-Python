"""Tout ce qui change à chaque image : eau, phéromones, acide, nourriture, réserves."""

import math
import random

import pygame

from model.enums import TypePheromone
from model.nid import Nid
from model.nourriture import Nourriture
from ui_pygame import couleurs as C
from ui_pygame.decor import rayon_salle
from ui_pygame.dessin import bande, disque, ellipse, texte_ombre
from ui_pygame.traces_progressives import TracesProgressives

RAYON_EAU = 62
DEMI_LARGEUR_EAU = 42
LARGEUR_RIVE = 7
QUANTITE_AFFICHEE_MAX = 30  # au-delà, le trait de phéromone ne s'épaissit plus
ECART_PHEROMONE = 5
# Les couleurs sont fondues dans le sol des galeries : une trace, pas un fil
TRAITS_PHEROMONES = {
    TypePheromone.DEPLACEMENT: (C.melanger(C.TURQUOISE, C.FOND_GALERIE, 0.35), -1),
    TypePheromone.NOURRITURE: (C.melanger(C.VIOLET, C.FOND_GALERIE, 0.3), 1),
}
RAYON_NUAGE_MIN = 22
RAYON_NUAGE_PAR_TAUX = 45
RAYON_JAUGE = 31
GRAINES_MAX = 9


class Effets:
    def __init__(self, graph, positions):
        self.graph = graph
        self.positions = positions
        self.traces = TracesProgressives(graph)  # la part de chaque trace déjà parcourue
        self.halo = self._creer_halo()
        self.halos = {}  # {diamètre: halo à cette taille}
        self.calque = None  # image transparente de la taille de l'écran, pour l'acide
        self.nenuphars = self._placer_nenuphars()

    # ---------- Préparation ----------

    @staticmethod
    def _creer_halo():
        """Un disque vert dont la transparence augmente vers le bord."""
        taille = 128
        halo = pygame.Surface((taille, taille), pygame.SRCALPHA)
        for r in range(taille // 2, 0, -1):
            opacite = round(170 * (1 - r / (taille / 2)) ** 1.6)
            pygame.draw.circle(halo, (*C.VERT_NUAGE, opacite), (taille // 2, taille // 2), r)
        return halo

    def _halo(self, diametre):
        diametre = max(4, int(diametre))
        if diametre not in self.halos:
            if len(self.halos) > 300:
                self.halos.clear()
            self.halos[diametre] = pygame.transform.smoothscale(self.halo, (diametre, diametre))
        return self.halos[diametre]

    def _placer_nenuphars(self):
        """Des nénuphars dans l'eau, loin des pontons et des îles."""
        hasard = random.Random(11)
        nenuphars = {}
        for zone in self.graph.zones:
            iles = [self.positions[n] for n in zone.liste_noeuds]
            for noeud in zone.liste_noeuds:
                x, y = self.positions[noeud]
                for _ in range(5):
                    angle, d = hasard.uniform(0, 2 * math.pi), hasard.uniform(30, 54)
                    p = (x + math.cos(angle) * d, y + math.sin(angle) * d)
                    loin_des_iles = all(math.dist(p, ile) > 30 for ile in iles)
                    loin_des_pontons = all(self._distance_ponton(p, a) > 14 for a in zone.aretes_internes())
                    if loin_des_iles and loin_des_pontons:
                        nenuphars.setdefault(zone, []).append((p, hasard.uniform(5, 8), hasard.uniform(0, 2 * math.pi), hasard.random() < 0.3))
        return nenuphars

    def _distance_ponton(self, p, arete):
        (x1, y1), (x2, y2) = self.positions[arete.depart], self.positions[arete.arrive]
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, ((p[0] - x1) * dx + (p[1] - y1) * dy) / max(1e-9, dx * dx + dy * dy)))
        return math.dist(p, (x1 + dx * t, y1 + dy * t))

    # ---------- L'eau, sous le décor ----------

    def dessiner_eau(self, ecran, cam, temps):
        z = cam.zoom
        for zone in self.graph.zones:
            eau = C.couleur_eau(zone.taux_remplissage())
            rive = C.melanger(eau, (112, 92, 56), 0.55)
            aretes = zone.aretes_internes()
            for couleur, extra in ((rive, LARGEUR_RIVE), (eau, 0)):
                for a in aretes:
                    bande(ecran, couleur, cam.ecran(self.positions[a.depart]), cam.ecran(self.positions[a.arrive]), (DEMI_LARGEUR_EAU + extra) * z)
                for noeud in zone.liste_noeuds:
                    disque(ecran, couleur, cam.ecran(self.positions[noeud]), (RAYON_EAU + extra) * z)
            # Des reflets clairs qui glissent lentement
            reflet = C.clair(eau, 0.3)
            for i, noeud in enumerate(zone.liste_noeuds):
                x, y = self.positions[noeud]
                for j in range(2):
                    angle = temps * 0.3 + i * 1.7 + j * 2.5
                    p = cam.ecran((x + math.cos(angle) * 36, y + math.sin(angle * 0.8) * 30))
                    pygame.draw.ellipse(ecran, reflet, pygame.Rect(p[0] - 9 * z, p[1] - 2 * z, 18 * z, 4 * z), max(1, round(z)))
            for p, r, angle, fleurie in self.nenuphars.get(zone, []):
                c = cam.ecran(p)
                disque(ecran, C.sombre(C.NENUPHAR, 0.35), c, (r + 0.8) * z)
                disque(ecran, C.NENUPHAR, c, r * z)
                encoche = [c, (c[0] + math.cos(angle - 0.35) * r * 1.2 * z, c[1] + math.sin(angle - 0.35) * r * 1.2 * z),
                           (c[0] + math.cos(angle + 0.35) * r * 1.2 * z, c[1] + math.sin(angle + 0.35) * r * 1.2 * z)]
                pygame.draw.polygon(ecran, eau, encoche)
                if fleurie:
                    disque(ecran, (250, 190, 215), (c[0] - r * 0.3 * z, c[1] - r * 0.2 * z), r * 0.45 * z)
                    disque(ecran, C.COEUR_FLEUR, (c[0] - r * 0.3 * z, c[1] - r * 0.2 * z), r * 0.18 * z)

    # ---------- Les phéromones ----------

    def dessiner_pheromones(self, ecran, cam, en_avant=None):
        """Les traces de phéromones. Avec "en_avant" (des nids), les autres équipes pâlissent."""
        z = cam.zoom
        for arete in self.graph.aretes:
            if not arete.pheromones:
                continue
            a, b = cam.ecran(self.positions[arete.depart]), cam.ecran(self.positions[arete.arrive])
            longueur = math.dist(a, b)
            if longueur < 1:
                continue
            ux, uy = (b[0] - a[0]) / longueur, (b[1] - a[1]) / longueur
            nx, ny = -uy, ux
            # La trace s'arrête au bord des salles
            ra, rb = rayon_salle(arete.depart) * z, rayon_salle(arete.arrive) * z
            if ra + rb >= longueur:
                continue
            a = (a[0] + ux * ra, a[1] + uy * ra)
            b = (b[0] - ux * rb, b[1] - uy * rb)
            visible = longueur - ra - rb  # la fourmi va de centre à centre, la trace de bord à bord
            for type_pheromone, (couleur, cote) in TRAITS_PHEROMONES.items():
                nettes = estompees = 0.0
                for (nid, sorte), pheromone in arete.pheromones.items():
                    if sorte is not type_pheromone:
                        continue
                    if en_avant and nid not in en_avant:
                        estompees += pheromone.quantite
                    else:
                        nettes += pheromone.quantite
                d = ECART_PHEROMONE * z * cote
                debut, fin = (a[0] + nx * d, a[1] + ny * d), (b[0] + nx * d, b[1] + ny * d)
                # Seulement la partie déjà parcourue : depuis le départ, et depuis l'arrivée
                p_depart, p_arrivee = self.traces.parts(arete, type_pheromone)
                t_depart = min(max((p_depart * longueur - ra) / visible, 0.0), 1.0)
                t_arrivee = min(max((p_arrivee * longueur - rb) / visible, 0.0), 1.0)
                if t_depart + t_arrivee >= 1:
                    morceaux = [(debut, fin)]
                else:
                    morceaux = [(debut, _entre(debut, fin, t_depart)), (_entre(fin, debut, t_arrivee), fin)]
                for m_debut, m_fin in morceaux:
                    if m_debut == m_fin:
                        continue
                    if estompees > 0 and nettes <= 0:
                        # Presque fondue dans le sol : la trace d'une équipe qui n'est pas en avant
                        pygame.draw.line(ecran, C.melanger(couleur, C.FOND_GALERIE, 0.8), m_debut, m_fin,
                                         max(1, round(z)))
                    if nettes > 0:
                        largeur = max(1, round((1 + 2.5 * min(nettes, QUANTITE_AFFICHEE_MAX)
                                                / QUANTITE_AFFICHEE_MAX) * z))
                        pygame.draw.line(ecran, couleur, m_debut, m_fin, largeur)

    # ---------- L'acide ----------

    def dessiner_acide(self, ecran, cam, temps):
        z = cam.zoom
        aretes = [a for a in self.graph.aretes if a.taux_acide > 0]
        noeuds = [n for n in self.graph.noeuds if n.taux_acide > 0]
        if not aretes and not noeuds:
            return
        if self.calque is None or self.calque.get_size() != ecran.get_size():
            self.calque = pygame.Surface(ecran.get_size(), pygame.SRCALPHA)
        self.calque.fill((0, 0, 0, 0))
        for arete in aretes:
            a, b = cam.ecran(self.positions[arete.depart]), cam.ecran(self.positions[arete.arrive])
            bande(self.calque, C.VERT_ACIDE, a, b, (1.5 + arete.taux_acide * 4.5) * z)
        self.calque.set_alpha(105)
        ecran.blit(self.calque, (0, 0))

        for noeud in noeuds:
            x, y = cam.ecran(self.positions[noeud])
            rayon = (RAYON_NUAGE_MIN + noeud.taux_acide * RAYON_NUAGE_PAR_TAUX) * z
            halo = self._halo(rayon * 2)
            ecran.blit(halo, halo.get_rect(center=(x, y)))
            # Trois taches qui tournent, puis des bulles qui montent
            for i in range(3):
                angle = temps * 0.9 + i * 2.1
                tache = self._halo(rayon * 0.9)
                ecran.blit(tache, tache.get_rect(center=(x + math.cos(angle) * rayon * 0.35, y + math.sin(angle) * rayon * 0.35)))
            for i in range(6):
                montee = (temps * 18 + i * 37) % (rayon * 1.2)
                bx = x + math.sin(i * 2.3 + temps) * rayon * 0.45
                by = y + rayon * 0.4 - montee
                r = max(1, (2 + i % 3) * z)
                pygame.draw.circle(ecran, C.clair(C.VERT_ACIDE, 0.5), (bx, by), r, max(1, round(z)))

    # ---------- La nourriture et les réserves ----------

    def dessiner_salles(self, ecran, cam, polices, temps, noeud_choisi=None):
        z = cam.zoom
        for noeud in self.graph.noeuds:
            centre = cam.ecran(self.positions[noeud])
            if isinstance(noeud, Nourriture) and noeud.quantite > 0:
                self._source(ecran, noeud, centre, z, polices)
            if isinstance(noeud, Nid):
                r = rayon_salle(noeud) * z
                texte_ombre(ecran, polices["petite"], f"réserve {noeud.stock}", C.OR, (centre[0], centre[1] + r + 12 * z))
            if noeud is noeud_choisi:
                r = (rayon_salle(noeud) + 6 + 2 * math.sin(temps * 6)) * z
                pygame.draw.circle(ecran, C.OR, centre, r, max(2, round(2.5 * z)))

        for zone in self.graph.zones:
            haut = min((self.positions[n] for n in zone.liste_noeuds), key=lambda p: p[1])
            message = f"{zone.nom}  {zone.nombre_fourmis()}/{zone.capacite_max}"
            if zone.taux_remplissage() >= 1:
                message += "  Plein !"
            elif zone.bientot_plein():
                message += "  Bientôt plein !"
            couleur = C.OR if zone.bientot_plein() else C.TEXTE
            centre = cam.ecran((haut[0], haut[1] - RAYON_EAU - 16))
            texte_ombre(ecran, polices["moyenne"], message, couleur, centre)

    def _source(self, ecran, source, centre, z, polices):
        part = source.quantite / max(1, source.quantite_initiale)
        # Une feuille sous un tas de graines : moins il en reste, moins il y a de graines
        x, y = centre
        ellipse(ecran, C.sombre(C.FEUILLE, 0.35), (x, y), 14 * z, 9 * z)
        ellipse(ecran, C.FEUILLE, (x, y), 12.5 * z, 7.8 * z)
        pygame.draw.line(ecran, C.sombre(C.FEUILLE, 0.3), (x - 11 * z, y), (x + 11 * z, y), max(1, round(z)))
        graines = max(1, math.ceil(GRAINES_MAX * part))
        for i in range(graines):
            angle = i * 2.4
            d = 2.2 * math.sqrt(i) * z
            p = (x + math.cos(angle) * d * 1.4, y + math.sin(angle) * d)
            ellipse(ecran, C.GRAINE_FONCE, p, 3.4 * z, 2.6 * z)
            ellipse(ecran, C.GRAINE, p, 2.7 * z, 2.0 * z)
            disque(ecran, C.clair(C.GRAINE, 0.5), (p[0] - 0.8 * z, p[1] - 0.7 * z), 0.8 * z)
        # La jauge du stock, qui tourne comme une montre
        r = RAYON_JAUGE * z
        rect = pygame.Rect(x - r, y - r, 2 * r, 2 * r)
        pygame.draw.circle(ecran, C.sombre(C.VERT_ACIDE, 0.7), centre, r, max(2, round(3 * z)))
        if part > 0.003:
            pygame.draw.arc(ecran, (110, 220, 70), rect, math.pi / 2 - 2 * math.pi * part, math.pi / 2, max(2, round(3 * z)))
        texte_ombre(ecran, polices["petite"], str(source.quantite), C.TEXTE, (x, y + r + 9 * z))


def _entre(p, q, t):
    """Le point à la fraction t du segment de p à q."""
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
