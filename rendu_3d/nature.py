"""Le monde autour de la fourmilière : prairie, fleurs, champignons, arbres, mare, collines.

Tout est à l'échelle d'une fourmi de 8 cm : un brin d'herbe mesure 40 cm, une
marguerite 60 cm, un champignon 25 cm et un arbre une quinzaine de mètres.
Cette prairie est facultative (case « Prairie et forêt autour » du panneau) :
le diorama est alors posé dans l'herbe. Rien ne pousse sous le diorama : tout
est placé avec la carte du monde (geometrie.Monde), donc le décor suit le graphe.
"""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from rendu_3d import materiaux
from rendu_3d.construction import FEUILLES_VERTES, triangles_de_quads, tube_le_long
from rendu_3d.geometrie import MARGE_PLATE, graine_de
from rendu_3d.outils_blender import (
    PREFIXE,
    ajouter_attribut,
    ajouter_couleurs,
    collection,
    couleurs_aleatoires,
    gabarit,
    gabarit_sphere,
    maillage,
    objet,
    rotations,
)

VERTS_HERBE = [(0.05, 0.11, 0.02), (0.09, 0.17, 0.03), (0.14, 0.21, 0.04), (0.2, 0.22, 0.06)]


# ---------- Modèles colorés ----------
# Un modèle est (sommets, triangles, couleurs) : chaque sommet a sa couleur.


def joindre(*modeles):
    sommets, triangles, couleurs, decalage = [], [], [], 0
    for s, t, c in modeles:
        if len(s) == 0:
            continue
        sommets.append(np.asarray(s, dtype=float))
        triangles.append(np.asarray(t, dtype=np.int64) + decalage)
        c = np.asarray(c, dtype=float)
        couleurs.append(np.tile(c, (len(s), 1)) if c.ndim == 1 else c)
        decalage += len(s)
    return np.vstack(sommets), np.vstack(triangles), np.vstack(couleurs)


def placer_modeles(nom, modele, positions, echelles, matrices, teintes, materiau, col):
    """Copie un modèle coloré à chaque position et fusionne tout en un seul objet."""
    s, t, c = modele
    n = len(positions)
    if n == 0:
        return None
    k = len(s)
    locaux = s[None, :, :] * np.asarray(echelles, dtype=float).reshape(n, -1)[:, None, :]
    tournes = np.einsum("nij,nkj->nki", matrices, locaux)
    sommets = (tournes + np.asarray(positions, dtype=float)[:, None, :]).reshape(-1, 3)
    triangles = (t[None, :, :] + (np.arange(n) * k)[:, None, None]).reshape(-1, 3)
    couleurs = (c[None, :, :] * np.asarray(teintes, dtype=float)[:, None, :]).reshape(-1, 3)
    me = maillage(nom, sommets, triangles)
    ajouter_couleurs(me, np.clip(couleurs, 0, 1))
    me.materials.append(materiau)
    return objet(PREFIXE + nom, me, col)


def tige(points, rayon_bas, rayon_haut, couleur, cotes=6):
    """Un tube fin qui suit des points 3D (tige, roseau, branche)."""
    points = np.asarray(points, dtype=float)
    n = len(points)
    avant = np.gradient(points, axis=0)
    avant /= np.maximum(np.linalg.norm(avant, axis=1, keepdims=True), 1e-9)
    reference = np.where(np.abs(avant[:, 2:3]) > 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
    u = np.cross(avant, reference)
    u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9)
    v = np.cross(avant, u)
    rayons = np.linspace(rayon_bas, rayon_haut, n)
    angles = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
    sommets = (points[:, None, :] + rayons[:, None, None]
               * (np.cos(angles)[None, :, None] * u[:, None, :] + np.sin(angles)[None, :, None] * v[:, None, :]))
    quads = [(i * cotes + k, i * cotes + (k + 1) % cotes, (i + 1) * cotes + (k + 1) % cotes, (i + 1) * cotes + k)
             for i in range(n - 1) for k in range(cotes)]
    return sommets.reshape(-1, 3), triangles_de_quads(quads), np.asarray(couleur, dtype=float)


def tour(profil, couleurs, segments=18):
    """Un objet de révolution (champignon...) : profil = [(rayon, hauteur), ...] de bas en haut."""
    profil = np.asarray(profil, dtype=float)
    angles = np.linspace(0, 2 * np.pi, segments, endpoint=False)
    n = len(profil)
    sommets = np.empty((n, segments, 3))
    sommets[:, :, 0] = profil[:, 0:1] * np.cos(angles)
    sommets[:, :, 1] = profil[:, 0:1] * np.sin(angles)
    sommets[:, :, 2] = profil[:, 1:2]
    quads = [(i * segments + k, i * segments + (k + 1) % segments,
              (i + 1) * segments + (k + 1) % segments, (i + 1) * segments + k)
             for i in range(n - 1) for k in range(segments)]
    c = np.repeat(np.asarray(couleurs, dtype=float), segments, axis=0)
    return sommets.reshape(-1, 3), triangles_de_quads(quads), c


def petale(base, direction, longueur, largeur, creux, couleur, pointe=0.5):
    """Un pétale (ou une feuille) en éventail : base -> bout, légèrement creusé."""
    base, direction = np.asarray(base, float), np.asarray(direction, float)
    direction /= np.linalg.norm(direction)
    cote = np.cross(direction, [0, 0, 1.0])
    if np.linalg.norm(cote) < 1e-6:
        cote = np.array([1.0, 0, 0])
    cote /= np.linalg.norm(cote)
    normale = np.cross(cote, direction)
    t = np.linspace(0, 1, 5)
    demi = largeur * np.sin(np.pi * np.clip(t * (1 - pointe) + t ** 2 * pointe, 0, 1)) * 0.5
    demi[-1] = 0.0
    centre = base + np.outer(t * longueur, direction) + np.outer(creux * np.sin(np.pi * t), normale)
    gauche = centre - cote * demi[:, None] + normale * (np.abs(demi) * 0.6)[:, None]
    droite = centre + cote * demi[:, None] + normale * (np.abs(demi) * 0.6)[:, None]
    sommets = np.vstack([gauche, centre, droite])
    triangles = []
    for i in range(4):
        g0, g1, c0, c1, d0, d1 = i, i + 1, 5 + i, 6 + i, 10 + i, 11 + i
        triangles += [(g0, c0, c1), (g0, c1, g1), (c0, d0, d1), (c0, d1, c1)]
    return sommets, np.array(triangles), np.asarray(couleur, dtype=float)


