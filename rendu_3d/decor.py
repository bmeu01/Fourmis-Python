"""Le décor du diorama : rochers moussus, cailloux, champignons, herbe et racines en arche.

Tout est posé sur le sable avec geometrie.Relief : rien ne bouche un chemin
ni une salle, et le décor suit le graphe quand on le modifie.
"""

import math

import bpy
import numpy as np

from rendu_3d import materiaux
from rendu_3d.construction import _angle_libre
from rendu_3d.geometrie import graine_de
from rendu_3d.nature import boule, deformer, joindre, placer_modeles, tour
from rendu_3d.outils_blender import PREFIXE, assembler, couleurs_aleatoires, gabarit_sphere, objet, rotations

PIERRES = [(0.46, 0.38, 0.3), (0.58, 0.5, 0.4), (0.36, 0.3, 0.25)]
# Herbe vert tendre : foncée au pied, vert-jaune au bout
PIED_HERBE = (0.1, 0.19, 0.025)
BOUTS_HERBE = [(0.55, 0.68, 0.1), (0.66, 0.7, 0.13), (0.45, 0.62, 0.08), (0.72, 0.68, 0.16)]


def _libre(xy, evites, marge=0.0):
    """Vrai pour les points (n, 2) assez loin de chaque (x, y, rayon) à éviter."""
    xy = np.asarray(xy, dtype=float).reshape(-1, 2)
    garder = np.ones(len(xy), dtype=bool)
    for x, y, r in evites:
        garder &= np.hypot(xy[:, 0] - x, xy[:, 1] - y) > r + marge
    return garder


def _drapeaux(dispo):
    """La place des drapeaux plantés au bord des nids (voir construction)."""
    places = []
    for salle in dispo.salles:
        if salle.type == "NID":
            libre = _angle_libre(salle)
            places.append((salle.x + (salle.rayon + 0.07) * math.cos(libre),
                           salle.y + (salle.rayon + 0.07) * math.sin(libre), 0.14))
    return places


# ---------- Racines en arche au-dessus des chemins ----------


def _courbe_racine(nom, points, mat, col):
    """Une racine lisse : points = [(x, y, z, rayon), ...]."""
    courbe = bpy.data.curves.new(PREFIXE + nom, "CURVE")
    courbe.dimensions = "3D"
    courbe.bevel_depth = 1.0
    courbe.bevel_resolution = 4
    courbe.resolution_u = 10
    courbe.use_fill_caps = True
    spline = courbe.splines.new("NURBS")
    spline.points.add(len(points) - 1)
    for point, (x, y, z, r) in zip(spline.points, points):
        point.co = (x, y, z, 1.0)
        point.radius = r
    spline.use_endpoint_u = True
    spline.order_u = 4
    courbe.materials.append(mat)
    return objet(PREFIXE + nom, courbe, col)


def _arche(tunnel, centre, direction, relief, rng, rayon, sommet):
    """Les points d'une racine qui sort du sable, enjambe le chemin et rampe de l'autre côté."""
    d = direction / np.linalg.norm(direction)
    n = np.array([-d[1], d[0]]) * rng.choice([-1.0, 1.0])
    demi = tunnel.demi_largeur + tunnel.talus + rng.uniform(0.1, 0.18)
    biais = d * rng.uniform(-0.12, 0.12)  # l'arche traverse un peu en biais
    penche = d * rng.uniform(-0.08, 0.08)  # et penche un peu le long du chemin
    u = np.linspace(-1.0, 1.0, 13)
    xy = centre + np.outer(u * demi, n) - np.outer(u, biais) + np.outer(1 - u ** 2, penche)
    if np.any(relief.ecart(xy[[0, -1], 0], xy[[0, -1], 1]) < 0.02):
        return None  # un pied tomberait dans un autre chemin
    # Une arche ronde et large, un peu bosselée
    hauteur = np.sin(np.pi * (u + 1) / 2) ** 0.7 * sommet * (1 + 0.08 * np.sin(u * rng.uniform(5, 9)))

    def queue(depart, dehors):
        """La racine rampe sur le sable, puis plonge dedans."""
        angle = math.atan2(dehors[1], dehors[0])
        points, q = [], np.array(depart, dtype=float)
        for _ in range(int(rng.integers(4, 9))):
            angle += rng.normal(0, 0.35)
            q = q + 0.07 * np.array([math.cos(angle), math.sin(angle)])
            if relief.ecart(q[0], q[1]) < 0.04 or relief.distance_au_bord(q[0], q[1]) < 0.06:
                break
            points.append(q)
        return points

    debut, fin = queue(xy[0], -n), queue(xy[-1], n)
    plan = np.array(debut[::-1] + list(xy) + fin)
    en_l_air = np.concatenate([np.zeros(len(debut)), hauteur, np.zeros(len(fin))])
    longueurs = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(plan, axis=0).T))])
    t = longueurs / longueurs[-1]
    # Épaisse côté arbre, fine au bout, avec des nœuds
    rayons = rayon * (1.35 - 0.95 * t) * (1 + 0.15 * np.sin(longueurs * rng.uniform(18, 30) + rng.uniform(0, 6.3)))
    # Les bouts s'enfoncent : à moitié enterrés près de l'arche, puis sous le sable
    bouts = np.minimum(t, 1 - t) * longueurs[-1]
    z = relief.hauteur(plan[:, 0], plan[:, 1]) + en_l_air + rayons * np.clip(bouts / 0.25, 0.0, 1.0) * 0.4 - rayons * 0.5
    z[0] -= 2.5 * rayons[0]
    z[-1] -= 2.5 * rayons[-1]
    return np.column_stack([plan, z, rayons])


