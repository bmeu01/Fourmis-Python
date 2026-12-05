"""Les petits détails du diorama, ceux qu'on découvre en regardant de près.

Grains de sable, plaques de mousse, feuilles mortes, brindilles, trèfles,
petites fleurs, glands, fougères miniatures, coccinelles et escargots. Comme le
reste du décor, rien ne bouche un chemin ni une salle.
"""

import math

import numpy as np

from rendu_3d import materiaux
from rendu_3d.nature import _fougere, boule, joindre, petale, placer_modeles, tige, tour
from rendu_3d.outils_blender import PREFIXE, assembler, couleurs_aleatoires, gabarit_sphere, objet, rotations

FEUILLES_MORTES = [(0.55, 0.2, 0.04), (0.7, 0.38, 0.06), (0.42, 0.16, 0.05), (0.78, 0.55, 0.12),
                   (0.33, 0.3, 0.07), (0.6, 0.12, 0.04)]
GRAINS = [(0.62, 0.24, 0.1), (0.45, 0.15, 0.06), (0.8, 0.42, 0.22), (0.35, 0.3, 0.26), (0.85, 0.75, 0.6)]
COULEURS_FLEURS = [(0.95, 0.95, 0.9), (1.0, 0.8, 0.08), (0.95, 0.45, 0.6), (0.62, 0.45, 0.9)]
VERT_TREFLE = (0.12, 0.32, 0.05)


def _libre(xy, evites, marge=0.0):
    garder = np.ones(len(xy), dtype=bool)
    for x, y, r in evites:
        garder &= np.hypot(xy[:, 0] - x, xy[:, 1] - y) > r + marge
    return garder


def _autour(rng, centres, nombre, ecart):
    """Des points groupés autour de centres (x, y)."""
    if len(centres) == 0:
        return np.zeros((0, 2))
    choix = np.asarray(centres)[rng.integers(0, len(centres), nombre)]
    return choix[:, :2] + rng.normal(0, ecart, (nombre, 2))


def _filtrer(relief, xy, pas_dans, ecart_min, marge=0.0):
    xy = np.asarray(xy, dtype=float).reshape(-1, 2)
    if len(xy) == 0:
        return xy
    garder = ((relief.ecart(xy[:, 0], xy[:, 1]) > ecart_min) & _libre(xy, pas_dans, marge)
              & (relief.distance_au_bord(xy[:, 0], xy[:, 1]) > 0.03))
    return xy[garder]


def _poser(nom, modeles, xy, relief, rng, tailles, mat, col, en_plus=0.0, inclinaison=0.08, rx=0.0, teintes=None):
    """Répartit les points entre plusieurs modèles et pose chaque groupe."""
    if len(xy) == 0:
        return
    choix = rng.integers(0, len(modeles), len(xy))
    for k, modele in enumerate(modeles):
        part = xy[choix == k]
        m = len(part)
        if m == 0:
            continue
        taille = rng.uniform(*tailles, m)
        couleurs = teintes(m) if teintes is not None else rng.uniform(0.9, 1.08, (m, 1)) * np.ones((1, 3))
        placer_modeles(f"{nom}_{k + 1}", modele, relief.poser(part, en_plus), np.column_stack([taille] * 3),
                       rotations(rng.uniform(0, 6.3, m), rng.normal(0, inclinaison, m),
                                 rx + rng.normal(0, inclinaison, m)), couleurs, mat, col)


# ---------- Les modèles ----------


def _feuille(rng):
    """Une feuille morte de 1 m (mise à l'échelle), un peu recourbée, avec sa nervure plus foncée."""
    s, t, _ = petale((-0.5, 0, 0), (1, 0, 0), 1.0, rng.uniform(0.45, 0.65), 0.06, (1, 1, 1), rng.uniform(0.3, 0.6))
    s = s.copy()
    s[:, 2] += 0.07 * (s[:, 0] + 0.5) ** 2 + 0.05 * np.abs(s[:, 1])  # le bout et les bords se relèvent
    c = np.ones((len(s), 3))
    c[5:10] *= 0.7  # la nervure
    queue = tige([(-0.5, 0, 0.01), (-0.62, 0.02, 0.03)], 0.012, 0.008, (0.7, 0.7, 0.7), 5)
    return joindre((s, t, c), queue)


