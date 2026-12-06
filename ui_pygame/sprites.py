"""Le dessin des fourmis vues de dessus, avec un style par métier.

- exploratrice : fine, abdomen rayé, très longues antennes à bouts dorés ;
- voleuse : tenue sombre, masque de bandit, sac de butin sur le dos ;
- guerrière : grosse tête, mandibules en faucille, épines et glande à acide ;
- pompier : casque jaune, réservoir d'eau sur le dos et tuyau jusqu'à la tête.

Chaque fourmi est dessinée une fois en grand (SURECHANTILLON fois la taille
finale) puis réduite : la réduction lisse les bords. L'image est gardée en
mémoire, puis tournée dans DIRECTIONS directions, elles aussi gardées.
"""

import math
from typing import NamedTuple

import pygame

from model.enums import TypeFourmi
from ui_pygame.couleurs import BLANC, NOIR, clair, melanger, sombre

SURECHANTILLON = 4
UNITE = 1.0  # pixels par unité de dessin, au zoom 1, pour une fourmi de poids 1
CROISSANCE_PAR_POIDS = 0.15  # +15 % de taille par unité de poids
LARGEUR, HAUTEUR = 38, 26  # taille du dessin, en unités
CX, CY = 19, 13  # milieu de la fourmi dans le dessin ; elle regarde vers la droite
DIRECTIONS = 48
IMAGES_DE_MARCHE = 4
NIVEAUX_INTOXICATION = 5
AMPLITUDE_PAS = 2.2
MAX_IMAGES_TOURNEES = 8000  # au-delà, la mémoire des images tournées est vidée

MORTE = (110, 104, 98)
MORTE_EMPOISONNEE = (46, 125, 30)
CORPS_INTOXIQUE = (79, 227, 61)
MIETTE = (120, 205, 60)
CASQUE = (250, 200, 40)
RESERVOIR = (58, 141, 222)
METAL = (205, 205, 215)
TOILE_SAC = (198, 162, 108)
GLANDE_PLEINE = (173, 255, 47)
GLANDE_VIDE = (96, 112, 70)
BOUT_ANTENNE = (255, 214, 90)

# Les trois pattes d'un côté : (attache, genou, pied), côté y positif
PATTES = (
    ((1.8, 1.4), (4.2, 5.2), (7.6, 7.4)),  # avant
    ((0.4, 1.6), (0.2, 5.8), (-0.8, 8.8)),  # milieu
    ((-1.0, 1.4), (-4.6, 5.2), (-9.0, 7.8)),  # arrière
)


class Etat(NamedTuple):
    """Tout ce qui change l'apparence d'une fourmi. Sert de clé de mémoire."""

    type_fourmi: TypeFourmi
    couleur: tuple
    image: int  # position des pattes, de 0 à IMAGES_DE_MARCHE - 1
    intoxication: int  # de 0 à NIVEAUX_INTOXICATION
    morte: bool = False
    empoisonnee: bool = False
    charge: bool = False  # porte de la nourriture
    acide: bool = True  # guerrière : sa glande est pleine
    abandon: bool = False  # pompier qui a abandonné


class Pinceau:
    """Dessine avec des coordonnées de fourmi (en unités) sur une grande image."""

    def __init__(self, surface, echelle):
        self.surface = surface
        self.s = echelle

    def pt(self, x, y):
        return ((x + CX) * self.s, (y + CY) * self.s)

    def ellipse(self, couleur, x, y, rx, ry):
        rect = pygame.Rect(0, 0, max(1, round(2 * rx * self.s)), max(1, round(2 * ry * self.s)))
        rect.center = self.pt(x, y)
        pygame.draw.ellipse(self.surface, couleur, rect)

    def cercle(self, couleur, x, y, r):
        pygame.draw.circle(self.surface, couleur, self.pt(x, y), max(1, r * self.s))

    def partie(self, couleur, x, y, rx, ry, contour=0.7):
        """Une partie du corps : un contour sombre, la couleur puis un reflet."""
        self.ellipse(sombre(couleur, 0.62), x, y, rx + contour, ry + contour)
        self.ellipse(couleur, x, y, rx, ry)
        self.ellipse(clair(couleur, 0.38), x + rx * 0.18, y - ry * 0.38, rx * 0.5, ry * 0.32)

    def trait(self, couleur, points, epaisseur):
        """Une ligne brisée aux bouts arrondis."""
        pts = [self.pt(*p) for p in points]
        largeur = max(1, round(epaisseur * self.s))
        pygame.draw.lines(self.surface, couleur, False, pts, largeur)
        for p in pts:
            pygame.draw.circle(self.surface, couleur, p, largeur / 2)

    def polygone(self, couleur, points):
        pygame.draw.polygon(self.surface, couleur, [self.pt(*p) for p in points])

    def rectangle(self, couleur, x0, y0, x1, y1, arrondi):
        a, b = self.pt(x0, y0), self.pt(x1, y1)
        rect = pygame.Rect(a, (b[0] - a[0], b[1] - a[1]))
        pygame.draw.rect(self.surface, couleur, rect, border_radius=round(arrondi * self.s))


