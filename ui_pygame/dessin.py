"""Les petites fonctions de dessin lissé, en coordonnées écran."""

import math

import pygame
from pygame import gfxdraw


def ent(p):
    return round(p[0]), round(p[1])


def disque(surface, couleur, centre, rayon):
    """Un disque aux bords lissés."""
    x, y = ent(centre)
    r = max(1, round(rayon))
    gfxdraw.aacircle(surface, x, y, r, couleur)
    gfxdraw.filled_circle(surface, x, y, r, couleur)


def polygone(surface, couleur, points):
    pts = [ent(p) for p in points]
    gfxdraw.aapolygon(surface, pts, couleur)
    gfxdraw.filled_polygon(surface, pts, couleur)


def bande(surface, couleur, a, b, demi_largeur, bouts_ronds=True):
    """Un trait épais entre a et b, aux bouts arrondis."""
    (x1, y1), (x2, y2) = a, b
    longueur = math.hypot(x2 - x1, y2 - y1)
    if longueur < 1e-6:
        disque(surface, couleur, a, demi_largeur)
        return
    nx = -(y2 - y1) / longueur * demi_largeur
    ny = (x2 - x1) / longueur * demi_largeur
    polygone(surface, couleur, [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)])
    if bouts_ronds:
        disque(surface, couleur, a, demi_largeur)
        disque(surface, couleur, b, demi_largeur)


def ellipse(surface, couleur, centre, rx, ry):
    x, y = ent(centre)
    rx, ry = max(1, round(rx)), max(1, round(ry))
    gfxdraw.aaellipse(surface, x, y, rx, ry, couleur)
    gfxdraw.filled_ellipse(surface, x, y, rx, ry, couleur)


def fleur(surface, centre, taille, petales, coeur):
    """Cinq pétales autour d'un coeur."""
    x, y = centre
    for i in range(5):
        angle = i * 2 * math.pi / 5 - math.pi / 2
        disque(surface, petales, (x + taille * math.cos(angle), y + taille * math.sin(angle)), taille * 0.72)
    disque(surface, coeur, centre, taille * 0.55)


def texte_ombre(surface, police, texte, couleur, centre, ombre=(0, 0, 0)):
    """Un texte centré avec une ombre portée, lisible sur tous les fonds."""
    image = police.render(texte, True, couleur)
    dessous = police.render(texte, True, ombre)
    rect = image.get_rect(center=ent(centre))
    surface.blit(dessous, rect.move(1, 2))
    surface.blit(image, rect)
    return rect
