"""Le monde miniature : de grandes arches au-dessus des chemins et des détails magiques.

- arches de pierres moussues, avec de la mousse qui pend et des gouttes de rosée ;
- arches de racines torsadées, avec du lierre ;
- branches mortes en arche, couvertes de champignons en console et de petits champignons lumineux ;
- bouquets de grands champignons lumineux (avec une petite lumière) ;
- lucioles qui clignotent au-dessus du diorama.

Les arches enjambent les chemins assez haut pour que les fourmis passent dessous.
Leurs pieds restent sur le sable, hors des chemins et des salles.
"""

import math

import bpy
import numpy as np

from rendu_3d import materiaux
from rendu_3d.decor import _courbe_racine, _libre
from rendu_3d.geometrie import graine_de
from rendu_3d.nature import boule, deformer, joindre, petale, tige, tour
from rendu_3d.outils_blender import PREFIXE, assembler, gabarit_sphere, maillage, objet, ajouter_couleurs

PASSAGE = 0.27  # hauteur libre sous une arche (une fourmi debout mesure environ 0,16)
ESPACE_ARCHES = 1.25  # distance minimale entre deux grandes arches


# ---------- Où poser les arches ----------


def _emplacements(dispo, relief, rng, voulu):
    """Des endroits au milieu des tunnels, loin des salles et du marécage."""
    candidats = []
    for tunnel in dispo.tunnels:
        if tunnel.depart.marecage is not None or tunnel.arrive.marecage is not None:
            continue
        for s_ in (0.5, 0.42, 0.58):
            p, d = tunnel.point(s_)
            loin = min(math.dist(p, tunnel.depart.point) - tunnel.depart.rayon,
                       math.dist(p, tunnel.arrive.point) - tunnel.arrive.rayon)
            if loin > 0.5:
                candidats.append((tunnel, p, d / np.linalg.norm(d)))
                break
    places = []
    for i in rng.permutation(len(candidats)):
        if len(places) >= voulu:
            break
        tunnel, p, d = candidats[i]
        if any(math.dist(p, q[1]) < ESPACE_ARCHES for q in places):
            continue
        places.append((tunnel, p, d))
    return places


def _ligne_d_arche(tunnel, centre, d, relief, rng, sommet, debord=0.0, points=21):
    """La ligne centrale d'une arche : (xy, z, u). Renvoie None si un pied tombe dans un chemin."""
    n = np.array([-d[1], d[0]])
    demi = tunnel.demi_largeur + tunnel.talus + rng.uniform(0.13, 0.2)
    biais = d * rng.uniform(-0.08, 0.08)
    u = np.linspace(-1.0 - debord, 1.0 + debord, points)
    xy = centre + np.outer(u * demi, n) + np.outer(u, biais)
    # Les points posés sur le sable (les pieds) doivent rester hors des chemins
    pieds = xy[np.abs(u) >= 0.95]
    if np.any(relief.ecart(pieds[:, 0], pieds[:, 1]) < 0.03):
        return None
    sable = relief.hauteur(xy[:, 0], xy[:, 1])
    dedans = np.clip(1.0 - u ** 2, 0.0, 1.0)
    z = sable + sommet * dedans ** 0.55 - 0.25 * np.clip(np.abs(u) - 1.0, 0.0, None)
    return xy, z, u