def boule(centre, rayons, couleur, subdivisions=1):
    s, t = gabarit_sphere(subdivisions)
    return s * np.asarray(rayons) + np.asarray(centre), t, np.asarray(couleur, dtype=float)


def deformer(sommets, graine, force):
    """Bosselle une forme presque ronde (rochers, troncs, feuillages)."""
    bruit = np.random.default_rng(graine).random((64, 64, 64))

    def valeur(p):
        q = (p * 1.7 + 8.0) % 63.0
        i = q.astype(int)
        f = q - i
        f = f * f * (3 - 2 * f)
        total = 0.0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    poids = ((f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1])
                             * (f[:, 2] if dz else 1 - f[:, 2]))
                    total = total + poids * bruit[i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz]
        return total

    longueur = np.linalg.norm(sommets, axis=1, keepdims=True)
    direction = sommets / np.maximum(longueur, 1e-9)
    relief = valeur(direction) * 0.7 + valeur(direction * 2.3) * 0.3
    return sommets * (1 + force * (relief[:, None] - 0.5))


# ---------- Le sol de la prairie ----------


def construire_sol(monde, col):
    """Le sol de la prairie, avec sa mare."""
    sommets, quads, attributs = monde.maillage()
    me = maillage("Sol", sommets, quads)
    for nom, valeurs in attributs.items():
        ajouter_attribut(me, nom, valeurs)
    me.materials.append(materiaux.sol())
    sol = objet(PREFIXE + "Sol", me, col)

    # L'eau de la mare : une ellipse à plat, la rive du sol la découpe
    mx, my, rx, ry, _ = monde.mare
    angles = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    bord = np.column_stack([mx + 1.2 * rx * np.cos(angles), my + 1.2 * ry * np.sin(angles),
                            np.full(96, monde.niveau_eau)])
    sommets = np.vstack([[mx, my, monde.niveau_eau], bord])
    triangles = np.array([(0, 1 + i, 1 + (i + 1) % 96) for i in range(96)])
    me = maillage("Mare", sommets, triangles)
    me.materials.append(materiaux.eau())
    objet(PREFIXE + "Mare", me, col)
    return sol


# ---------- L'herbe (nœuds de géométrie) ----------


def touffe(rng, brins, hauteur, epis=False):
    """Une touffe de brins d'herbe courbés, foncés à la base et clairs au bout."""
    morceaux = []
    for _ in range(brins):
        azimut = rng.uniform(0, 2 * np.pi)
        penche = rng.uniform(0.15, 0.75)
        h = hauteur * rng.uniform(0.55, 1.1)
        t = np.linspace(0, 1, 6)
        depart = rng.normal(0, 0.012, 2)
        direction = np.array([math.cos(azimut), math.sin(azimut)])
        xy = depart + np.outer(penche * h * t ** 2 * 0.6, direction)
        centre = np.column_stack([xy, h * (t - 0.18 * penche * t ** 2)])
        cote = np.array([-direction[1], direction[0], 0.0]) * rng.uniform(0.006, 0.011)
        largeur = (1 - t) ** 0.7
        gauche = centre - cote * largeur[:, None]
        droite = centre + cote * largeur[:, None]
        sommets = np.vstack([gauche, droite])
        triangles = []
        for i in range(5):
            triangles += [(i, i + 1, 6 + i + 1), (i, 6 + i + 1, 6 + i)]
        teinte = np.asarray(VERTS_HERBE[rng.integers(0, len(VERTS_HERBE))]) * rng.uniform(0.85, 1.15)
        degrade = np.outer(0.45 + 0.75 * np.concatenate([t, t]), teinte)
        morceaux.append((sommets, np.array(triangles), np.clip(degrade, 0, 1)))
        if epis and rng.random() < 0.6:
            morceaux.append(boule(centre[-1] + [0, 0, 0.02], (0.008, 0.008, 0.035), (0.55, 0.5, 0.28)))
    return joindre(*morceaux)


def _socket(sockets, nom):
    """Le premier connecteur visible qui porte ce nom (certains nœuds en cachent)."""
    for socket in sockets:
        if socket.name == nom and getattr(socket, "enabled", True) and not getattr(socket, "is_unavailable", False):
            return socket
    return sockets[nom]