# ---------- Les parties communes ----------


def pattes(p, couleur, etat, epaisseur=0.75):
    phase = etat.image * 2 * math.pi / IMAGES_DE_MARCHE
    for numero, (attache, genou, pied) in enumerate(PATTES):
        for cote in (-1, 1):
            if etat.morte:
                # Une fourmi morte replie ses pattes sous elle
                g = (genou[0] * 0.6, 4.2)
                f = (attache[0] + (genou[0] - attache[0]) * 0.3, 2.6)
            else:
                # Marche en trépied : avant et arrière d'un côté avec le milieu de l'autre
                groupe = (numero + (cote > 0)) % 2
                decalage = AMPLITUDE_PAS * math.sin(phase + groupe * math.pi)
                g = (genou[0] + decalage * 0.5, genou[1])
                f = (pied[0] + decalage, pied[1])
            points = [(attache[0], attache[1] * cote), (g[0], g[1] * cote), (f[0], f[1] * cote)]
            p.trait(couleur, points, epaisseur)


def antennes(p, couleur, etat, depart_x, longueur=1.0, bout=None):
    for cote in (-1, 1):
        if etat.morte:
            points = [(depart_x, 1.0 * cote), (depart_x + 1.6, 3.8 * cote), (depart_x + 0.6, 6.0 * cote)]
        else:
            points = [
                (depart_x, 1.0 * cote),
                (depart_x + 3.2 * longueur, 3.6 * cote),
                (depart_x + 6.4 * longueur, 2.6 * cote),
            ]
        p.trait(couleur, points, 0.6)
        if bout and not etat.morte:
            p.cercle(bout, *points[-1], 0.85)


def yeux(p, x, y, r):
    for cote in (-1, 1):
        p.cercle(NOIR, x, y * cote, r)
        p.cercle(BLANC, x + 0.3 * r, y * cote - 0.35 * r, r * 0.38)


def mandibules(p, couleur, devant_x):
    for cote in (-1, 1):
        p.trait(couleur, [(devant_x - 0.6, 1.0 * cote), (devant_x + 1.1, 0.3 * cote)], 0.65)


def miette(p, x):
    p.ellipse(sombre(MIETTE, 0.55), x, 0, 2.2, 1.9)
    p.ellipse(MIETTE, x, 0, 1.7, 1.4)
    p.ellipse(clair(MIETTE, 0.45), x + 0.3, -0.5, 0.7, 0.45)


# ---------- Un dessin par métier ----------


def exploratrice(p, c, etat):
    jambes = sombre(c, 0.55)
    pattes(p, jambes, etat)
    antennes(p, jambes, etat, 7.6, longueur=1.3, bout=BOUT_ANTENNE)
    p.partie(c, -7.8, 0, 5.8, 4.2)
    for x in (-10.2, -7.8, -5.4):  # rayures claires de l'abdomen
        p.trait(clair(c, 0.3), [(x - 0.4, -3.3), (x + 0.3, 0), (x - 0.4, 3.3)], 0.45)
    p.partie(c, -2.3, 0, 1.3, 1.1)
    p.partie(c, 0.8, 0, 3.3, 2.0)
    p.partie(c, 6.0, 0, 2.9, 2.7)
    yeux(p, 7.0, 1.8, 1.05)
    mandibules(p, jambes, 8.9)
    if etat.charge:
        miette(p, 10.8)


