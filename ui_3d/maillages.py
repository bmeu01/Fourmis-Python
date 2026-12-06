"""Des maillages calculés avec numpy, transformés en objets Panda3D.

Les formes reprennent celles du rendu Blender (rendu_3d/nature.py et outils_blender.py) :
sphère géodésique bosselée pour les rochers, objets de révolution pour les champignons,
« joindre » pour coller plusieurs morceaux. Un modèle est un triplet
(sommets (n, 3), triangles (m, 3), couleurs (n, 3)) ; les couleurs sont linéaires,
comme dans Blender, car le rendu PBR les convertit lui-même pour l'écran.
"""

import math

import numpy as np
from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexArrayFormat, GeomVertexData, GeomVertexFormat,
                          InternalName, Material, NodePath)

_FORMAT = None


def format_sommets():
    """Position, normale et couleur en nombres à virgule de 32 bits, à la suite."""
    global _FORMAT
    if _FORMAT is None:
        tableau = GeomVertexArrayFormat()
        tableau.addColumn(InternalName.getVertex(), 3, Geom.NTFloat32, Geom.CPoint)
        tableau.addColumn(InternalName.getNormal(), 3, Geom.NTFloat32, Geom.CNormal)
        tableau.addColumn(InternalName.getColor(), 4, Geom.NTFloat32, Geom.CColor)
        _FORMAT = GeomVertexFormat.registerFormat(GeomVertexFormat(tableau))
    return _FORMAT


def normales_lisses(sommets, triangles):
    """La normale de chaque sommet : la moyenne des faces qui le touchent."""
    a, b, c = (sommets[triangles[:, k]] for k in range(3))
    faces = np.cross(b - a, c - a)
    normales = np.zeros_like(sommets)
    for k in range(3):
        np.add.at(normales, triangles[:, k], faces)
    longueur = np.linalg.norm(normales, axis=1, keepdims=True)
    return normales / np.maximum(longueur, 1e-12)


def noeud(modele, nom="maillage", normales=None, alpha=1.0):
    """Un objet Panda3D à partir de (sommets, triangles, couleurs)."""
    sommets, triangles, couleurs = modele
    sommets = np.asarray(sommets, dtype=np.float64).reshape(-1, 3)
    triangles = np.asarray(triangles, dtype=np.int64).reshape(-1, 3)
    if len(sommets) == 0 or len(triangles) == 0:
        return NodePath(nom)
    couleurs = np.asarray(couleurs, dtype=np.float64)
    if couleurs.ndim == 1:
        couleurs = np.tile(couleurs[:3], (len(sommets), 1))
    if normales is None:
        normales = normales_lisses(sommets, triangles)
    donnees = np.empty((len(sommets), 10), dtype=np.float32)
    donnees[:, 0:3] = sommets
    donnees[:, 3:6] = normales
    donnees[:, 6:9] = couleurs[:, :3]
    donnees[:, 9] = couleurs[:, 3] if couleurs.shape[1] > 3 else alpha

    vdata = GeomVertexData(nom, format_sommets(), Geom.UHStatic)
    vdata.uncleanSetNumRows(len(sommets))
    memoryview(vdata.modifyArray(0)).cast("B")[:] = donnees.tobytes()
    prim = GeomTriangles(Geom.UHStatic)
    prim.setIndexType(Geom.NTUint32)
    indices = prim.modifyVertices()
    indices.uncleanSetNumRows(len(triangles) * 3)
    memoryview(indices).cast("B")[:] = triangles.astype(np.uint32).tobytes()
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    gnode = GeomNode(nom)
    gnode.addGeom(geom)
    return NodePath(gnode)


def materiau(rugosite=0.8, metal=0.0, emission=None):
    m = Material()
    m.setBaseColor((1, 1, 1, 1))
    m.setRoughness(rugosite)
    m.setMetallic(metal)
    if emission is not None:
        m.setEmission((*emission[:3], 1))
    return m


# ---------- Les formes (comme dans rendu_3d) ----------

_ICOSPHERES = {}