def construire_racines(dispo, relief, col, rng, evites):
    """3 à 6 racines vernies en arche au-dessus des chemins, loin des salles. Renvoie la place prise."""
    mat = materiaux.racine_vernie()
    candidats = []
    for tunnel in dispo.tunnels:
        for s_ in (0.5, 0.38, 0.62):
            p, d = tunnel.point(s_)
            loin = min(math.dist(p, tunnel.depart.point) - tunnel.depart.rayon,
                       math.dist(p, tunnel.arrive.point) - tunnel.arrive.rayon)
            if loin > 0.45 and _libre([p], evites, 0.3)[0]:
                candidats.append((tunnel, p, d))
                break
    ordre = rng.permutation(len(candidats))
    voulu = int(np.clip(len(dispo.tunnels) // 12, 3, 6))
    places, prise = [], []
    for i in ordre:
        if len(places) >= voulu:
            break
        tunnel, p, d = candidats[i]
        if any(math.dist(p, q) < 1.6 for q in places):
            continue
        points = _arche(tunnel, p, d, relief, rng, rng.uniform(0.06, 0.08), rng.uniform(0.2, 0.28))
        if points is None:
            continue
        racine = _courbe_racine(f"Racine_{len(places) + 1}", points, mat, col)
        racine["direction_chemin"] = [float(v) for v in d / np.linalg.norm(d)]
        places.append(tuple(p))
        dehors = relief.ecart(points[:, 0], points[:, 1]) > 0
        prise += [(x, y, 0.06) for x, y in points[dehors, :2]]
    return prise


# ---------- Rochers et cailloux moussus ----------


def _variantes_rocher(nombre, subdivisions, force, nom):
    return [(deformer(gabarit_sphere(subdivisions)[0], graine_de(f"{nom}{k}"), force),
             gabarit_sphere(subdivisions)[1]) for k in range(nombre)]


def _poser_rochers(nom, places, relief, rng, mat, col, subdivisions=3, force=0.45, aplati=(0.62, 0.9)):
    """Des rochers ronds, bosselés et un peu enfoncés. places = [(x, y, rayon), ...]."""
    places = np.asarray(places, dtype=float).reshape(-1, 3)
    variantes = _variantes_rocher(4, subdivisions, force, nom)
    choix = rng.integers(0, len(variantes), len(places))
    for k, gabarit_ in enumerate(variantes):
        part = places[choix == k]
        m = len(part)
        if m == 0:
            continue
        r = part[:, 2]
        haut = rng.uniform(*aplati, m)
        echelles = np.column_stack([r, r * rng.uniform(0.75, 1.0, m), r * haut])
        z = relief.hauteur(part[:, 0], part[:, 1]) - 0.3 * r * haut
        me = assembler(f"{nom}_{k + 1}", gabarit_, np.column_stack([part[:, :2], z]), echelles,
                       rotations(rng.uniform(0, 6.3, m), rng.normal(0, 0.12, m), rng.normal(0, 0.12, m)),
                       np.ones((m, 3)))
        me.materials.append(mat)
        objet(PREFIXE + f"{nom}_{k + 1}", me, col)


def construire_rochers(relief, col, rng, evites):
    """De gros rochers couverts de mousse, souvent par deux ou trois. Renvoie [(x, y, rayon), ...]."""
    surface = (relief.x1 - relief.x0) * (relief.y1 - relief.y0)
    voulu = int(np.clip(surface / 2.4, 10, 70))
    candidats = relief.points(rng, 4000, 0.12)
    if len(candidats) == 0:
        return []
    ecart = relief.ecart(candidats[:, 0], candidats[:, 1])
    bord = relief.distance_au_bord(candidats[:, 0], candidats[:, 1])
    ordre = np.argsort(-(ecart + rng.uniform(0, 0.5, len(ecart))))  # d'abord les grands espaces libres
    places = []

    def essayer(x, y, r_voulu):
        ecart_ici = float(relief.ecart(x, y))
        r = min(r_voulu, (ecart_ici - 0.03) / 1.2, float(relief.distance_au_bord(x, y)) + 0.02)
        if r < 0.05 or not _libre([(x, y)], evites, r + 0.04)[0]:
            return None
        if places:
            p = np.array(places)
            if np.any(np.hypot(p[:, 0] - x, p[:, 1] - y) < (r + p[:, 2]) * 0.85):
                return None
        places.append((x, y, r))
        return r

    gros = 0
    for i in ordre:
        if gros >= voulu:
            break
        rmax = min((ecart[i] - 0.03) / 1.2, bord[i] + 0.02, 0.6)
        if rmax < 0.12:
            continue
        r = essayer(*candidats[i], 0.12 + (rmax - 0.12) * rng.random() ** 0.9)
        if r is None:
            continue
        gros += 1
        # Un ou deux plus petits collés contre lui
        for _ in range(int(rng.integers(0, 3))):
            a = rng.uniform(0, 2 * np.pi)
            petit = r * rng.uniform(0.35, 0.6)
            essayer(candidats[i][0] + (r + petit * 0.7) * math.cos(a),
                    candidats[i][1] + (r + petit * 0.7) * math.sin(a), petit)
    _poser_rochers("Rochers_mousse", places, relief, rng, materiaux.mousse_rocher(), col)
    return places


def construire_cailloux(relief, col, rng, rochers):
    """Plein de petits cailloux : moussus pour la plupart, au pied des rochers et le long des chemins."""
    morceaux = []
    for x, y, r in rochers:
        k = int(rng.integers(3, 9))
        a = rng.uniform(0, 2 * np.pi, k)
        d = r * rng.uniform(1.0, 1.5, k)
        morceaux.append(np.column_stack([x + d * np.cos(a), y + d * np.sin(a)]))
    morceaux.append(relief.points(rng, 260, 0.02))
    pres = relief.points(rng, 3000, 0.008)
    pres = pres[relief.ecart(pres[:, 0], pres[:, 1]) < 0.08][:160]  # sur le petit bourrelet des chemins
    morceaux.append(pres)
    xy = np.vstack(morceaux)
    garder = (relief.ecart(xy[:, 0], xy[:, 1]) > 0.008) & (relief.distance_au_bord(xy[:, 0], xy[:, 1]) > 0.03)
    if rochers:
        garder &= _libre(xy, [(x, y, r * 0.95) for x, y, r in rochers])
    xy = xy[garder]
    taille = 0.012 + 0.035 * rng.random(len(xy)) ** 2
    places = np.column_stack([xy, taille])
    moussus = rng.random(len(xy)) < 0.75
    _poser_rochers("Cailloux_mousse", places[moussus], relief, rng, materiaux.mousse_rocher(), col, 2, 0.4,
                   (0.6, 0.85))

    pierres = places[~moussus]
    m = len(pierres)
    if m:
        variante = _variantes_rocher(1, 2, 0.5, "pierre")[0]
        echelles = np.column_stack([pierres[:, 2], pierres[:, 2] * 0.8, pierres[:, 2] * 0.55])
        z = relief.hauteur(pierres[:, 0], pierres[:, 1]) - 0.15 * pierres[:, 2]
        me = assembler("Cailloux_pierre", variante, np.column_stack([pierres[:, :2], z]), echelles,
                       rotations(rng.uniform(0, 6.3, m)), couleurs_aleatoires(rng, PIERRES, m, 0.15))
        me.materials.append(materiaux.couleur_par_sommet("Pierres", 0.75, 0.0, 0.3))
        objet(PREFIXE + "Cailloux_pierre", me, col)


# ---------- Champignons et herbe ----------


def _champignon_creme(rng):
    """Un champignon crème au chapeau rond, moucheté de rose."""
    creme, chapeau, rose = (0.93, 0.86, 0.72), (0.96, 0.88, 0.76), (0.92, 0.38, 0.48)
    h = rng.uniform(0.07, 0.12)
    pied = tour([(0.022, 0), (0.018, 0.03), (0.016, h * 0.7), (0.017, h)], [creme] * 4, 12)
    profil = [(0.017, h), (0.068, h + 0.004), (0.08, h + 0.02), (0.068, h + 0.045), (0.04, h + 0.062),
              (0.0, h + 0.068)]
    tete = tour(profil, [(0.85, 0.75, 0.6)] * 2 + [chapeau] * 4, 22)
    morceaux = [pied, tete]
    for _ in range(int(rng.integers(8, 15))):
        a = rng.uniform(0, 2 * np.pi)
        r = rng.uniform(0.0, 0.066)
        z = float(np.interp(r, [0.0, 0.04, 0.068, 0.08], [h + 0.068, h + 0.062, h + 0.045, h + 0.02]))
        taille = rng.uniform(0.006, 0.011)
        morceaux.append(boule((r * math.cos(a), r * math.sin(a), z - 0.001), (taille, taille, taille * 0.4), rose))
    return joindre(*morceaux)


def _bouquet_corail(rng):
    """Un bouquet de petits champignons rose corail serrés les uns contre les autres."""
    corail, pied = (0.95, 0.36, 0.28), (0.96, 0.72, 0.6)
    morceaux = []
    for _ in range(int(rng.integers(5, 10))):
        x, y = rng.normal(0, 0.025, 2)
        h = rng.uniform(0.035, 0.11)
        r = rng.uniform(0.014, 0.028)
        penche = rng.normal(0, 0.015, 2)
        s, t, c = joindre(
            tour([(0.005, 0), (0.004, h)], [pied] * 2, 8),
            tour([(0.004, h), (r, h + 0.003), (r * 0.85, h + r * 0.5), (r * 0.45, h + r * 0.8), (0, h + r * 0.9)],
                 [corail] * 5, 14))
        s = s + np.column_stack([penche[0] * s[:, 2] / h, penche[1] * s[:, 2] / h, np.zeros(len(s))])
        morceaux.append((s + [x, y, 0], t, c))
    return joindre(*morceaux)


def construire_champignons(relief, col, rng, rochers, evites):
    """Des champignons par petits groupes, souvent au pied des rochers."""
    mat = materiaux.couleur_par_sommet("Champignons_diorama", 0.45, 0.3, 0.08)
    modeles = [("creme", _champignon_creme(rng)) for _ in range(3)] + [("corail", _bouquet_corail(rng))
                                                                        for _ in range(3)]
    surface = (relief.x1 - relief.x0) * (relief.y1 - relief.y0)
    groupes = int(np.clip(surface / 3.0, 8, 45))
    centres = []
    for x, y, r in rochers[: groupes // 2]:
        a = rng.uniform(0, 2 * np.pi)
        centres.append((x + (r + 0.05) * math.cos(a), y + (r + 0.05) * math.sin(a)))
    centres += [tuple(p) for p in relief.points(rng, groupes - len(centres), 0.15)]

    positions = {k: [] for k in range(len(modeles))}
    for cx, cy in centres:
        creme = rng.random() < 0.6
        indices = [0, 1, 2] if creme else [3, 4, 5]
        for _ in range(int(rng.integers(1, 5 if creme else 3))):
            positions[int(rng.choice(indices))].append((cx + rng.normal(0, 0.06), cy + rng.normal(0, 0.06)))
    pas_dans = [(x, y, r * 0.9) for x, y, r in rochers] + list(evites)
    for k, (nom, modele) in enumerate(modeles):
        if not positions[k]:
            continue
        xy = np.array(positions[k])
        xy = xy[(relief.ecart(xy[:, 0], xy[:, 1]) > 0.1) & _libre(xy, pas_dans, 0.1)
                & (relief.distance_au_bord(xy[:, 0], xy[:, 1]) > 0.08)]
        m = len(xy)
        if m == 0:
            continue
        taille = rng.uniform(1.4, 2.4, m) if nom == "creme" else rng.uniform(1.8, 2.8, m)
        placer_modeles(f"Champignons_{nom}_{k + 1}", modele, relief.poser(xy, -0.004), np.column_stack([taille] * 3),
                       rotations(rng.uniform(0, 6.3, m), rng.normal(0, 0.08, m), rng.normal(0, 0.08, m)),
                       rng.uniform(0.92, 1.05, (m, 3)), mat, col)


def _touffe(rng, brins, hauteur):
    """Une touffe dense de larges brins d'herbe qui retombent vers l'extérieur."""
    morceaux = []
    t = np.linspace(0, 1, 7)
    for _ in range(brins):
        azimut = rng.uniform(0, 2 * np.pi)
        penche = rng.uniform(0.25, 1.0)
        h = hauteur * rng.uniform(0.45, 1.1)
        direction = np.array([math.cos(azimut), math.sin(azimut)])
        depart = rng.normal(0, 0.018, 2)
        xy = depart + np.outer(penche * h * t ** 1.6 * 0.7, direction)
        centre = np.column_stack([xy, h * (t - 0.3 * penche * t ** 2)])
        cote = np.array([-direction[1], direction[0], 0.0]) * rng.uniform(0.012, 0.02)
        largeur = (1 - t) ** 0.6
        sommets = np.vstack([centre - cote * largeur[:, None], centre + cote * largeur[:, None]])
        triangles = [(i, i + 1, 7 + i + 1) for i in range(6)] + [(i, 7 + i + 1, 7 + i) for i in range(6)]
        bout = np.asarray(BOUTS_HERBE[int(rng.integers(0, len(BOUTS_HERBE)))]) * rng.uniform(0.85, 1.1)
        degrade = np.outer(1 - t ** 0.45, PIED_HERBE) + np.outer(t ** 0.45, bout)
        morceaux.append((sommets, np.array(triangles), np.vstack([degrade, degrade])))
    return joindre(*morceaux)


def construire_herbes(relief, col, rng, rochers, evites):
    """Des touffes d'herbe vert tendre, serrées contre les rochers et au bord du diorama."""
    mat = materiaux.couleur_par_sommet("Herbe_diorama", 0.55, 0.35, 0.0)
    modeles = [_touffe(rng, int(rng.integers(30, 44)), 0.26) for _ in range(4)]
    morceaux = []
    for x, y, r in rochers:
        k = int(rng.integers(1, 4))
        a = rng.uniform(0, 2 * np.pi, k)
        morceaux.append(np.column_stack([x + (r + 0.03) * np.cos(a), y + (r + 0.03) * np.sin(a)]))
    surface = (relief.x1 - relief.x0) * (relief.y1 - relief.y0)
    morceaux.append(relief.points(rng, int(np.clip(surface * 0.9, 40, 200)), 0.12))
    bord = relief.points(rng, 3000, 0.12, 0.03)
    bord = bord[relief.distance_au_bord(bord[:, 0], bord[:, 1]) < 0.2][:80]  # le long du bord du diorama
    morceaux.append(bord)
    xy = np.vstack(morceaux)
    pas_dans = [(x, y, r * 0.9) for x, y, r in rochers] + list(evites)
    xy = xy[(relief.ecart(xy[:, 0], xy[:, 1]) > 0.09) & _libre(xy, pas_dans, 0.02)
            & (relief.distance_au_bord(xy[:, 0], xy[:, 1]) > 0.04)]
    choix = rng.integers(0, len(modeles), len(xy))
    for k, modele in enumerate(modeles):
        part = xy[choix == k]
        m = len(part)
        if m == 0:
            continue
        taille = rng.uniform(0.8, 1.35, m)
        teintes = rng.uniform(0.85, 1.12, (m, 1)) * np.ones((1, 3))
        placer_modeles(f"Herbe_{k + 1}", modele, relief.poser(part, -0.003), np.column_stack([taille] * 3),
                       rotations(rng.uniform(0, 6.3, m)), teintes, mat, col)


def construire_decor(dispo, relief, col, rng):
    """Tout le décor du diorama, des racines aux coccinelles."""
    from rendu_3d.merveilles import construire_merveilles

    evites = _drapeaux(dispo)
    # D'abord les grandes arches et les champignons lumineux : le reste du décor les évite
    evites += construire_merveilles(dispo, relief, col, rng, evites)
    evites += construire_racines(dispo, relief, col, rng, evites)
    rochers = construire_rochers(relief, col, rng, evites)
    construire_cailloux(relief, col, rng, rochers)
    construire_champignons(relief, col, rng, rochers, evites)
    construire_herbes(relief, col, rng, rochers, evites)

    from rendu_3d.details import construire_details

    construire_details(relief, col, rng, rochers, evites)