def construire_prairie(sol, rng, col_gabarits):
    """Des dizaines de milliers de touffes d'herbe, posées par un modificateur de nœuds."""
    mat = materiaux.couleur_par_sommet("Herbe", 0.55, 0.45, 0.0)
    gabarits = []
    for nom, brins, hauteur, epis in (("Touffe_courte", 7, 0.2, False), ("Touffe", 10, 0.38, False),
                                      ("Touffe_haute", 9, 0.6, True)):
        s, t, c = touffe(rng, brins, hauteur, epis)
        me = maillage(nom, s, t)
        ajouter_couleurs(me, c)
        me.materials.append(mat)
        gabarits.append(objet(PREFIXE + nom, me, col_gabarits))

    groupe = bpy.data.node_groups.get(PREFIXE + "Prairie")
    if groupe is not None:
        bpy.data.node_groups.remove(groupe)
    groupe = bpy.data.node_groups.new(PREFIXE + "Prairie", "GeometryNodeTree")
    groupe.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    groupe.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    noeuds, liens = groupe.nodes, groupe.links
    entree = noeuds.new("NodeGroupInput")
    sortie = noeuds.new("NodeGroupOutput")
    sortie.location = (1400, 0)
    joindre_ = noeuds.new("GeometryNodeJoinGeometry")
    joindre_.location = (1150, 0)
    liens.new(entree.outputs[0], joindre_.inputs[0])
    liens.new(joindre_.outputs[0], sortie.inputs[0])
    densite = noeuds.new("GeometryNodeInputNamedAttribute")
    densite.data_type = "FLOAT"
    densite.inputs["Name"].default_value = "herbe"
    densite.location = (-300, -300)

    for numero, (gabarit_obj, par_m2) in enumerate(zip(gabarits, (34.0, 22.0, 7.0))):
        y = -numero * 450
        fois = noeuds.new("ShaderNodeMath")
        fois.operation = "MULTIPLY"
        fois.inputs[1].default_value = par_m2
        fois.location = (0, y - 200)
        liens.new(_socket(densite.outputs, "Attribute"), fois.inputs[0])
        semer = noeuds.new("GeometryNodeDistributePointsOnFaces")
        semer.distribute_method = "RANDOM"
        semer.location = (250, y)
        liens.new(entree.outputs[0], semer.inputs["Mesh"])
        liens.new(fois.outputs[0], _socket(semer.inputs, "Density"))
        _socket(semer.inputs, "Seed").default_value = 11 + numero
        info = noeuds.new("GeometryNodeObjectInfo")
        info.inputs["Object"].default_value = gabarit_obj
        info.inputs["As Instance"].default_value = True
        info.location = (250, y - 250)
        tourner = noeuds.new("FunctionNodeRandomValue")
        tourner.data_type = "FLOAT_VECTOR"
        tourner.location = (500, y - 250)
        _socket(tourner.inputs, "Min").default_value = (-0.15, -0.15, 0.0)
        _socket(tourner.inputs, "Max").default_value = (0.15, 0.15, 6.283)
        _socket(tourner.inputs, "Seed").default_value = 3 + numero
        taille = noeuds.new("FunctionNodeRandomValue")
        taille.data_type = "FLOAT"
        taille.location = (500, y - 450)
        _socket(taille.inputs, "Min").default_value = 0.6
        _socket(taille.inputs, "Max").default_value = 1.45
        _socket(taille.inputs, "Seed").default_value = 7 + numero
        poser = noeuds.new("GeometryNodeInstanceOnPoints")
        poser.location = (850, y)
        liens.new(semer.outputs["Points"], poser.inputs["Points"])
        liens.new(info.outputs["Geometry"], poser.inputs["Instance"])
        liens.new(_socket(tourner.outputs, "Value"), poser.inputs["Rotation"])
        liens.new(_socket(taille.outputs, "Value"), poser.inputs["Scale"])
        liens.new(poser.outputs["Instances"], joindre_.inputs[0])

    modificateur = sol.modifiers.new("Prairie", "NODES")
    modificateur.node_group = groupe
    return modificateur


# ---------- Fleurs ----------


def _fleur(type_fleur, rng):
    """Une fleur de 1 m de haut (elle sera mise à l'échelle) : tige, feuilles et corolle."""
    vert_tige = np.array([0.08, 0.17, 0.035])
    courbure = rng.normal(0, 0.05, 2)
    t = np.linspace(0, 1, 7)
    points = np.column_stack([courbure[0] * t ** 2, courbure[1] * t ** 2, t])
    morceaux = [tige(points, 0.007, 0.005, vert_tige)]
    for hauteur in rng.uniform(0.1, 0.45, 2):
        azimut = rng.uniform(0, 2 * np.pi)
        morceaux.append(petale((0, 0, hauteur), (math.cos(azimut), math.sin(azimut), 0.6),
                               0.16, 0.05, 0.01, vert_tige * 1.2, 0.7))
    tete = points[-1]
    if type_fleur == "marguerite":
        for k in range(18):
            a = 2 * np.pi * k / 18
            morceaux.append(petale(tete, (math.cos(a), math.sin(a), 0.12), 0.075, 0.018, -0.004,
                                   (0.95, 0.95, 0.92), 0.3))
        morceaux.append(boule(tete + [0, 0, 0.004], (0.022, 0.022, 0.012), (0.95, 0.68, 0.05)))
    elif type_fleur == "coquelicot":
        for k in range(4):
            a = 2 * np.pi * k / 4 + 0.3
            morceaux.append(petale(tete, (math.cos(a), math.sin(a), 0.9), 0.08, 0.085, 0.025,
                                   (0.82, 0.05, 0.03), 0.2))
        morceaux.append(boule(tete + [0, 0, 0.012], (0.014, 0.014, 0.016), (0.08, 0.1, 0.04)))
    elif type_fleur == "bleuet":
        for k in range(12):
            a = 2 * np.pi * k / 12
            morceaux.append(petale(tete, (math.cos(a), math.sin(a), 0.5), 0.045, 0.02, 0.004,
                                   (0.12, 0.28, 0.9), 0.1))
        morceaux.append(boule(tete, (0.016, 0.016, 0.012), (0.2, 0.15, 0.45)))
    elif type_fleur == "bouton_or":
        for k in range(5):
            a = 2 * np.pi * k / 5
            morceaux.append(petale(tete, (math.cos(a), math.sin(a), 0.7), 0.04, 0.045, 0.012,
                                   (1.0, 0.78, 0.03), 0.15))
        morceaux.append(boule(tete + [0, 0, 0.008], (0.01, 0.01, 0.008), (0.6, 0.5, 0.05)))
    else:  # trèfle : une boule rose de petits tubes
        morceaux.append(boule(tete + [0, 0, 0.02], (0.032, 0.032, 0.038), (0.85, 0.42, 0.62), 2))
    return joindre(*morceaux)


