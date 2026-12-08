"""La légende de la carte 2D : ce que veulent dire les couleurs. L l'ouvre ou la ferme."""

import math

import pygame

from model.enums import TypePheromone
from ui_pygame import couleurs as C
from ui_pygame.effets import TRAITS_PHEROMONES

LARGEUR = 360
LIGNE = 24
MARGE = 14
ICONE = 46  # place réservée au petit dessin à gauche de chaque ligne

# (titre de partie, [(dessin, texte), ...]) ; le dessin est le nom d'une méthode _icone_...
CONTENU = (
    ("PHÉROMONES : les odeurs dans les tunnels", (
        ("deplacement", "turquoise : « je cherche » (fourmi vide)"),
        ("nourriture", "violet : « j'en rapporte » (fourmi chargée)"),
        (None, "trait épais = odeur forte ; elle faiblit de moitié en 10 s"),
        (None, "chaque équipe ne sent que ses propres odeurs"),
    )),
    ("NOURRITURE", (
        ("source", "nourriture : l'arc vert montre ce qui reste"),
        ("graine", "graine verte : la fourmi en transporte"),
        ("reserve", "rapportée au nid (les voleuses la pillent)"),
    )),
    ("DANGERS", (
        ("acide", "acide : se répand et intoxique"),
        ("bulles", "fourmi intoxiquée (bulles vertes)"),
        ("bloquee", "fourmi bloquée : aucun passage"),
    )),
)


def hauteur():
    lignes = sum(len(entrees) for _, entrees in CONTENU)
    return 40 + len(CONTENU) * 26 + lignes * LIGNE + 8


class Legende:
    def __init__(self, polices, exclamation):
        self.polices = polices
        self.exclamation = exclamation  # dessine le "!" des fourmis bloquées (celui de la carte)
        self.ouverte = True
        self.onglet = pygame.Rect(0, 0, 0, 0)
        self.image = None  # la légende ne change pas : dessinée une seule fois

    def basculer(self):
        self.ouverte = not self.ouverte

    def clic(self, pos):
        if self.onglet.collidepoint(pos):
            self.basculer()
            return True
        return False

    def dessiner(self, ecran, vue):
        if not self.ouverte:
            texte = self.polices["aide"].render("L : légende des couleurs", True, C.TEXTE)
            self.onglet = pygame.Rect(0, 0, texte.get_width() + 24, 28)
            self.onglet.bottomright = (vue.right - 16, vue.bottom - 16)
            fond = pygame.Surface(self.onglet.size, pygame.SRCALPHA)
            pygame.draw.rect(fond, (20, 14, 10, 215), fond.get_rect(), border_radius=10)
            ecran.blit(fond, self.onglet)
            ecran.blit(texte, texte.get_rect(center=self.onglet.center))
            return
        if self.image is None:
            self.image = self._fabriquer()
        rect = self.image.get_rect(bottomright=(vue.right - 16, vue.bottom - 16))
        self.onglet = rect
        ecran.blit(self.image, rect)

    def _fabriquer(self):
        image = pygame.Surface((LARGEUR, hauteur()), pygame.SRCALPHA)
        pygame.draw.rect(image, (20, 14, 10, 242), image.get_rect(), border_radius=12)
        pygame.draw.rect(image, (*C.BOUTON_ACTIF, 160), image.get_rect(), 1, border_radius=12)
        image.blit(self.polices["gras"].render("Légende", True, C.OR), (MARGE, 10))
        aide = self.polices["aide"].render("L ou clic : fermer", True, C.TEXTE_INACTIF)
        image.blit(aide, aide.get_rect(topright=(LARGEUR - MARGE, 13)))
        y = 40
        for titre, entrees in CONTENU:
            image.blit(self.polices["section"].render(titre, True, C.TEXTE_DOUX), (MARGE, y + 4))
            y += 26
            for dessin, texte in entrees:
                milieu = y + LIGNE // 2
                if dessin is not None:
                    getattr(self, "_icone_" + dessin)(image, MARGE + ICONE // 2, milieu)
                couleur = C.TEXTE if dessin is not None else C.TEXTE_DOUX
                rendu = self.polices["aide"].render(texte, True, couleur)
                image.blit(rendu, rendu.get_rect(midleft=(MARGE + ICONE + 8, milieu)))
                y += LIGNE
        return image

    # ---------- Les petits dessins ----------

    def _trait(self, image, x, y, type_pheromone):
        couleur, _ = TRAITS_PHEROMONES[type_pheromone]
        pygame.draw.line(image, C.FOND_GALERIE, (x - 22, y), (x + 22, y), 12)  # un bout de tunnel
        pygame.draw.line(image, couleur, (x - 20, y), (x + 20, y), 4)

    def _icone_deplacement(self, image, x, y):
        self._trait(image, x, y, TypePheromone.DEPLACEMENT)

    def _icone_nourriture(self, image, x, y):
        self._trait(image, x, y, TypePheromone.NOURRITURE)

    def _icone_source(self, image, x, y):
        r = 10
        pygame.draw.circle(image, C.FOND_SALLE_CENTRE, (x, y), r)
        pygame.draw.circle(image, C.sombre(C.VERT_ACIDE, 0.7), (x, y), r, 2)
        rect = pygame.Rect(0, 0, 2 * r, 2 * r)
        rect.center = (x, y)
        pygame.draw.arc(image, (110, 220, 70), rect, math.pi / 2 - 2 * math.pi * 0.65, math.pi / 2, 3)
        for dx, dy in ((-3, 1), (3, 2), (0, -3)):
            self._graine(image, x + dx, y + dy, 0.8)

    def _graine(self, image, x, y, taille=1.0):
        pygame.draw.ellipse(image, C.GRAINE_FONCE, pygame.Rect(x - 4 * taille, y - 3 * taille, 8 * taille, 6 * taille))
        pygame.draw.ellipse(image, C.GRAINE, pygame.Rect(x - 3 * taille, y - 2 * taille, 6 * taille, 4 * taille))

    def _icone_graine(self, image, x, y):
        self._graine(image, x, y, 1.4)

    def _icone_reserve(self, image, x, y):
        texte = self.polices["aide"].render("réserve", True, C.OR)
        image.blit(texte, texte.get_rect(center=(x, y)))

    def _icone_acide(self, image, x, y):
        pygame.draw.line(image, C.FOND_GALERIE, (x - 22, y), (x + 22, y), 12)
        pygame.draw.line(image, C.VERT_ACIDE, (x - 20, y), (x + 20, y), 6)
        pygame.draw.circle(image, C.clair(C.VERT_ACIDE, 0.5), (x - 8, y - 1), 3, 1)
        pygame.draw.circle(image, C.clair(C.VERT_ACIDE, 0.5), (x + 9, y + 1), 2, 1)

    def _icone_bulles(self, image, x, y):
        pygame.draw.ellipse(image, C.melanger(C.FOND_SALLE_BORD, C.VERT_ACIDE, 0.6), pygame.Rect(x - 9, y - 2, 18, 8))
        for bx, by, r in ((x - 4, y - 6, 3), (x + 4, y - 9, 2), (x + 1, y - 13, 2)):
            pygame.draw.circle(image, C.clair(C.VERT_ACIDE, 0.4), (bx, by), r, 1)

    def _icone_bloquee(self, image, x, y):
        self.exclamation(image, x, y, 0.9)
