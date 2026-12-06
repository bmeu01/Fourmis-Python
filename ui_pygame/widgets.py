"""Les boutons, compteurs et curseurs du panneau de commande.

pygame ne fournit pas de boutons : chaque élément sait se dessiner et
répondre à un clic dans son rectangle.
"""

import pygame

from ui_pygame import couleurs as C


class Element:
    def __init__(self):
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.actif = lambda: True  # False : grisé, le clic ne fait rien

    def placer(self, x, y, largeur, hauteur):
        self.rect = pygame.Rect(x, y, largeur, hauteur)

    def clic(self, pos):
        return False

    def molette(self, pos, sens):
        return False


def fond_bouton(ecran, rect, couleur, survol):
    ombre = rect.move(0, 2)
    pygame.draw.rect(ecran, C.sombre(couleur, 0.55), ombre, border_radius=8)
    pygame.draw.rect(ecran, C.clair(couleur, 0.1) if survol else couleur, rect, border_radius=8)
    haut = pygame.Rect(rect.x + 3, rect.y + 2, rect.w - 6, rect.h // 2 - 2)
    pygame.draw.rect(ecran, C.clair(couleur, 0.08), haut, border_radius=6)


class Bouton(Element):
    """Un bouton. Avec "enfonce", il reste allumé tant que la fonction renvoie True."""

    def __init__(self, texte, action, enfonce=None, icone=None):
        super().__init__()
        self.texte = texte  # un texte ou une fonction qui renvoie le texte
        self.action = action
        self.enfonce = enfonce
        self.icone = icone  # fonction (ecran, rect, couleur) qui dessine un pictogramme

    def dessiner(self, ecran, polices, souris):
        actif = self.actif()
        allume = self.enfonce is not None and self.enfonce()
        if not actif:
            couleur = C.BOUTON_INACTIF
        elif allume:
            couleur = C.BOUTON_ACTIF
        else:
            couleur = C.BOUTON
        fond_bouton(ecran, self.rect, couleur, actif and self.rect.collidepoint(souris))
        texte = self.texte() if callable(self.texte) else self.texte
        couleur_texte = C.TEXTE if actif else C.TEXTE_INACTIF
        image = polices["bouton"].render(texte, True, couleur_texte)
        rect_texte = image.get_rect(center=self.rect.center)
        if self.icone:
            rect_texte.x += 10
            zone = pygame.Rect(rect_texte.x - 24, self.rect.centery - 8, 16, 16)
            self.icone(ecran, zone, couleur_texte)
        ecran.blit(image, rect_texte)

    def clic(self, pos):
        if self.rect.collidepoint(pos) and self.actif():
            self.action()
            return True
        return False


class Case(Bouton):
    """Une case à cocher."""

    def dessiner(self, ecran, polices, souris):
        actif = self.actif()
        couleur_texte = C.TEXTE if actif else C.TEXTE_INACTIF
        boite = pygame.Rect(self.rect.x, self.rect.centery - 9, 18, 18)
        pygame.draw.rect(ecran, C.BOUTON if actif else C.BOUTON_INACTIF, boite, border_radius=4)
        if self.enfonce():
            pygame.draw.lines(ecran, C.OR, False, [(boite.x + 4, boite.y + 9), (boite.x + 8, boite.y + 13), (boite.x + 14, boite.y + 4)], 3)
        image = polices["bouton"].render(self.texte, True, couleur_texte)
        ecran.blit(image, image.get_rect(midleft=(boite.right + 8, self.rect.centery)))


class Compteur(Element):
    """Un nombre réglable avec "-" et "+". Maj + clic : de 10 en 10."""

    def __init__(self, texte, icone, valeur, minimum=0, maximum=100):
        super().__init__()
        self.texte = texte
        self.icone = icone  # image d'une fourmi
        self.valeur = valeur
        self.minimum, self.maximum = minimum, maximum

    def _boutons(self):
        moins = pygame.Rect(self.rect.right - 86, self.rect.y + 3, 24, self.rect.h - 6)
        plus = pygame.Rect(self.rect.right - 26, self.rect.y + 3, 24, self.rect.h - 6)
        return moins, plus

    def dessiner(self, ecran, polices, souris):
        actif = self.actif()
        couleur_texte = C.TEXTE if actif else C.TEXTE_INACTIF
        if self.icone:
            ecran.blit(self.icone, self.icone.get_rect(center=(self.rect.x + 20, self.rect.centery)))
        image = polices["bouton"].render(self.texte, True, couleur_texte)
        ecran.blit(image, image.get_rect(midleft=(self.rect.x + 44, self.rect.centery)))
        moins, plus = self._boutons()
        for rect, signe in ((moins, "-"), (plus, "+")):
            fond_bouton(ecran, rect, C.BOUTON if actif else C.BOUTON_INACTIF, actif and rect.collidepoint(souris))
            s = polices["bouton"].render(signe, True, couleur_texte)
            ecran.blit(s, s.get_rect(center=rect.center))
        nombre = polices["gras"].render(str(self.valeur), True, C.OR if actif else C.TEXTE_INACTIF)
        ecran.blit(nombre, nombre.get_rect(center=((moins.right + plus.left) // 2, self.rect.centery)))

    def changer(self, pas):
        self.valeur = max(self.minimum, min(self.maximum, self.valeur + pas))

    def clic(self, pos):
        if not self.actif():
            return self.rect.collidepoint(pos)
        moins, plus = self._boutons()
        pas = 10 if pygame.key.get_mods() & pygame.KMOD_SHIFT else 1
        if moins.collidepoint(pos):
            self.changer(-pas)
            return True
        if plus.collidepoint(pos):
            self.changer(pas)
            return True
        return self.rect.collidepoint(pos)

    def molette(self, pos, sens):
        if self.rect.collidepoint(pos) and self.actif():
            self.changer(sens)
            return True
        return False


class Curseur(Element):
    """Une glissière de "minimum" à "maximum", que l'on tire à la souris."""

    def __init__(self, lire, ecrire, minimum, maximum):
        super().__init__()
        self.lire, self.ecrire = lire, ecrire
        self.minimum, self.maximum = minimum, maximum
        self.tire = False

    def _rail(self):
        return pygame.Rect(self.rect.x + 10, self.rect.centery - 3, self.rect.w - 20, 6)

    def dessiner(self, ecran, polices, souris):
        rail = self._rail()
        part = (self.lire() - self.minimum) / (self.maximum - self.minimum)
        pygame.draw.rect(ecran, C.sombre(C.BOUTON, 0.4), rail, border_radius=3)
        rempli = pygame.Rect(rail.x, rail.y, rail.w * part, rail.h)
        pygame.draw.rect(ecran, C.BOUTON_ACTIF, rempli, border_radius=3)
        bouton = (rail.x + rail.w * part, rail.centery)
        pygame.draw.circle(ecran, C.sombre(C.BOUTON_ACTIF, 0.5), (bouton[0], bouton[1] + 2), 10)
        pygame.draw.circle(ecran, C.clair(C.BOUTON_ACTIF, 0.25), bouton, 10)

    def _regler(self, x):
        rail = self._rail()
        part = max(0.0, min(1.0, (x - rail.x) / rail.w))
        self.ecrire(round(self.minimum + part * (self.maximum - self.minimum)))

    def clic(self, pos):
        if self.rect.collidepoint(pos):
            self.tire = True
            self._regler(pos[0])
            return True
        return False

    def bouger(self, pos):
        if self.tire:
            self._regler(pos[0])

    def lacher(self):
        self.tire = False

    def molette(self, pos, sens):
        if self.rect.collidepoint(pos):
            self.ecrire(max(self.minimum, min(self.maximum, self.lire() + sens)))
            return True
        return False


# ---------- Les pictogrammes des boutons ----------


def picto_lecture(ecran, r, couleur):
    pygame.draw.polygon(ecran, couleur, [(r.x + 2, r.y), (r.right, r.centery), (r.x + 2, r.bottom)])


def picto_arret(ecran, r, couleur):
    pygame.draw.rect(ecran, couleur, r.inflate(-2, -2), border_radius=2)


def picto_pause(ecran, r, couleur):
    pygame.draw.rect(ecran, couleur, (r.x + 2, r.y, 4, r.h))
    pygame.draw.rect(ecran, couleur, (r.right - 6, r.y, 4, r.h))


def picto_pas(ecran, r, couleur):
    pygame.draw.polygon(ecran, couleur, [(r.x, r.y), (r.right - 5, r.centery), (r.x, r.bottom)])
    pygame.draw.rect(ecran, couleur, (r.right - 4, r.y, 3, r.h))


def picto_goutte(ecran, r, couleur):
    pygame.draw.circle(ecran, C.VERT_ACIDE, (r.centerx, r.bottom - 5), 5)
    pygame.draw.polygon(ecran, C.VERT_ACIDE, [(r.centerx - 5, r.bottom - 6), (r.centerx, r.y), (r.centerx + 5, r.bottom - 6)])