def construire_fleurs(monde, col, rng):
    mat = materiaux.couleur_par_sommet("Fleurs", 0.5, 0.35, 0.05)
    types = (("marguerite", 0.35, (0.4, 0.75)), ("coquelicot", 0.2, (0.5, 0.95)),
             ("bleuet", 0.15, (0.35, 0.7)), ("bouton_or", 0.2, (0.25, 0.5)), ("trefle", 0.1, (0.12, 0.22)))
    zone = (monde.x0 - 14, monde.x1 + 14, monde.y0 - 12, monde.y1 + 14)
    for type_fleur, part, (h0, h1) in types:
        # Les fleurs poussent en massifs : on tire des centres puis des fleurs autour
        centres = monde.points(rng, int(28 * part / 0.2), lambda c: (c["herbe"] > 0.35) & (c["plateau"] > 0.9), zone)
        if len(centres) == 0:
            continue
        n = int(900 * part)
        xy = centres[rng.integers(0, len(centres), n)] + rng.normal(0, 0.55, (n, 2))
        champs = monde.champs(xy[:, 0], xy[:, 1])
        xy = xy[(champs["plateau"] > 0.7) & (champs["mare"] > 1.15)]
        if len(xy) == 0:
            continue
        modeles = [_fleur(type_fleur, rng) for _ in range(3)]
        for k, modele in enumerate(modeles):
            part_xy = xy[k::3]
            m = len(part_xy)
            if m == 0:
                continue
            h = rng.uniform(h0, h1, m)
            placer_modeles(f"Fleurs_{type_fleur}_{k + 1}", modele, monde.poser(part_xy, -0.01),
                           np.column_stack([h, h, h]),
                           rotations(rng.uniform(0, 6.3, m), rng.normal(0, 0.08, m), rng.normal(0, 0.08, m)),
                           rng.uniform(0.85, 1.1, (m, 3)), mat, col)


# ---------- Champignons ----------


def _champignon(type_champignon, rng):
    if type_champignon == "amanite":
        blanc, rouge = (0.9, 0.87, 0.78), (0.78, 0.06, 0.03)
        pied = tour([(0.03, 0), (0.024, 0.06), (0.02, 0.16), (0.019, 0.2)], [blanc] * 4)
        jupe = tour([(0.02, 0.16), (0.036, 0.15), (0.038, 0.145)], [blanc] * 3)
        chapeau = tour([(0.02, 0.2), (0.105, 0.205), (0.115, 0.215), (0.1, 0.25), (0.065, 0.278),
                        (0.03, 0.29), (0.0, 0.293)], [blanc, blanc, rouge, rouge, rouge, rouge, rouge], 24)
        morceaux = [pied, jupe, chapeau]
        for _ in range(int(rng.integers(9, 15))):
            a = rng.uniform(0, 2 * np.pi)
            r = rng.uniform(0.0, 0.085)
            z = 0.293 - 0.6 * (r / 0.115) ** 2 * 0.08
            morceaux.append(boule((r * math.cos(a), r * math.sin(a), z), (0.01, 0.01, 0.005), blanc))
        return joindre(*morceaux)
    if type_champignon == "cepe":
        beige, brun = (0.72, 0.62, 0.45), (0.33, 0.18, 0.07)
        pied = tour([(0.04, 0), (0.055, 0.05), (0.045, 0.11), (0.032, 0.16)], [beige] * 4)
        chapeau = tour([(0.03, 0.155), (0.12, 0.16), (0.13, 0.18), (0.11, 0.215), (0.06, 0.235), (0, 0.24)],
                       [(0.75, 0.68, 0.35), (0.75, 0.68, 0.35), brun, brun, brun, brun], 24)
        return joindre(pied, chapeau)
    # Petits champignons fins (mycènes) en bouquet
    morceaux = []
    for _ in range(5):
        x, y = rng.normal(0, 0.03, 2)
        h = rng.uniform(0.07, 0.14)
        pied = tour([(0.004, 0), (0.003, h)], [(0.7, 0.62, 0.5)] * 2, 8)
        chapeau = tour([(0.003, h), (0.022, h - 0.004), (0.012, h + 0.012), (0, h + 0.016)],
                       [(0.45, 0.32, 0.2)] * 4, 12)
        s, t, c = joindre(pied, chapeau)
        morceaux.append((s + [x, y, 0], t, c))
    return joindre(*morceaux)


def construire_champignons(monde, col, rng, pres_de):
    """Des champignons en groupes, près des arbres, du tronc couché et au bord du plateau."""
    mat = materiaux.couleur_par_sommet("Champignons", 0.5, 0.15, 0.1)
    centres = list(pres_de)
    bord = monde.points(rng, 6, lambda c: (c["plateau"] > MARGE_PLATE * 0.7) & (c["plateau"] < MARGE_PLATE + 1.2)
                        & (c["mare"] > 1.3), (monde.x0 - 3, monde.x1 + 3, monde.y0 - 3, monde.y1 + 3))
    centres += [tuple(p) for p in bord]
    for type_champignon, nombre in (("amanite", 14), ("cepe", 12), ("mycene", 16)):
        modeles = [_champignon(type_champignon, rng) for _ in range(2)]
        positions = []
        for _ in range(nombre):
            cx, cy = centres[int(rng.integers(0, len(centres)))]
            positions.append((cx + rng.normal(0, 0.45), cy + rng.normal(0, 0.45)))
        xy = np.array(positions)
        champs = monde.champs(xy[:, 0], xy[:, 1])
        xy = xy[(champs["diorama"] > 0.2) & (champs["mare"] > 1.2) & (champs["plateau"] > 0.25)]
        for k, modele in enumerate(modeles):
            part = xy[k::2]
            m = len(part)
            if m == 0:
                continue
            taille = rng.uniform(0.7, 1.6, m)
            placer_modeles(f"Champignons_{type_champignon}_{k + 1}", modele, monde.poser(part, -0.005),
                           np.column_stack([taille] * 3),
                           rotations(rng.uniform(0, 6.3, m), rng.normal(0, 0.12, m), rng.normal(0, 0.12, m)),
                           rng.uniform(0.9, 1.08, (m, 3)), mat, col)


# ---------- Arbres, souche couchée, rochers, fougères ----------