def _brindille(rng):
    longueur = rng.uniform(0.18, 0.35)
    t = np.linspace(0, 1, 9)
    courbe = rng.normal(0, 0.02, 2)
    points = np.column_stack([t * longueur, courbe[0] * np.sin(np.pi * t), 0.004 + 0.003 * t])
    brun = np.array([0.22, 0.13, 0.07]) * rng.uniform(0.8, 1.2)
    morceaux = [tige(points, 0.0055, 0.0025, brun, 6)]
    for _ in range(int(rng.integers(1, 3))):
        i = int(rng.integers(3, 7))
        a = rng.choice([-1, 1]) * rng.uniform(0.4, 0.9)
        fin = points[i] + np.array([math.cos(a) * 0.07, math.sin(a) * 0.07, 0.004])
        morceaux.append(tige([points[i], (points[i] + fin) / 2, fin], 0.003, 0.0015, brun, 5))
    return joindre(*morceaux)


def _trefle(rng):
    """Une petite touffe de trèfles à trois feuilles."""
    morceaux = []
    for _ in range(int(rng.integers(3, 6))):
        x, y = rng.normal(0, 0.018, 2)
        h = rng.uniform(0.025, 0.05)
        morceaux.append(tige([(x, y, 0), (x, y, h)], 0.0012, 0.001, (0.1, 0.22, 0.04), 4))
        depart = rng.uniform(0, 2 * np.pi)
        for k in range(3):
            a = depart + 2 * np.pi * k / 3
            vert = np.asarray(VERT_TREFLE) * rng.uniform(0.85, 1.2)
            morceaux.append(petale((x, y, h), (math.cos(a), math.sin(a), 0.15), 0.017, 0.019, 0.003, vert, 0.05))
    return joindre(*morceaux)


def _fleurette(rng, couleur):
    """Un petit bouquet de fleurs à cinq pétales."""
    morceaux = []
    for _ in range(int(rng.integers(2, 5))):
        x, y = rng.normal(0, 0.02, 2)
        h = rng.uniform(0.05, 0.11)
        penche = rng.normal(0, 0.01, 2)
        tete = np.array([x + penche[0], y + penche[1], h])
        morceaux.append(tige([(x, y, 0), (x + penche[0] / 2, y + penche[1] / 2, h / 2), tete],
                             0.0014, 0.0011, (0.12, 0.26, 0.05), 5))
        depart = rng.uniform(0, 2 * np.pi)
        for k in range(5):
            a = depart + 2 * np.pi * k / 5
            morceaux.append(petale(tete, (math.cos(a), math.sin(a), 0.3), 0.014, 0.011, -0.001,
                                   np.asarray(couleur) * rng.uniform(0.92, 1.05), 0.25))
        coeur = (1.0, 0.75, 0.1) if couleur[2] > 0.5 or couleur[0] < 0.7 else (0.9, 0.5, 0.05)
        morceaux.append(boule(tete + [0, 0, 0.002], (0.0035, 0.0035, 0.0025), coeur))
        a = rng.uniform(0, 2 * np.pi)
        morceaux.append(petale((x, y, 0.004), (math.cos(a), math.sin(a), 0.4), 0.025, 0.011, 0.002,
                               (0.14, 0.3, 0.06), 0.6))
    return joindre(*morceaux)


def _gland():
    """Un gland couché : une noix brillante et sa cupule rugueuse."""
    noix = tour([(0.0, 0.0), (0.008, 0.002), (0.0125, 0.01), (0.013, 0.02), (0.0118, 0.028)],
                [(0.45, 0.22, 0.06), (0.5, 0.26, 0.07), (0.55, 0.3, 0.08), (0.5, 0.3, 0.08), (0.45, 0.3, 0.1)], 16)
    cupule = tour([(0.0122, 0.025), (0.0148, 0.027), (0.015, 0.033), (0.0105, 0.0375), (0.002, 0.039)],
                  [(0.42, 0.35, 0.2)] * 5, 16)
    queue = tige([(0, 0, 0.038), (0.001, 0.001, 0.045)], 0.0018, 0.0012, (0.3, 0.22, 0.12), 5)
    return joindre(noix, cupule, queue)


