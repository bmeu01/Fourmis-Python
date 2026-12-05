"""Le marécage en 3D : une mare peu profonde au milieu du diorama.

- l'eau recouvre les salles et les tunnels du marécage ;
- sa couleur suit le remplissage du marécage (propriété "remplissage" de l'objet) :
  bleue quand il est vide, olive quand il est bientôt plein, brun-rouge quand il est plein ;
- des roseaux et des massettes poussent sur la boue du bord ;
- des nénuphars (certains fleuris) flottent entre les chemins, jamais au-dessus des fourmis.
"""

import math

import numpy as np

from rendu_3d import materiaux
from rendu_3d.construction import triangles_de_quads
from rendu_3d.geometrie import NIVEAU_EAU
from rendu_3d.outils_blender import PREFIXE, maillage, objet

COTES = 8  # côtés des tiges (cylindres)


# ---------- Petites formes ----------


def _cylindre(base, haut, rayon_bas, rayon_haut, cotes=COTES):
    """Un cylindre (ou un cône) fermé entre deux points 3D."""
    base, haut = np.asarray(base, dtype=float), np.asarray(haut, dtype=float)
    axe = haut - base
    axe /= np.linalg.norm(axe) or 1.0
    # Deux directions perpendiculaires à l'axe
    autre = np.array([1.0, 0.0, 0.0]) if abs(axe[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(axe, autre)
    u /= np.linalg.norm(u)
    v = np.cross(axe, u)
    angles = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
    cercle = np.outer(np.cos(angles), u) + np.outer(np.sin(angles), v)
    sommets = np.vstack([base + cercle * rayon_bas, haut + cercle * rayon_haut, base, haut])
    k = np.arange(cotes)
    quads = np.column_stack([k, (k + 1) % cotes, cotes + (k + 1) % cotes, cotes + k])
    triangles = triangles_de_quads(quads)
    bas, sommet = 2 * cotes, 2 * cotes + 1
    bouchons = [(bas, (i + 1) % cotes, i) for i in range(cotes)]
    bouchons += [(sommet, cotes + i, cotes + (i + 1) % cotes) for i in range(cotes)]
    return sommets, np.vstack([triangles, bouchons])


def _feuille_de_roseau(pied, hauteur, largeur, angle, penche):
    """Une longue feuille plate qui se courbe vers l'extérieur et finit en pointe."""
    t = np.linspace(0.0, 1.0, 6)
    direction = np.array([math.cos(angle), math.sin(angle)])
    cote = np.array([-direction[1], direction[0]])
    # La feuille monte puis se courbe : le décalage grandit comme t²
    centre = pied[:2] + np.outer(penche * t ** 2, direction)
    z = pied[2] + hauteur * (t - 0.15 * penche / max(hauteur, 1e-3) * t ** 3)
    demi = largeur * (1.0 - t) * 0.5 + 0.0003
    gauche = np.column_stack([centre + cote * demi[:, None], z])
    droite = np.column_stack([centre - cote * demi[:, None], z])
    sommets = np.vstack([gauche, droite])
    n = len(t)
    quads = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    return sommets, triangles_de_quads(quads)


def _disque_entaille(centre, rayon, angle, segments=20):
    """Une feuille de nénuphar : un disque plat avec une encoche en V."""
    ouverture = math.radians(32)
    angles = angle + ouverture / 2 + np.linspace(0, 2 * np.pi - ouverture, segments)
    bord = np.column_stack([centre[0] + rayon * np.cos(angles), centre[1] + rayon * np.sin(angles),
                            np.full(segments, centre[2])])
    sommets = np.vstack([[centre], bord])
    triangles = [(0, i, i + 1) for i in range(1, segments)]
    return sommets, np.array(triangles)


def _fleur(centre, taille, rng):
    """Une fleur de nénuphar : des pétales roses relevés autour d'un cœur jaune.

    Renvoie (sommets, triangles, numéro de matériau par triangle).
    """
    morceaux, materiaux_ = [], []
    nombre = 8
    depart = rng.uniform(0, 2 * np.pi)
    for rang, (longueur, levee) in enumerate(((1.0, 0.55), (0.75, 1.0))):
        for i in range(nombre):
            a = depart + 2 * np.pi * i / nombre + rang * np.pi / nombre
            d = np.array([math.cos(a), math.sin(a)])
            c = np.array([-d[1], d[0]])
            pointe = centre + np.array([*(d * longueur * taille * math.cos(levee)),
                                        longueur * taille * math.sin(levee)])
            milieu = centre + np.array([*(d * 0.5 * longueur * taille * math.cos(levee)),
                                        0.5 * longueur * taille * math.sin(levee)])
            sommets = np.array([centre, milieu + np.array([*c * 0.28 * taille, 0.0]), pointe,
                                milieu - np.array([*c * 0.28 * taille, 0.0])])
            morceaux.append((sommets, np.array([(0, 1, 2), (0, 2, 3)])))
            materiaux_ += [0, 0]
    coeur = _cylindre(centre, centre + np.array([0.0, 0.0, 0.25 * taille]), 0.22 * taille, 0.16 * taille, 6)
    morceaux.append(coeur)
    materiaux_ += [1] * len(coeur[1])
    sommets, triangles = _fusionner(morceaux)
    return sommets, triangles, materiaux_


def _fusionner(morceaux):
    sommets, triangles, decalage = [], [], 0
    for s, t in morceaux:
        sommets.append(np.asarray(s, dtype=float))
        triangles.append(np.asarray(t, dtype=np.int64) + decalage)
        decalage += len(s)
    if not sommets:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    return np.vstack(sommets), np.vstack(triangles)


def _creer(nom, sommets, triangles, mats, col, indices=None):
    if len(triangles) == 0:
        return None
    me = maillage(nom, sommets, triangles)
    for mat in mats:
        me.materials.append(mat)
    if indices is not None:
        me.polygons.foreach_set("material_index", np.asarray(indices, dtype=np.int32))
    return objet(PREFIXE + nom, me, col)


def _espaces(points, ecart_min, nombre):
    """Garde au plus "nombre" points, tous à au moins "ecart_min" les uns des autres."""
    gardes = []
    for p in points:
        if all(math.dist(p, q) >= ecart_min for q in gardes):
            gardes.append(p)
            if len(gardes) >= nombre:
                break
    return np.array(gardes).reshape(-1, 2)


# ---------- Le marécage ----------


def construire_eau(mare, relief, col):
    """La surface de l'eau : une grille plate, gardée seulement là où elle se voit."""
    x0, x1, y0, y1 = mare.limites(0.1)
    pas = relief.pas
    xs = np.arange(x0, x1 + pas, pas)
    ys = np.arange(y0, y1 + pas, pas)
    X, Y = np.meshgrid(xs, ys)
    d = mare.distance(X, Y)
    # Visible : près de la mare et au-dessus du sable
    visible = (d < 0.07) & (relief.hauteur(X, Y) < NIVEAU_EAU + 0.003)
    ny, nx = X.shape
    indices = np.arange(nx * ny).reshape(ny, nx)
    coins = [visible[:-1, :-1], visible[:-1, 1:], visible[1:, 1:], visible[1:, :-1]]
    garder = coins[0] | coins[1] | coins[2] | coins[3]
    quads = np.column_stack([indices[:-1, :-1][garder], indices[:-1, 1:][garder],
                             indices[1:, 1:][garder], indices[1:, :-1][garder]])
    if len(quads) == 0:
        return None
    # On ne garde que les sommets utilisés
    utilises, quads = np.unique(quads, return_inverse=True)
    quads = quads.reshape(-1, 4)
    sommets = np.column_stack([X.ravel()[utilises], Y.ravel()[utilises],
                               np.full(len(utilises), NIVEAU_EAU)])
    me = maillage(f"Eau_{mare.nom}", sommets, quads, lisse=False)
    me.materials.append(materiaux.eau_marecage(f"Eau_{mare.id[-4:]}"))
    obj = objet(PREFIXE + f"Eau_{mare.nom}", me, col)
    obj["zone_id"] = mare.id
    obj["capacite"] = mare.capacite
    obj["remplissage"] = 0.0
    return obj


def _anneau_de_boue(mare, relief, rng, nombre):
    """Des points sur la boue du bord de l'eau, hors des chemins."""
    x0, x1, y0, y1 = mare.limites(0.2)
    x, y = rng.uniform(x0, x1, 6000), rng.uniform(y0, y1, 6000)
    d = mare.distance(x, y)
    garder = ((d > -0.03) & (d < 0.12) & (relief.ecart_chemins(x, y) > 0.05)
              & (relief.distance_au_bord(x, y) > 0.05))
    return _espaces(np.column_stack([x[garder], y[garder]]), 0.1, nombre)


def construire_roseaux(mare, relief, col, rng):
    feuilles, massettes, tiges = [], [], []
    for cx, cy in _anneau_de_boue(mare, relief, rng, 26):
        for _ in range(int(rng.integers(6, 13))):
            px, py = cx + rng.normal(0, 0.012), cy + rng.normal(0, 0.012)
            pied = np.array([px, py, float(relief.hauteur(px, py)) - 0.004])
            feuilles.append(_feuille_de_roseau(pied, rng.uniform(0.1, 0.26), rng.uniform(0.006, 0.01),
                                               rng.uniform(0, 2 * np.pi), rng.uniform(0.01, 0.06)))
        for _ in range(int(rng.integers(0, 3))):  # des massettes dans un bouquet sur deux
            px, py = cx + rng.normal(0, 0.01), cy + rng.normal(0, 0.01)
            pied = np.array([px, py, float(relief.hauteur(px, py)) - 0.004])
            hauteur = rng.uniform(0.2, 0.34)
            haut = pied + np.array([rng.normal(0, 0.01), rng.normal(0, 0.01), hauteur])
            tiges.append(_cylindre(pied, haut, 0.0028, 0.0018))
            # Le "cigare" brun, un peu sous le sommet, puis une fine pointe
            debut = pied + (haut - pied) * 0.72
            fin = pied + (haut - pied) * 0.9
            massettes.append(_cylindre(debut, fin, 0.0075, 0.0075, 10))
            tiges.append(_cylindre(fin, haut + (haut - pied) * 0.08, 0.0015, 0.0004, 5))
    vert = materiaux.uni("Roseau", (0.13, 0.27, 0.05), 0.55)
    _creer(f"Roseaux_{mare.nom}", *_fusionner(feuilles + tiges), [vert], col)
    _creer(f"Massettes_{mare.nom}", *_fusionner(massettes), [materiaux.uni("Massette", (0.11, 0.045, 0.018), 0.85)],
           col)


def construire_nenuphars(mare, relief, col, rng):
    x0, x1, y0, y1 = mare.limites(0.0)
    x, y = rng.uniform(x0, x1, 6000), rng.uniform(y0, y1, 6000)
    # Sur l'eau, entre les chemins : les fourmis restent toujours visibles
    garder = ((mare.distance(x, y) < -0.05) & (relief.ecart_chemins(x, y) > 0.04)
              & (relief.hauteur(x, y) < NIVEAU_EAU - 0.004))
    places = _espaces(np.column_stack([x[garder], y[garder]]), 0.09, 30)
    feuilles, fleurs, indices = [], [], []
    for px, py in places:
        rayon = rng.uniform(0.024, 0.048)
        centre = np.array([px, py, NIVEAU_EAU + 0.0015])
        feuilles.append(_disque_entaille(centre, rayon, rng.uniform(0, 2 * np.pi)))
        if rng.random() < 0.3:
            s, t, m = _fleur(centre + np.array([rayon * 0.15, 0.0, 0.001]), rayon * 0.5, rng)
            fleurs.append((s, t))
            indices += m
    _creer(f"Nenuphars_{mare.nom}", *_fusionner(feuilles),
           [materiaux.uni("Nenuphar", (0.05, 0.19, 0.035), 0.3)], col)
    if fleurs:
        _creer(f"Fleurs_nenuphar_{mare.nom}", *_fusionner(fleurs),
               [materiaux.uni("Fleur_nenuphar", (0.9, 0.36, 0.55), 0.5),
                materiaux.uni("Coeur_nenuphar", (0.95, 0.72, 0.1), 0.5)], col, indices)


def construire_marecage(dispo, relief, col, rng):
    """Construit chaque marécage. Renvoie {id de la zone: objet de l'eau}."""
    eaux = {}
    for mare in dispo.marecages:
        eau = construire_eau(mare, relief, col)
        if eau is not None:
            eaux[mare.id] = eau
        construire_roseaux(mare, relief, col, rng)
        construire_nenuphars(mare, relief, col, rng)
    return eaux


def regler_eau(eau, taux):
    """Change la couleur de l'eau (taux de remplissage de 0 à 1)."""
    eau["remplissage"] = float(min(max(taux, 0.0), 1.0))
    eau.update_tag()