def _tronc(hauteur, rayon, graine):
    sommets, triangles = gabarit(lambda bm: bmesh.ops.create_cone(
        bm, cap_ends=True, segments=36, radius1=1.0, radius2=0.55, depth=1.0))
    sommets = sommets.copy()
    sommets[:, 2] += 0.5  # de 0 à 1
    # Le pied du tronc s'évase vers les racines
    evase = 1.0 + 0.6 * np.exp(-sommets[:, 2] * 9.0)
    sommets[:, :2] *= evase[:, None]
    sommets = deformer(sommets - [0, 0, 0.5], graine, 0.25) + [0, 0, 0.5]
    return sommets * np.array([rayon, rayon, hauteur]), triangles


def _feuillage(rng, centre, rayon, graine):
    s, t = gabarit_sphere(3)
    s = deformer(s, graine, 0.7) * rayon * np.array([1.0, 1.0, 0.75]) + centre
    normales = (s - centre) / np.maximum(np.linalg.norm(s - centre, axis=1, keepdims=True), 1e-9)
    # Le dessus, au soleil, est plus clair que le dessous
    clair = np.clip(0.55 + 0.45 * normales[:, 2], 0, 1)[:, None]
    base = np.asarray(FEUILLES_VERTES[int(rng.integers(0, 3))]) * rng.uniform(0.75, 1.0)
    couleurs = base * (0.45 + 0.75 * clair) * rng.uniform(0.9, 1.1, (len(s), 1))
    return s, t, np.clip(couleurs, 0, 1)


def _arbre(monde, rng, x, y, hauteur, rayon, numero, mat_ecorce, mat_feuillage, col, racines=True):
    sommets, triangles = _tronc(hauteur, rayon, graine_de(f"arbre{numero}"))
    me = maillage(f"Tronc_{numero}", sommets, triangles)
    me.materials.append(mat_ecorce)
    tronc = objet(PREFIXE + f"Tronc_{numero}", me, col)
    tronc.location = (x, y, float(monde.hauteur(x, y)) - 0.2)
    tronc.rotation_euler.z = rng.uniform(0, 6.3)

    # Le feuillage : plusieurs boules bosselées autour du haut du tronc
    morceaux = []
    for k in range(int(rng.integers(5, 8))):
        a = rng.uniform(0, 2 * np.pi)
        r = rayon * rng.uniform(1.5, 4.5)
        z = hauteur * rng.uniform(0.72, 1.02)
        morceaux.append(_feuillage(rng, np.array([r * math.cos(a), r * math.sin(a), z]),
                                   hauteur * rng.uniform(0.18, 0.3), graine_de(f"f{numero}{k}")))
        # Une branche du tronc jusqu'à la boule
        points = np.array([[0, 0, hauteur * 0.6], [r * 0.5 * math.cos(a), r * 0.5 * math.sin(a), z * 0.85],
                           [r * math.cos(a), r * math.sin(a), z]])
        morceaux.append(tige(points, rayon * 0.28, rayon * 0.1, (0.18, 0.13, 0.09), 8))
    s, t, c = joindre(*morceaux)
    me = maillage(f"Feuillage_{numero}", s, t)
    ajouter_couleurs(me, c)
    me.materials.append(mat_feuillage)
    feuillage = objet(PREFIXE + f"Feuillage_{numero}", me, col)
    feuillage.location = tronc.location

    if racines:
        for k, angle in enumerate(np.linspace(0, 2 * np.pi, 7, endpoint=False) + rng.normal(0, 0.2, 7)):
            _racine(monde, rng, x, y, rayon, float(angle), f"{numero}_{k}", mat_ecorce, col)


def _racine(monde, rng, x, y, rayon_tronc, angle, nom, mat, col):
    """Une racine qui rampe sur le sol et contourne le diorama."""
    rayon_depart = rayon_tronc * rng.uniform(0.22, 0.36)
    points = []
    pas = 0.08
    px, py = x + rayon_tronc * 1.2 * math.cos(angle), y + rayon_tronc * 1.2 * math.sin(angle)
    longueur_max = rayon_tronc * rng.uniform(2.5, 4.5)
    parcouru = 0.0
    while parcouru < longueur_max:
        rayon = rayon_depart * (1 - parcouru / longueur_max) ** 0.8 + 0.015
        points.append((px, py, float(monde.hauteur(px, py)) + rayon * 0.2, rayon))
        essais = angle + np.array([-0.35, -0.15, 0.0, 0.15, 0.35])
        nx, ny = px + pas * np.cos(essais), py + pas * np.sin(essais)
        loin = monde.distance_diorama(nx, ny) + rng.normal(0, 0.02, 5)
        meilleur = int(np.argmax(loin))
        if loin[meilleur] < rayon * 1.5:
            break  # le diorama barre la route : la racine plonge sous terre
        angle = float(essais[meilleur])
        px, py = float(nx[meilleur]), float(ny[meilleur])
        parcouru += pas
    if len(points) < 4:
        return
    courbe = bpy.data.curves.new(PREFIXE + f"Racine_{nom}", "CURVE")
    courbe.dimensions = "3D"
    courbe.bevel_depth = 1.0
    courbe.bevel_resolution = 4
    courbe.use_fill_caps = True
    spline = courbe.splines.new("NURBS")
    spline.points.add(len(points) - 1)
    for point, (px, py, z, rayon) in zip(spline.points, points):
        point.co = (px, py, z, 1.0)
        point.radius = rayon
    spline.use_endpoint_u = True
    spline.order_u = 4
    courbe.materials.append(mat)
    objet(PREFIXE + f"Racine_{nom}", courbe, col)