def icosphere(subdivisions=2):
    """Une sphère géodésique de rayon 1 : (sommets, triangles)."""
    if subdivisions in _ICOSPHERES:
        return _ICOSPHERES[subdivisions]
    t = (1 + math.sqrt(5)) / 2
    sommets = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
               (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    sommets = [np.array(p, dtype=float) / np.linalg.norm(p) for p in sommets]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
             (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
             (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(subdivisions):
        milieux = {}

        def milieu(i, j):
            cle = (min(i, j), max(i, j))
            if cle not in milieux:
                p = sommets[i] + sommets[j]
                sommets.append(p / np.linalg.norm(p))
                milieux[cle] = len(sommets) - 1
            return milieux[cle]

        nouvelles = []
        for a, b, c in faces:
            ab, bc, ca = milieu(a, b), milieu(b, c), milieu(c, a)
            nouvelles += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = nouvelles
    resultat = (np.array(sommets), np.array(faces))
    _ICOSPHERES[subdivisions] = resultat
    return resultat


def boule(centre, rayons, couleur, subdivisions=1):
    s, t = icosphere(subdivisions)
    return s * np.asarray(rayons) + np.asarray(centre), t, np.asarray(couleur, dtype=float)


def triangles_de_quads(quads):
    quads = np.asarray(quads, dtype=np.int64).reshape(-1, 4)
    return np.vstack([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])


def pave():
    """Un cube de côté 2 centré sur l'origine, 4 sommets par face pour garder des arêtes nettes."""
    sommets, quads = [], []
    for axe in range(3):
        for signe in (-1.0, 1.0):
            u, v = (axe + 1) % 3, (axe + 2) % 3  # ordre circulaire : la face regarde vers l'extérieur
            if signe < 0:
                u, v = v, u
            debut = len(sommets)
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = [0.0, 0.0, 0.0]
                p[axe], p[u], p[v] = signe, a, b
                sommets.append(p)
            quads.append((debut, debut + 1, debut + 2, debut + 3))
    return np.array(sommets), triangles_de_quads(quads)


def tour(profil, couleurs, segments=18):
    """Un objet de révolution : profil = [(rayon, hauteur), ...] de bas en haut."""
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


def tube(points, rayons, couleurs, segments=10):
    """Un tube le long d'une ligne de points (n, 3) ; rayons et couleurs par point."""
    points = np.asarray(points, dtype=float)
    n = len(points)
    rayons = np.broadcast_to(np.asarray(rayons, dtype=float), (n,))
    tangentes = np.gradient(points, axis=0)
    tangentes /= np.maximum(np.linalg.norm(tangentes, axis=1, keepdims=True), 1e-9)
    haut = np.array([0.0, 0.0, 1.0])
    cote = np.cross(tangentes, haut)
    petit = np.linalg.norm(cote, axis=1) < 1e-6
    cote[petit] = np.cross(tangentes[petit], [1.0, 0.0, 0.0])
    cote /= np.linalg.norm(cote, axis=1, keepdims=True)
    dessus = np.cross(cote, tangentes)
    angles = np.linspace(0, 2 * np.pi, segments, endpoint=False)
    anneau = (np.cos(angles)[None, :, None] * cote[:, None, :] + np.sin(angles)[None, :, None] * dessus[:, None, :])
    sommets = points[:, None, :] + anneau * rayons[:, None, None]
    quads = [(i * segments + k, (i + 1) * segments + k, (i + 1) * segments + (k + 1) % segments,
              i * segments + (k + 1) % segments) for i in range(n - 1) for k in range(segments)]
    c = np.asarray(couleurs, dtype=float)
    c = np.repeat(c, segments, axis=0) if c.ndim == 2 else np.tile(c, (n * segments, 1))
    return sommets.reshape(-1, 3), triangles_de_quads(quads), c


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
    if not sommets:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64), np.zeros((0, 3))
    return np.vstack(sommets), np.vstack(triangles), np.vstack(couleurs)


def deformer(sommets, graine, force):
    """Bosselle une forme presque ronde (rochers)."""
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


def rotations(rz, ry=None, rx=None):
    """Matrices de rotation (n, 3, 3) : d'abord autour de x, puis y, puis z."""
    rz = np.asarray(rz, dtype=float)
    n = len(rz)
    ry = np.zeros(n) if ry is None else np.asarray(ry, dtype=float)
    rx = np.zeros(n) if rx is None else np.asarray(rx, dtype=float)
    cz, sz, cy, sy, cx, sx = np.cos(rz), np.sin(rz), np.cos(ry), np.sin(ry), np.cos(rx), np.sin(rx)
    m = np.empty((n, 3, 3))
    m[:, 0, 0] = cz * cy
    m[:, 0, 1] = cz * sy * sx - sz * cx
    m[:, 0, 2] = cz * sy * cx + sz * sx
    m[:, 1, 0] = sz * cy
    m[:, 1, 1] = sz * sy * sx + cz * cx
    m[:, 1, 2] = sz * sy * cx - cz * sx
    m[:, 2, 0] = -sy
    m[:, 2, 1] = cy * sx
    m[:, 2, 2] = cy * cx
    return m


def copies(modele, positions, echelles, matrices, teintes=None):
    """Plusieurs copies d'un modèle, chacune placée, tournée, agrandie et teintée, en un seul maillage."""
    s, t, c = modele
    s, t = np.asarray(s, dtype=float), np.asarray(t, dtype=np.int64)
    c = np.asarray(c, dtype=float)
    if c.ndim == 1:
        c = np.tile(c, (len(s), 1))
    n = len(positions)
    if n == 0:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64), np.zeros((0, 3))
    echelles = np.asarray(echelles, dtype=float).reshape(n, -1)
    if echelles.shape[1] == 1:
        echelles = np.repeat(echelles, 3, axis=1)
    sommets = np.einsum("nij,nvj->nvi", matrices, s[None, :, :] * echelles[:, None, :]) + np.asarray(positions)[:, None, :]
    triangles = t[None, :, :] + (np.arange(n) * len(s))[:, None, None]
    couleurs = np.repeat(c[None, :, :], n, axis=0)
    if teintes is not None:
        couleurs = couleurs * np.asarray(teintes, dtype=float).reshape(n, 1, -1)[:, :, :3]
    return sommets.reshape(-1, 3), triangles.reshape(-1, 3), couleurs.reshape(-1, 3)


def couleurs_aleatoires(rng, palette, n, variation=0.12):
    palette = np.asarray(palette, dtype=float)
    choix = palette[rng.integers(0, len(palette), n)]
    return np.clip(choix * rng.uniform(1 - variation, 1 + variation, (n, 1)), 0, 1)


def lineaire(couleur):
    """Une couleur sRGB (0 à 255) devient une couleur linéaire (0 à 1), comme dans Blender."""
    c = np.asarray(couleur[:3], dtype=float) / 255
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))