def voleuse(p, c, etat):
    c = sombre(c, 0.25)  # une tenue sombre pour passer inaperçue
    jambes = sombre(c, 0.6)
    pattes(p, jambes, etat)
    antennes(p, jambes, etat, 7.4)
    p.partie(c, -7.4, 0, 5.3, 3.9)
    p.partie(c, -2.2, 0, 1.2, 1.0)
    p.partie(c, 0.8, 0, 3.3, 2.0)
    for x in (0.0, 1.6):  # maillot rayé
        p.trait(sombre(c, 0.55), [(x, -1.7), (x, 1.7)], 0.55)
    p.partie(c, 6.0, 0, 2.8, 2.6)
    # Le masque de bandit et ses deux rubans qui flottent derrière
    p.trait(NOIR, [(5.6, -2.6), (3.8, -4.2)], 0.6)
    p.trait(NOIR, [(5.4, -2.3), (3.4, -3.2)], 0.5)
    p.ellipse(NOIR, 6.7, 0, 1.4, 2.9)
    for cote in (-1, 1):
        p.cercle(BLANC, 6.9, 1.3 * cote, 0.6)
        p.cercle(NOIR, 7.15, 1.3 * cote, 0.28)
    mandibules(p, jambes, 8.8)
    # Le sac de butin sur le dos : plus gros quand il est plein
    r = 4.7 if etat.charge else 3.7
    p.cercle(sombre(TOILE_SAC, 0.55), -8.0, 0, r + 0.6)
    p.cercle(TOILE_SAC, -8.0, 0, r)
    p.cercle(clair(TOILE_SAC, 0.3), -7.3, -r * 0.35, r * 0.4)
    p.trait(sombre(TOILE_SAC, 0.35), [(-9.8, 0.6), (-8.6, 1.6), (-9.4, 2.4)], 0.35)  # couture
    noeud = -8.0 + r
    p.polygone(sombre(TOILE_SAC, 0.25), [(noeud - 0.6, -1.1), (noeud + 1.4, 0), (noeud - 0.6, 1.1)])
    if etat.charge:
        p.ellipse(sombre(MIETTE, 0.5), -7.2, -2.4, 1.6, 1.2)
        p.ellipse(MIETTE, -7.2, -2.4, 1.2, 0.9)


def guerriere(p, c, etat):
    jambes = sombre(c, 0.55)
    pattes(p, jambes, etat, epaisseur=0.95)
    antennes(p, jambes, etat, 8.4, longueur=0.9)
    # Les mandibles en faucille, dessinées avant la tête
    for cote in (-1, 1):
        lame = [(9.0, 1.7), (11.4, 3.2), (14.0, 0.7), (11.6, 1.5), (9.8, 0.7)]
        p.polygone(sombre(c, 0.65), [(x, y * cote) for x, y in lame])
        p.polygone(sombre(c, 0.45), [(11.9, 1.4 * cote), (12.5, 0.4 * cote), (12.8, 1.2 * cote)])
    p.partie(c, -8.2, 0, 6.2, 4.6)
    for x in (-10.8, -8.2, -5.6):  # plaques d'armure
        p.trait(sombre(c, 0.4), [(x - 0.4, -3.9), (x + 0.4, 0), (x - 0.4, 3.9)], 0.55)
    # La glande à acide au bout de l'abdomen
    if etat.acide and not etat.morte:
        p.cercle(melanger(GLANDE_PLEINE, c, 0.5), -14.3, 0, 2.5)
        p.cercle(GLANDE_PLEINE, -14.3, 0, 1.8)
        p.cercle(clair(GLANDE_PLEINE, 0.7), -14.0, -0.5, 0.7)
    else:
        p.cercle(GLANDE_VIDE, -14.1, 0, 1.3)
    p.partie(c, -2.4, 0, 1.4, 1.2)
    for cote in (-1, 1):  # épines du thorax
        p.polygone(sombre(c, 0.35), [(-0.6, 2.0 * cote), (0.0, 4.4 * cote), (1.5, 2.0 * cote)])
    p.partie(c, 0.6, 0, 3.6, 2.4)
    p.partie(c, 6.8, 0, 3.8, 3.5)
    p.trait(sombre(c, 0.35), [(4.4, 0), (8.0, 0)], 0.55)  # crête du casque naturel
    yeux(p, 8.0, 2.2, 0.85)
    for cote in (-1, 1):  # sourcils froncés
        p.trait(NOIR, [(8.9, 1.3 * cote), (7.4, 3.0 * cote)], 0.5)
    if etat.charge:
        miette(p, 11.0)