def construire_arbres(monde, dispo, col, rng):
    """Un grand arbre au coin du plateau et d'autres dans la prairie. Renvoie leurs positions."""
    mat_ecorce = materiaux.ecorce()
    mat_feuillage = materiaux.couleur_par_sommet("Feuillage", 0.7, 0.4, 0.15, brume=True)
    soleil = np.array([math.sin(math.radians(materiaux.SOLEIL_AZIMUT)),
                       -math.cos(math.radians(materiaux.SOLEIL_AZIMUT))])
    centre = np.array([(monde.x0 + monde.x1) / 2, (monde.y0 + monde.y1) / 2])
    places = []

    # Le grand arbre, au fond à droite : son ombre part loin du plateau
    x, y = monde.x1 + MARGE_PLATE + 0.6, monde.y1 + MARGE_PLATE + 0.4
    _arbre(monde, rng, x, y, 16.0, 0.95, 1, mat_ecorce, mat_feuillage, col)
    places.append((x, y))

    tan_soleil = math.tan(math.radians(materiaux.SOLEIL_ELEVATION))

    def ombre_sur_plateau(p, hauteur, rayon):
        """L'ombre du feuillage (entre mi-hauteur et le sommet) tombe-t-elle sur le plateau ?"""
        for k in np.linspace(0.4, 1.05, 14):
            q = p - soleil * (k * hauteur / tan_soleil)
            if monde.distance_plateau(q[0], q[1]) < rayon + 1.0:
                return True
        return False

    essais = 0
    while len(places) < 7 and essais < 600:
        essais += 1
        a = rng.uniform(0, 2 * np.pi)
        direction = np.array([math.cos(a), math.sin(a)])
        distance = rng.uniform(5.0, 16.0)
        demi = np.array([(monde.x1 - monde.x0) / 2, (monde.y1 - monde.y0) / 2])
        p = centre + direction * (np.abs(demi @ np.abs(direction)) + distance)
        champs = monde.champs(np.array([p[0]]), np.array([p[1]]))
        if champs["mare"][0] < 1.6 or champs["plateau"][0] < 3.5:
            continue
        if min(math.dist(p, q) for q in places) < 5.0:
            continue
        hauteur, rayon = rng.uniform(11.0, 17.0), rng.uniform(0.5, 0.85)
        if ombre_sur_plateau(p, hauteur, rayon * 4.5 + hauteur * 0.3):
            continue  # cet arbre ferait de l'ombre sur la fourmilière
        _arbre(monde, rng, float(p[0]), float(p[1]), hauteur, rayon,
               len(places) + 1, mat_ecorce, mat_feuillage, col)
        places.append((float(p[0]), float(p[1])))
    return places


def construire_souche(monde, col, rng):
    """Un vieux tronc couché et moussu au bord de la prairie. Renvoie sa position."""
    x, y = monde.x0 - MARGE_PLATE - 1.0, monde.y0 - 0.6
    longueur, rayon = 3.4, 0.32
    t = np.linspace(-0.5, 0.5, 30)
    chemin = np.column_stack([t * longueur, 0.05 * np.sin(t * 5.0)])
    s, tri = tube_le_long(chemin, rayon, rayon * 0.8, 28, ferme=True)
    s = deformer(s / rayon, graine_de("souche"), 0.2) * rayon
    me = maillage("Tronc_couche", s, tri)
    me.materials.append(materiaux.ecorce())
    souche = objet(PREFIXE + "Tronc_couche", me, col)
    souche.location = (x, y, float(monde.hauteur(x, y)) - 0.05)
    souche.rotation_euler.z = math.radians(68)
    return x, y


def construire_rochers(monde, col, rng):
    mat = materiaux.roche()
    zone = (monde.x0 - 10, monde.x1 + 10, monde.y0 - 9, monde.y1 + 10)
    candidats = monde.points(rng, 300, lambda c: (c["plateau"] > MARGE_PLATE + 0.3) & (c["mare"] > 1.4), zone)
    places = []
    for numero in range(9):
        if len(candidats) == 0:
            break
        if places:
            ecart = np.min(np.hypot(*(candidats[:, None, :] - np.array(places)[None]).transpose(2, 0, 1)), axis=1)
            choix = int(np.argmax(ecart + rng.uniform(0, 1.5, len(candidats))))
        else:
            choix = int(rng.integers(0, len(candidats)))
        x, y = candidats[choix]
        places.append((x, y))
        distance = float(monde.distance_plateau(x, y))
        rayon = float(np.clip(0.25 + distance * 0.09, 0.25, 1.1)) * rng.uniform(0.6, 1.0)
        sommets, triangles = gabarit_sphere(4)
        sommets = deformer(sommets, graine_de(f"roche{numero}"), 0.55)
        sommets *= np.array([rayon, rayon * rng.uniform(0.6, 0.9), rayon * rng.uniform(0.45, 0.7)])
        me = maillage(f"Rocher_{numero + 1}", sommets, triangles)
        me.materials.append(mat)
        rocher = objet(PREFIXE + f"Rocher_{numero + 1}", me, col)
        rocher.location = (x, y, float(monde.hauteur(x, y)) - rayon * 0.15)
        rocher.rotation_euler.z = rng.uniform(0, 2 * np.pi)
    return places


def _fougere(rng):
    """Une touffe de frondes : chaque fronde porte des folioles de plus en plus petites."""
    sommets, triangles = [], []

    def quad(a, b, c, d):
        k = len(sommets)
        sommets.extend([a, b, c, d])
        triangles.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)])

    nombre = int(rng.integers(7, 12))
    for f in range(nombre):
        azimut = 2 * np.pi * f / nombre + rng.normal(0, 0.15)
        longueur = rng.uniform(0.35, 0.65)
        elevation = rng.uniform(0.9, 1.25)
        stations = 18
        s = np.linspace(0, 1, stations)
        angle = elevation - s * rng.uniform(1.4, 2.0)
        pas = longueur / stations
        r = np.cumsum(pas * np.cos(angle))
        z = np.cumsum(pas * np.sin(angle)) + 0.02
        direction = np.array([np.cos(azimut), np.sin(azimut), 0.0])
        cote = np.array([-np.sin(azimut), np.cos(azimut), 0.0])
        centre = [direction * r[i] + np.array([0, 0, z[i]]) for i in range(stations)]
        for i in range(stations - 1):
            a, b = centre[i], centre[i + 1]
            quad(a - cote * 0.003, b - cote * 0.002, b + cote * 0.002, a + cote * 0.003)
            taille = 0.3 * longueur * (np.sin(np.pi * min(1, s[i] * 1.15)) * 0.85 + 0.15) * (1 - 0.5 * s[i])
            for signe in (-1, 1):
                pointe = a + cote * signe * taille + direction * taille * 0.35 - np.array([0, 0, taille * 0.25])
                largeur = direction * taille * 0.16
                quad(a - largeur, (a + pointe) / 2 - largeur * 0.8, pointe, (a + pointe) / 2 + largeur)
    return np.array(sommets), np.array(triangles)