def _coccinelle(rng):
    rouge, noir = (0.75, 0.04, 0.02), (0.01, 0.01, 0.01)
    morceaux = [boule((0, 0, 0.004), (0.014, 0.0115, 0.0095), rouge, 2),
                boule((0.0135, 0, 0.004), (0.005, 0.0062, 0.0042), noir),
                tige([(-0.0135, 0, 0.0115), (0.012, 0, 0.0125)], 0.0006, 0.0006, noir, 4)]
    for x, y in ((0.006, 0.006), (0.006, -0.006), (-0.002, 0.008), (-0.002, -0.008), (-0.008, 0.004),
                 (-0.008, -0.004), (0.002, 0.0)):
        z = 0.004 + 0.0095 * math.sqrt(max(0.0, 1 - (x / 0.014) ** 2 - (y / 0.0115) ** 2)) - 0.0004
        morceaux.append(boule((x, y, z), (0.0022, 0.0022, 0.0009), noir))
    for cote in (-1, 1):
        morceaux.append(boule((0.015, cote * 0.0035, 0.006), (0.0012, 0.0015, 0.0012), (0.95, 0.95, 0.9)))
    return joindre(*morceaux)


def _escargot(rng):
    """Une coquille en spirale sur un corps gris, avec ses deux cornes."""
    theta = np.linspace(0, 4.2 * np.pi, 60)
    r = 0.022 * np.exp(-0.16 * theta)
    points = np.column_stack([-0.004 - r * np.cos(theta), 0.0015 * theta, 0.026 + r * np.sin(theta)])
    coquille = tige(points[::-1], 0.0016, 0.0105, (0.48, 0.3, 0.13), 12)
    s, t, _ = coquille
    bandes = 0.75 + 0.25 * np.sin(np.repeat(np.linspace(0, 30, 60), 12))[:len(s)]
    c = np.outer(bandes, (0.5, 0.31, 0.14))
    corps = boule((0.008, 0.002, 0.006), (0.034, 0.0095, 0.0068), (0.5, 0.46, 0.38), 2)
    tete = boule((0.04, 0.002, 0.01), (0.008, 0.007, 0.007), (0.5, 0.46, 0.38))
    morceaux = [(s, t, c), corps, tete]
    for cote in (-1, 1):
        bout = (0.05, 0.002 + cote * 0.007, 0.03)
        morceaux.append(tige([(0.042, 0.002 + cote * 0.003, 0.014), bout], 0.0012, 0.0008, (0.45, 0.42, 0.35), 5))
        morceaux.append(boule(bout, (0.0018,) * 3, (0.08, 0.07, 0.06)))
    return joindre(*morceaux)


def _fougere_miniature(rng):
    s, t = _fougere(rng)
    vert = np.array([0.1, 0.26, 0.04]) * rng.uniform(0.85, 1.2)
    c = np.tile(vert, (len(s), 1)) * rng.uniform(0.85, 1.15, (len(s), 1))
    return s, t, np.clip(c, 0, 1)


# ---------- La pose sur le diorama ----------