def pompier(p, c, etat):
    equipe = not etat.abandon  # un pompier qui abandonne a perdu son équipement
    jambes = sombre(c, 0.55)
    pattes(p, jambes, etat)
    antennes(p, jambes, etat, 7.6)
    p.partie(c, -8.0, 0, 6.0, 4.4)
    p.partie(c, -2.3, 0, 1.3, 1.1)
    p.partie(c, 0.8, 0, 3.5, 2.3)
    if equipe:
        # Le réservoir d'eau sur le dos, tenu par deux sangles
        p.rectangle(sombre(RESERVOIR, 0.55), -12.8, -3.5, -3.2, 3.5, 2.2)
        p.rectangle(RESERVOIR, -12.2, -2.9, -3.8, 2.9, 1.8)
        p.rectangle(clair(RESERVOIR, 0.45), -11.4, -2.2, -4.6, -1.2, 0.5)
        for x in (-10.2, -5.8):
            p.trait(sombre(RESERVOIR, 0.7), [(x, -3.4), (x, 3.4)], 0.6)
        p.cercle(METAL, -3.4, 1.8, 0.8)
        # Le tuyau jusqu'à la lance, devant la tête
        p.trait((40, 40, 46), [(-3.4, 1.8), (0.0, 3.6), (4.2, 3.8), (7.8, 2.8)], 0.6)
        p.trait(METAL, [(7.8, 2.8), (9.6, 2.3)], 0.85)
    p.partie(c, 6.0, 0, 2.9, 2.7)
    if equipe:
        # Le casque, avec un long bord à l'arrière et un insigne devant
        p.ellipse(sombre(CASQUE, 0.5), 4.9, 0, 4.4, 3.8)
        p.ellipse(sombre(CASQUE, 0.15), 4.9, 0, 3.8, 3.2)
        p.ellipse(sombre(CASQUE, 0.5), 5.8, 0, 2.9, 2.7)
        p.ellipse(CASQUE, 5.8, 0, 2.4, 2.2)
        p.ellipse(clair(CASQUE, 0.5), 6.1, -0.9, 1.1, 0.7)
        p.trait(sombre(CASQUE, 0.3), [(3.6, 0), (7.4, 0)], 0.5)
        p.cercle((200, 30, 30), 8.2, 0, 0.95)
        p.cercle(BLANC, 8.2, 0, 0.42)
        yeux(p, 8.4, 1.9, 0.8)
    else:
        yeux(p, 7.0, 1.8, 1.0)
    mandibules(p, jambes, 8.9)
    if etat.charge:
        miette(p, 10.8)


DESSINS = {
    TypeFourmi.EXPLORATRICE: exploratrice,
    TypeFourmi.VOLEUSE: voleuse,
    TypeFourmi.GUERRIERE: guerriere,
    TypeFourmi.POMPIER: pompier,
}


def dessiner(etat, echelle):
    """Renvoie l'image d'une fourmi tournée vers la droite, lissée."""
    if etat.morte:
        couleur = MORTE_EMPOISONNEE if etat.empoisonnee else MORTE
    else:
        couleur = melanger(
            etat.couleur, CORPS_INTOXIQUE, etat.intoxication / NIVEAUX_INTOXICATION
        )
    s = echelle * SURECHANTILLON
    grande = pygame.Surface((math.ceil(LARGEUR * s), math.ceil(HAUTEUR * s)), pygame.SRCALPHA)
    DESSINS.get(etat.type_fourmi, exploratrice)(Pinceau(grande, s), couleur, etat)
    taille = (max(1, math.ceil(LARGEUR * echelle)), max(1, math.ceil(HAUTEUR * echelle)))
    return pygame.transform.smoothscale(grande, taille)


def echelle_de(poid, zoom):
    return round(UNITE * zoom * (1 + CROISSANCE_PAR_POIDS * (poid - 1)), 3)


class MemoireSprites:
    """Garde les images déjà dessinées et déjà tournées."""

    def __init__(self):
        self.images = {}
        self.tournees = {}

    def vider(self):
        self.images.clear()
        self.tournees.clear()

    def image(self, etat, echelle, angle):
        """L'image de la fourmi tournée vers "angle" (en radians, sens de l'écran)."""
        cle = (etat, echelle)
        base = self.images.get(cle)
        if base is None:
            base = self.images[cle] = dessiner(etat, echelle)

        direction = round(angle / (2 * math.pi) * DIRECTIONS) % DIRECTIONS
        tournee = self.tournees.get((cle, direction))
        if tournee is None:
            if len(self.tournees) > MAX_IMAGES_TOURNEES:
                self.tournees.clear()
            # rotozoom tourne dans le sens inverse des aiguilles : d'où le signe moins
            tournee = pygame.transform.rotozoom(base, -direction * 360 / DIRECTIONS, 1)
            self.tournees[(cle, direction)] = tournee
        return tournee