def construire_fougeres(monde, col, rng, pres_de):
    mat = materiaux.couleur_par_sommet("Fougere", 0.55, 0.4, 0.0)
    places = []
    for cx, cy in pres_de:
        for _ in range(3):
            places.append((cx + rng.normal(0, 1.3), cy + rng.normal(0, 1.3)))
    xy = np.array(places)
    champs = monde.champs(xy[:, 0], xy[:, 1])
    xy = xy[(champs["plateau"] > MARGE_PLATE * 0.8) & (champs["mare"] > 1.3)]
    for numero, (x, y) in enumerate(xy):
        sommets, triangles = _fougere(rng)
        couleurs = np.repeat(couleurs_aleatoires(rng, FEUILLES_VERTES, 1, 0.1), len(sommets), axis=0)
        couleurs *= rng.uniform(0.85, 1.15, (len(sommets), 1))
        me = maillage(f"Fougere_{numero + 1}", sommets, triangles)
        ajouter_couleurs(me, np.clip(couleurs, 0, 1))
        me.materials.append(mat)
        fougere = objet(PREFIXE + f"Fougere_{numero + 1}", me, col)
        fougere.location = (x, y, float(monde.hauteur(x, y)))
        fougere.rotation_euler.z = rng.uniform(0, 2 * np.pi)
        fougere.scale = (rng.uniform(1.6, 2.6),) * 3


# ---------- La mare ----------


def construire_mare(monde, col, rng):
    """Roseaux, massettes et nénuphars autour et sur l'eau."""
    mx, my, rx, ry, _ = monde.mare
    mat = materiaux.couleur_par_sommet("Bord_de_mare", 0.55, 0.35, 0.0)
    morceaux = []
    # Roseaux sur la rive
    for _ in range(170):
        a = rng.uniform(0, 2 * np.pi)
        u = rng.uniform(0.92, 1.18)
        x, y = mx + u * rx * math.cos(a), my + u * ry * math.sin(a)
        z = float(monde.hauteur(x, y)) - 0.02
        h = rng.uniform(0.6, 1.5)
        penche = rng.normal(0, 0.12, 2)
        t = np.linspace(0, 1, 6)
        points = np.column_stack([x + penche[0] * h * t ** 2, y + penche[1] * h * t ** 2, z + h * t])
        vert = np.array(VERTS_HERBE[int(rng.integers(0, 4))]) * rng.uniform(0.9, 1.2)
        morceaux.append(tige(points, 0.009, 0.002, vert, 5))
        if rng.random() < 0.25:  # une massette brune au bout
            haut = points[-1] - [0, 0, 0.12 * h]
            morceaux.append(tige([haut, haut + [0, 0, 0.12]], 0.018, 0.017, (0.25, 0.14, 0.06), 8))
    s, t, c = joindre(*morceaux)
    me = maillage("Roseaux", s, t)
    ajouter_couleurs(me, np.clip(c, 0, 1))
    me.materials.append(mat)
    objet(PREFIXE + "Roseaux", me, col)

    # Nénuphars : des feuilles rondes échancrées posées sur l'eau
    morceaux = []
    for _ in range(26):
        a, u = rng.uniform(0, 2 * np.pi), math.sqrt(rng.uniform(0.0, 0.7))
        x, y = mx + u * rx * math.cos(a), my + u * ry * math.sin(a)
        r = rng.uniform(0.12, 0.3)
        angles = np.linspace(0.35, 2 * np.pi - 0.05, 24)
        tourne = rng.uniform(0, 2 * np.pi)
        bord = np.column_stack([x + r * np.cos(angles + tourne), y + r * np.sin(angles + tourne),
                                np.full(24, monde.niveau_eau + 0.004)])
        sommets = np.vstack([[x, y, monde.niveau_eau + 0.006], bord])
        triangles = np.array([(0, i, i + 1) for i in range(1, 24)])
        vert = np.array([0.08, 0.2, 0.04]) * rng.uniform(0.8, 1.25)
        morceaux.append((sommets, triangles, vert))
        if rng.random() < 0.3:  # une fleur de nénuphar
            for k in range(8):
                b = 2 * np.pi * k / 8
                morceaux.append(petale((x, y, monde.niveau_eau + 0.01), (math.cos(b), math.sin(b), 0.8),
                                       0.07, 0.035, 0.012, (0.95, 0.72, 0.8), 0.3))
    s, t, c = joindre(*morceaux)
    me = maillage("Nenuphars", s, t)
    ajouter_couleurs(me, np.clip(c, 0, 1))
    me.materials.append(mat)
    objet(PREFIXE + "Nenuphars", me, col)


# ---------- Au loin : la forêt sur les collines ----------


def _sapin(rng):
    tronc = tige([[0, 0, -0.5], [0, 0, 0.35]], 0.035, 0.025, (0.16, 0.1, 0.06), 6)
    etages = []
    nombre = int(rng.integers(4, 7))
    for k in range(nombre):
        z = 0.12 + 0.8 * k / nombre
        r = 0.38 * (1 - k / nombre) ** 0.9 + 0.05
        etages.append(tour([(r, z), (r * 0.6, z + 0.07), (0.0, z + 0.3)],
                           [(0.02, 0.05, 0.025), (0.035, 0.08, 0.035), (0.05, 0.1, 0.045)], 9))
    return joindre(tronc, *etages)