def construire_details(relief, col, rng, rochers, evites):
    surface = (relief.x1 - relief.x0) * (relief.y1 - relief.y0)
    pres_rochers = [(x, y) for x, y, _ in rochers]
    dans_rochers = [(x, y, r * 0.95) for x, y, r in rochers] + list(evites)
    mat = materiaux.couleur_par_sommet("Details", 0.6, 0.2, 0.1)
    brillant = materiaux.couleur_par_sommet("Details_brillants", 0.22, 0.0, 0.05)

    # Des grains de sable plus gros, partout (sauf au fond des chemins)
    n = int(np.clip(surface * 40, 800, 5000))
    xy = relief.points(rng, n, -0.01, 0.01)
    taille = 0.003 + 0.007 * rng.random(len(xy)) ** 2
    me = assembler("Grains_de_sable", gabarit_sphere(1), relief.poser(xy, -0.001),
                   np.column_stack([taille, taille * 0.8, taille * 0.55]), rotations(rng.uniform(0, 6.3, len(xy))),
                   couleurs_aleatoires(rng, GRAINS, len(xy), 0.2))
    me.materials.append(materiaux.couleur_par_sommet("Grains", 0.8, 0.0, 0.2))
    objet(PREFIXE + "Grains_de_sable", me, col)

    # Des plaques de mousse plates au pied des rochers
    from rendu_3d.decor import _poser_rochers

    xy = _filtrer(relief, _autour(rng, rochers, int(len(rochers) * 3), 0.25), dans_rochers, 0.06)
    places = np.column_stack([xy, rng.uniform(0.04, 0.11, len(xy))])
    _poser_rochers("Plaques_mousse", places, relief, rng, materiaux.mousse_rocher(), col, 2, 0.5, (0.12, 0.25))

    # Feuilles mortes : un peu partout, parfois tout près des chemins
    xy = _filtrer(relief, relief.points(rng, int(np.clip(surface * 1.8, 40, 260)), 0.03), dans_rochers, 0.03)
    feuilles = [_feuille(rng) for _ in range(3)]
    _poser("Feuilles_mortes", feuilles, xy, relief, rng, (0.1, 0.2), mat, col, 0.002, 0.12,
           teintes=lambda m: couleurs_aleatoires(rng, FEUILLES_MORTES, m, 0.12))
    places_feuilles = xy

    # Brindilles couchées
    xy = _filtrer(relief, relief.points(rng, int(np.clip(surface * 0.35, 12, 60)), 0.1), dans_rochers, 0.1)
    _poser("Brindilles", [_brindille(rng) for _ in range(4)], xy, relief, rng, (0.8, 1.3), mat, col, 0.0, 0.03)

    # Trèfles en tapis près de l'herbe et des rochers
    centres = list(pres_rochers) + [tuple(p) for p in relief.points(rng, 20, 0.15)]
    xy = _filtrer(relief, _autour(rng, centres, int(np.clip(surface * 2.5, 80, 400)), 0.2), dans_rochers, 0.05)
    _poser("Trefles", [_trefle(rng) for _ in range(4)], xy, relief, rng, (1.2, 2.0), mat, col, -0.001)

    # Petites fleurs en bouquets
    centres = list(pres_rochers) + [tuple(p) for p in relief.points(rng, 45, 0.15)]
    xy = _filtrer(relief, _autour(rng, centres, int(np.clip(surface * 1.6, 40, 240)), 0.14), dans_rochers, 0.07)
    _poser("Fleurettes", [_fleurette(rng, c) for c in COULEURS_FLEURS], xy, relief, rng, (1.4, 2.2), mat, col, -0.002)

    # Fougères miniatures contre les rochers
    xy = []
    for x, y, r in rochers[: max(4, len(rochers) // 3)]:
        a = rng.uniform(0, 2 * np.pi)
        xy.append((x + (r + 0.04) * math.cos(a), y + (r + 0.04) * math.sin(a)))
    xy = _filtrer(relief, xy, list(evites), 0.12)
    _poser("Fougeres_miniatures", [_fougere_miniature(rng) for _ in range(3)], xy, relief, rng, (0.32, 0.5),
           mat, col, -0.004)

    # Glands tombés
    xy = _filtrer(relief, relief.points(rng, int(np.clip(surface * 0.12, 6, 25)), 0.06), dans_rochers, 0.06)
    _poser("Glands", [_gland()], xy, relief, rng, (1.1, 1.5), brillant, col, 0.016, 0.1, math.pi / 2)

    # Quelques coccinelles, souvent sur une feuille morte
    sur_feuilles = places_feuilles[rng.permutation(len(places_feuilles))[:5]]
    xy = np.vstack([sur_feuilles, relief.points(rng, 3, 0.05)]) if len(sur_feuilles) else relief.points(rng, 6, 0.05)
    _poser("Coccinelles", [_coccinelle(rng)], xy, relief, rng, (1.4, 1.8), brillant, col, 0.012, 0.05)

    # Deux escargots
    xy = _filtrer(relief, relief.points(rng, 2, 0.12), dans_rochers, 0.12)
    _poser("Escargots", [_escargot(rng)], xy, relief, rng, (1.6, 2.0), brillant, col, -0.002, 0.03)