def _cadre(xy, z):
    """Pour chaque point d'une ligne 3D : tangente, et deux directions perpendiculaires."""
    p = np.column_stack([xy, z])
    t = np.gradient(p, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    haut = np.array([0.0, 0.0, 1.0])
    cote = np.cross(t, haut)
    cote /= np.maximum(np.linalg.norm(cote, axis=1, keepdims=True), 1e-9)
    dessus = np.cross(cote, t)
    return p, t, cote, dessus


# ---------- Arche de pierres moussues ----------


def arche_de_pierres(tunnel, centre, d, relief, rng, col, numero):
    sommet = rng.uniform(0.36, 0.44)
    ligne = _ligne_d_arche(tunnel, centre, d, relief, rng, sommet, points=11)
    if ligne is None:
        return None
    xy, z, u = ligne
    p, t, cote, dessus = _cadre(xy, z)
    m = len(p)
    rayons = 0.07 + 0.012 * (1 - np.abs(u)) + rng.uniform(-0.008, 0.008, m)
    rayons[[0, -1]] *= 1.35  # de grosses pierres d'appui
    p[[0, -1], 2] -= rayons[[0, -1]] * 0.5
    # Le dessous de l'arche reste assez haut pour les fourmis
    p[:, 2] = np.maximum(p[:, 2], np.where(np.abs(u) < 0.55, relief.hauteur(xy[:, 0], xy[:, 1]) + PASSAGE + rayons,
                                           p[:, 2]))
    matrices = np.stack([t, cote, dessus], axis=2)  # colonnes : le long, à côté, dessus
    echelles = np.column_stack([rayons * 1.25, rayons * rng.uniform(0.95, 1.2, m), rayons * 0.95])
    variante = (deformer(gabarit_sphere(3)[0], graine_de(f"arche{numero}"), 0.5), gabarit_sphere(3)[1])
    me = assembler(f"Arche_pierre_{numero}", variante, p, echelles, matrices, np.ones((m, 3)))
    me.materials.append(materiaux.pierre_moussue())
    arche = objet(PREFIXE + f"Arche_pierre_{numero}", me, col)
    arche["direction_chemin"] = [float(v) for v in d]

    # De la mousse qui pend sous l'arche, sans descendre trop bas
    morceaux = []
    vert = (0.16, 0.3, 0.06)
    for i in np.flatnonzero(np.abs(u) < 0.8):
        for _ in range(int(rng.integers(2, 5))):
            depart = p[i] - dessus[i] * rayons[i] * 0.8 + cote[i] * rng.uniform(-0.6, 0.6) * rayons[i]
            plancher = float(relief.hauteur(*depart[:2])) + PASSAGE - 0.02
            longueur = min(rng.uniform(0.03, 0.09), depart[2] - plancher)
            if longueur < 0.015:
                continue
            bout = depart + np.array([rng.normal(0, 0.006), rng.normal(0, 0.006), -longueur])
            morceaux.append(tige([depart, (depart + bout) / 2 + [0, 0, 0.004], bout], 0.004, 0.0012, vert, 4))
    # Des touffes de mousse et de petites fougères sur le dessus
    for i in range(m):
        if rng.random() < 0.5:
            base = p[i] + dessus[i] * rayons[i] * 0.85
            for _ in range(int(rng.integers(3, 7))):
                a = rng.uniform(0, 2 * np.pi)
                direction = np.array([math.cos(a), math.sin(a), rng.uniform(0.6, 1.4)])
                morceaux.append(petale(base, direction, rng.uniform(0.025, 0.05), 0.012, 0.004,
                                       (0.22, 0.42, 0.08)))
    if morceaux:
        s, tri, c = joindre(*morceaux)
        mousse = maillage(f"Mousse_pendante_{numero}", s, tri)
        ajouter_couleurs(mousse, c)
        mousse.materials.append(materiaux.couleur_par_sommet("Mousse_pendante", 0.7, 0.35, 0.1))
        objet(PREFIXE + f"Mousse_pendante_{numero}", mousse, col)
    # Des gouttes de rosée sur le dessus des pierres
    gouttes = [p[i] + dessus[i] * rayons[i] * 0.9 + cote[i] * rng.uniform(-0.5, 0.5) * rayons[i]
               for i in range(m) for _ in range(int(rng.integers(0, 3)))]
    return p, gouttes


# ---------- Arche de racines torsadées ----------


def arche_de_racines(tunnel, centre, d, relief, rng, col, numero):
    sommet = rng.uniform(0.36, 0.46)
    ligne = _ligne_d_arche(tunnel, centre, d, relief, rng, sommet, debord=0.3, points=31)
    if ligne is None:
        return None
    xy, z, u = ligne
    p, t, cote, dessus = _cadre(xy, z)
    mat = materiaux.racine_vernie()
    tours = rng.uniform(1.2, 2.0)
    brins = int(rng.integers(2, 4))
    rayon_torsade = rng.uniform(0.028, 0.04)
    for k in range(brins):
        phase = 2 * np.pi * k / brins + rng.uniform(-0.3, 0.3)
        angle = phase + u * tours * np.pi
        decalage = rayon_torsade * (np.cos(angle)[:, None] * cote + np.sin(angle)[:, None] * dessus)
        points = p + decalage
        # Plus épaisse en bas, avec des nœuds
        rayons = (0.034 - 0.012 * (1 - np.abs(np.clip(u, -1, 1)))) * (1 + 0.15 * np.sin(u * rng.uniform(9, 15)))
        racine = _courbe_racine(f"Racine_torsadee_{numero}_{k + 1}", np.column_stack([points, rayons]), mat, col)
        racine["direction_chemin"] = [float(v) for v in d]
    # Du lierre qui grimpe le long des racines
    feuilles = []
    for i in range(len(p)):
        if abs(u[i]) > 1.0 or rng.random() < 0.35:
            continue
        for _ in range(int(rng.integers(1, 3))):
            a = rng.uniform(0, 2 * np.pi)
            base = p[i] + (rayon_torsade + 0.02) * (math.cos(a) * cote[i] + math.sin(a) * dessus[i])
            direction = np.array([*(rng.normal(0, 1, 2)), rng.uniform(-0.6, 0.4)])
            feuilles.append(petale(base, direction, rng.uniform(0.018, 0.03), 0.018, 0.003,
                                   (0.1, 0.32, 0.06) if rng.random() < 0.7 else (0.25, 0.45, 0.1), 0.35))
    if feuilles:
        s, tri, c = joindre(*feuilles)
        me = maillage(f"Lierre_{numero}", s, tri)
        ajouter_couleurs(me, c)
        me.materials.append(materiaux.couleur_par_sommet("Lierre", 0.5, 0.4, 0.05))
        objet(PREFIXE + f"Lierre_{numero}", me, col)
    return p, []


# ---------- Branche morte en arche ----------


def arche_de_branche(tunnel, centre, d, relief, rng, col, numero):
    sommet = rng.uniform(0.34, 0.42)
    ligne = _ligne_d_arche(tunnel, centre, d, relief, rng, sommet, debord=0.25, points=25)
    if ligne is None:
        return None
    xy, z, u = ligne
    p, t, cote, dessus = _cadre(xy, z)
    rayons = (0.05 - 0.012 * (u + 1) / 2) * (1 + 0.12 * np.sin(u * rng.uniform(10, 16) + rng.uniform(0, 6)))
    branche = _courbe_racine(f"Branche_{numero}", np.column_stack([p, rayons]), materiaux.ecorce(), col)
    branche["direction_chemin"] = [float(v) for v in d]

    # Des champignons en console sur les côtés, et de petits champignons lumineux sur le dessus
    consoles, lumineux = [], []
    for i in np.flatnonzero(np.abs(u) < 0.9):
        if rng.random() < 0.3:
            sens = rng.choice([-1.0, 1.0])
            base = p[i] + cote[i] * sens * rayons[i] * 0.9
            for etage in range(int(rng.integers(1, 4))):
                r = rng.uniform(0.018, 0.032) * (1 - 0.2 * etage)
                centre_ = base + cote[i] * sens * r * 0.55 + np.array([0, 0, -0.012 * etage])
                couleur = (0.85, 0.48, 0.16) if rng.random() < 0.6 else (0.92, 0.82, 0.62)
                consoles.append(boule(centre_, (r, r, r * 0.28), couleur, 2))
        if abs(u[i]) < 0.6 and rng.random() < 0.35:
            base = p[i] + dessus[i] * rayons[i] * 0.85
            h = rng.uniform(0.018, 0.035)
            r = rng.uniform(0.008, 0.014)
            lumineux.append((base, h, r))
    if consoles:
        s, tri, c = joindre(*consoles)
        me = maillage(f"Consoles_{numero}", s, tri)
        ajouter_couleurs(me, c)
        me.materials.append(materiaux.couleur_par_sommet("Champignons_console", 0.6, 0.2, 0.15))
        objet(PREFIXE + f"Consoles_{numero}", me, col)
    _champignons_lumineux(f"Branche_{numero}", lumineux, col, lumiere=False)
    return p, []


# ---------- Champignons lumineux ----------

LUEURS = [(0.15, 0.95, 0.85), (0.55, 0.95, 0.25), (0.35, 0.6, 1.0)]


def _champignons_lumineux(nom, liste, col, couleur=None, lumiere=True):
    """liste : [(pied (x, y, z), hauteur, rayon du chapeau), ...]."""
    if not liste:
        return
    couleur = couleur or LUEURS[0]
    pieds, chapeaux = [], []
    for base, h, r in liste:
        base = np.asarray(base, dtype=float)
        pieds.append(tour([(r * 0.32, 0), (r * 0.26, h * 0.6), (r * 0.22, h)], [(0.9, 0.88, 0.8)] * 3, 10))
        pieds[-1] = (pieds[-1][0] + base, pieds[-1][1], pieds[-1][2])
        profil = [(r * 0.2, h), (r, h + r * 0.1), (r * 0.92, h + r * 0.45), (r * 0.55, h + r * 0.8), (0, h + r * 0.92)]
        s, tri, c = tour(profil, [couleur] * len(profil), 18)
        chapeaux.append((s + base, tri, c))
    s, tri, c = joindre(*pieds)
    me = maillage(f"Pieds_lumineux_{nom}", s, tri)
    ajouter_couleurs(me, c)
    me.materials.append(materiaux.couleur_par_sommet("Pieds_lumineux", 0.5, 0.5, 0.05))
    objet(PREFIXE + f"Pieds_lumineux_{nom}", me, col)
    s, tri, _c = joindre(*chapeaux)
    me = maillage(f"Chapeaux_lumineux_{nom}", s, tri)
    me.materials.append(materiaux.lueur(f"Lueur_{LUEURS.index(couleur) if couleur in LUEURS else 0}", couleur))
    objet(PREFIXE + f"Chapeaux_lumineux_{nom}", me, col)
    if lumiere:
        # Une petite lumière colorée éclaire le sable autour du bouquet
        centre = np.mean([np.asarray(b) + [0, 0, h * 0.8] for b, h, _ in liste], axis=0)
        donnees = bpy.data.lights.new(PREFIXE + f"Lueur_{nom}", "POINT")
        donnees.energy = 1.6
        donnees.color = couleur
        donnees.shadow_soft_size = 0.03
        lampe = objet(PREFIXE + f"Lueur_{nom}", donnees, col)
        lampe.location = centre


def construire_bouquets_lumineux(relief, col, rng, evites, nombre):
    places = relief.points(rng, 3000, 0.14)
    places = places[_libre(places, evites, 0.12)] if len(places) else places
    choisis = []
    for x, y in places:
        if len(choisis) >= nombre:
            break
        if all(math.dist((x, y), q) > 0.9 for q in choisis):
            choisis.append((x, y))
    prise = []
    for k, (x, y) in enumerate(choisis):
        couleur = LUEURS[k % len(LUEURS)]
        liste = []
        for _ in range(int(rng.integers(3, 7))):
            px, py = x + rng.normal(0, 0.035), y + rng.normal(0, 0.035)
            if relief.ecart(px, py) < 0.06:
                continue
            grand = rng.random() < 0.4
            h = rng.uniform(0.09, 0.17) if grand else rng.uniform(0.03, 0.07)
            r = rng.uniform(0.03, 0.05) if grand else rng.uniform(0.012, 0.025)
            liste.append(((px, py, float(relief.hauteur(px, py)) - 0.003), h, r))
        _champignons_lumineux(f"Bouquet_{k + 1}", liste, col, couleur)
        prise.append((x, y, 0.12))
    return prise


# ---------- Lucioles et rosée ----------


def construire_lucioles(relief, col, rng, autour, nombre=90):
    """Des lucioles qui flottent, surtout près des arches et des champignons."""
    centres = np.asarray(autour, dtype=float).reshape(-1, 2)
    if len(centres) == 0:
        return
    choix = centres[rng.integers(0, len(centres), nombre)]
    xy = choix + rng.normal(0, 0.25, (nombre, 2))
    xy[:, 0] = np.clip(xy[:, 0], relief.x0 + 0.05, relief.x1 - 0.05)
    xy[:, 1] = np.clip(xy[:, 1], relief.y0 + 0.05, relief.y1 - 0.05)
    z = relief.hauteur(xy[:, 0], xy[:, 1]) + rng.uniform(0.08, 0.45, nombre)
    taille = rng.uniform(0.003, 0.005, nombre)
    me = assembler("Lucioles", gabarit_sphere(1), np.column_stack([xy, z]), np.repeat(taille[:, None], 3, axis=1),
                   np.repeat(np.eye(3)[None], nombre, axis=0), np.ones((nombre, 3)))
    me.materials.append(materiaux.lucioles())
    obj = objet(PREFIXE + "Lucioles", me, col)
    # Tout l'essaim ondule doucement
    for index, (periode, ampleur) in enumerate(((173.0, 0.03), (211.0, 0.03), (97.0, 0.015))):
        pilote = obj.driver_add("location", index).driver
        pilote.expression = f"sin(frame / {periode} * 6.283) * {ampleur}"


def construire_rosee(gouttes, col, rng):
    if not gouttes:
        return
    gouttes = np.asarray(gouttes, dtype=float)
    n = len(gouttes)
    taille = rng.uniform(0.003, 0.0065, n)
    echelles = np.column_stack([taille, taille, taille * 0.8])
    me = assembler("Rosee", gabarit_sphere(2), gouttes + np.column_stack([np.zeros((n, 2)), taille * 0.6]),
                   echelles, np.repeat(np.eye(3)[None], n, axis=0), np.ones((n, 3)))
    me.materials.append(materiaux.rosee())
    objet(PREFIXE + "Rosee", me, col)


# ---------- Tout ensemble ----------


def construire_merveilles(dispo, relief, col, rng, evites):
    """Construit les grandes arches, les champignons lumineux, la rosée et les lucioles.

    Renvoie la place prise [(x, y, rayon), ...] pour que le reste du décor l'évite.
    """
    surface = (relief.x1 - relief.x0) * (relief.y1 - relief.y0)
    voulu = int(np.clip(surface / 2.0, 4, 10))
    styles = [arche_de_pierres, arche_de_racines, arche_de_branche]
    prise, centres, gouttes = [], [], []
    numero = 0
    for tunnel, p, d in _emplacements(dispo, relief, rng, voulu * 2):
        if numero >= voulu:
            break
        style = styles[numero % len(styles)]
        resultat = style(tunnel, p, d, relief, rng, col, numero + 1)
        if resultat is None:
            continue
        numero += 1
        points, gouttes_ici = resultat
        gouttes += gouttes_ici
        centres.append(p)
        prise.append((p[0], p[1], 0.45))  # pas d'autre arche ni de racine ici
        prise += [(x, y, 0.08) for x, y in points[:, :2]]
    prise += construire_bouquets_lumineux(relief, col, rng, evites + prise, int(np.clip(surface / 2.5, 4, 9)))
    construire_rosee(gouttes, col, rng)
    construire_lucioles(relief, col, rng, centres + [(x, y) for x, y, r in prise if r == 0.12])
    return prise