def _feuillu(rng):
    tronc = tige([[0, 0, -0.3], [0, 0, 0.5]], 0.04, 0.03, (0.18, 0.13, 0.09), 6)
    s, t = gabarit_sphere(2)
    s = deformer(s, int(rng.integers(0, 10_000)), 0.6) * [0.42, 0.42, 0.36] + [0, 0, 0.68]
    clair = np.clip(0.5 + 0.5 * (s[:, 2] - 0.68) / 0.36, 0, 1)[:, None]
    couleurs = np.array([0.05, 0.1, 0.03]) * (0.7 + 0.7 * clair)
    return joindre(tronc, (s, t, couleurs))


def construire_foret_lointaine(monde, col, rng):
    """Des bois de sapins et de feuillus sur les collines, noyés dans la brume."""
    mat = materiaux.couleur_par_sommet("Foret_lointaine", 0.85, 0.0, 0.0, brume=True)
    centre = np.array([(monde.x0 + monde.x1) / 2, (monde.y0 + monde.y1) / 2])
    n = 1400
    angle = rng.uniform(0, 2 * np.pi, n)
    distance = rng.uniform(26.0, 68.0, n)
    xy = centre + np.column_stack([np.cos(angle), np.sin(angle)]) * distance[:, None]
    # La forêt pousse en bois, avec des clairières entre eux
    garder = monde.bruit.fbm(xy[:, 0] * 0.05, xy[:, 1] * 0.05, 1.0, 3) > -0.05
    xy = xy[garder]
    for k, modele in enumerate([_sapin(rng) for _ in range(3)] + [_feuillu(rng) for _ in range(2)]):
        part = xy[k::5]
        m = len(part)
        if m == 0:
            continue
        h = rng.uniform(8.0, 18.0, m) * (1.0 if k < 3 else 0.8)
        largeur = h * (0.7 if k < 3 else 1.1)
        placer_modeles(f"Foret_lointaine_{k + 1}", modele, monde.poser(part),
                       np.column_stack([largeur, largeur, h]), rotations(rng.uniform(0, 6.3, m)),
                       rng.uniform(0.6, 1.15, (m, 3)), mat, col)


# ---------- Des papillons ----------


def construire_papillons(monde, col, rng, nombre_images):
    """Quelques papillons qui volettent au-dessus de la prairie et du plateau."""
    from rendu_3d.outils_blender import courbe

    couleurs = [(1.0, 0.45, 0.05), (0.2, 0.45, 1.0), (0.97, 0.95, 0.85), (1.0, 0.85, 0.1)]
    centre = np.array([(monde.x0 + monde.x1) / 2, (monde.y0 + monde.y1) / 2])
    demi = np.array([(monde.x1 - monde.x0) / 2 + 2.5, (monde.y1 - monde.y0) / 2 + 2.5])
    for numero, couleur in enumerate(couleurs):
        mat = materiaux.uni(f"Papillon_{numero + 1}", couleur, 0.5, 0.15)
        aile = np.array([(0, 0, 0), (0.04, 0.11, 0), (0.1, 0.1, 0), (0.09, 0.02, 0), (-0.02, 0.09, 0),
                         (-0.07, 0.07, 0)])
        tri = np.array([(0, 1, 2), (0, 2, 3), (0, 4, 1), (0, 5, 4)])
        corps = bpy.data.objects.new(PREFIXE + f"Papillon_{numero + 1}", None)
        col.objects.link(corps)
        corps.empty_display_size = 0.05
        for cote, nom in ((1, "gauche"), (-1, "droite")):
            me = maillage(f"Aile_{numero + 1}_{nom}", aile * [1, cote, 1], tri, lisse=False)
            me.materials.append(mat)
            obj = objet(PREFIXE + f"Aile_{numero + 1}_{nom}", me, col)
            obj.parent = corps
            # Les ailes battent : une courbe qui se répète à l'infini
            fc = courbe(obj, "rotation_euler", 0, [1, 4, 7], [cote * 1.1, -cote * 0.3, cote * 1.1])
            fc.modifiers.new("CYCLES")
        me = maillage(f"Corps_papillon_{numero + 1}", *gabarit_sphere(1))
        me.transform(Matrix.Diagonal((0.06, 0.008, 0.008, 1.0)))
        me.materials.append(materiaux.uni("Corps_papillon", (0.03, 0.025, 0.02), 0.6))
        objet(PREFIXE + f"Corps_papillon_{numero + 1}", me, col).parent = corps

        # Un vol au hasard : un point toutes les 2 secondes, lissé par Blender
        etapes = max(2, nombre_images // 48 + 2)
        images = np.linspace(1, max(nombre_images, 2), etapes)
        points = centre + rng.uniform(-1, 1, (etapes, 2)) * demi
        hauteurs = rng.uniform(0.35, 1.4, etapes)
        cap = np.unwrap(np.arctan2(np.gradient(points[:, 1]), np.gradient(points[:, 0])))
        for index, valeurs in enumerate((points[:, 0], points[:, 1],
                                         monde.hauteur(points[:, 0], points[:, 1]) + hauteurs)):
            courbe(corps, "location", index, images, valeurs)
        courbe(corps, "rotation_euler", 2, images, cap)


# ---------- Tout le monde ----------


def construire_monde(monde, dispo, col, rng, nombre_images):
    """La prairie entière, rangée dans la collection col."""
    sol = construire_sol(monde, col)
    gabarits = collection(PREFIXE + "Gabarits (cachés)", col)
    gabarits.hide_render = True
    gabarits.hide_viewport = True
    construire_prairie(sol, rng, gabarits)
    arbres = construire_arbres(monde, dispo, col, rng)
    souche = construire_souche(monde, col, rng)
    rochers = construire_rochers(monde, col, rng)
    construire_fleurs(monde, col, rng)
    construire_champignons(monde, col, rng, arbres + [souche] + rochers[:3])
    construire_fougeres(monde, col, rng, arbres + rochers[:4] + [souche])
    construire_mare(monde, col, rng)
    construire_foret_lointaine(monde, col, rng)
    construire_papillons(monde, col, rng, nombre_images)
