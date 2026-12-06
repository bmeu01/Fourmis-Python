"""Des formes simples fabriquées à la main : sphère, cylindre, cône, boîte, disque.

Panda3D ne fournit pas de primitives. Chaque fonction remplit un GeomVertexData
(positions, normales, couleurs) puis renvoie un NodePath prêt à placer.
"""

import math

from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
                          GeomVertexWriter, NodePath)


class Maillage:
    """Accumule des sommets et des triangles, puis fabrique le noeud."""

    def __init__(self, nom):
        self.nom = nom
        self.donnees = GeomVertexData(nom, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
        self.position = GeomVertexWriter(self.donnees, "vertex")
        self.normale = GeomVertexWriter(self.donnees, "normal")
        self.couleur = GeomVertexWriter(self.donnees, "color")
        self.triangles = GeomTriangles(Geom.UHStatic)
        self.nombre = 0

    def sommet(self, p, n, c):
        self.position.addData3(*p)
        self.normale.addData3(*n)
        self.couleur.addData4(*c)
        self.nombre += 1
        return self.nombre - 1

    def triangle(self, a, b, c):
        self.triangles.addVertices(a, b, c)

    def bande(self, debut, fin, largeur, z, c):
        """Ajoute un rectangle plat de "debut" à "fin" (points (x, y)), face vers le haut."""
        dx, dy = fin[0] - debut[0], fin[1] - debut[1]
        longueur = math.hypot(dx, dy) or 1
        nx, ny = -dy / longueur * largeur / 2, dx / longueur * largeur / 2
        premier = self.nombre
        for p in ((debut[0] + nx, debut[1] + ny), (debut[0] - nx, debut[1] - ny),
                  (fin[0] + nx, fin[1] + ny), (fin[0] - nx, fin[1] - ny)):
            self.sommet((p[0], p[1], z), (0, 0, 1), c)
        self.triangle(premier, premier + 1, premier + 2)
        self.triangle(premier + 2, premier + 1, premier + 3)

    def noeud(self):
        geom = Geom(self.donnees)
        geom.addPrimitive(self.triangles)
        noeud = GeomNode(self.nom)
        noeud.addGeom(geom)
        return NodePath(noeud)


def rgba(couleur, alpha=1.0):
    """(r, g, b) de 0 à 255 (sRGB, comme en 2D) devient (r, g, b, a) linéaire de 0 à 1,
    ce qu'attend le rendu PBR. Une couleur déjà de 0 à 1 est gardée telle quelle."""
    if max(couleur[:3]) > 1:
        lineaire = [c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in couleur[:3]]
        return (*lineaire, alpha)
    return (*couleur[:3], alpha)


def sphere(couleur, rayon=1.0, details=12, demi=False):
    """Une sphère (ou le haut d'une sphère avec "demi"). Étirez-la avec setScale."""
    m = Maillage("sphere")
    c = rgba(couleur)
    anneaux = details // 2 if demi else details
    for i in range(anneaux + 1):
        phi = math.pi / 2 - (math.pi / 2 if demi else math.pi) * i / anneaux
        for j in range(details + 1):
            theta = 2 * math.pi * j / details
            n = (math.cos(phi) * math.cos(theta), math.cos(phi) * math.sin(theta), math.sin(phi))
            m.sommet((n[0] * rayon, n[1] * rayon, n[2] * rayon), n, c)
    for i in range(anneaux):
        for j in range(details):
            a, b = i * (details + 1) + j, (i + 1) * (details + 1) + j
            m.triangle(a, b, a + 1)
            m.triangle(a + 1, b, b + 1)
    return m.noeud()


def cylindre(couleur, rayon=1.0, hauteur=1.0, details=12, rayon_haut=None, fermer=True):
    """Un cylindre debout de z=0 à z=hauteur. Avec "rayon_haut", un cône tronqué."""
    m = Maillage("cylindre")
    c = rgba(couleur)
    haut = rayon if rayon_haut is None else rayon_haut
    pente = (rayon - haut) / hauteur if hauteur else 0
    for j in range(details + 1):
        theta = 2 * math.pi * j / details
        x, y = math.cos(theta), math.sin(theta)
        longueur = math.sqrt(1 + pente * pente)
        n = (x / longueur, y / longueur, pente / longueur)
        m.sommet((x * rayon, y * rayon, 0), n, c)
        m.sommet((x * haut, y * haut, hauteur), n, c)
    for j in range(details):
        a = j * 2
        m.triangle(a, a + 2, a + 1)
        m.triangle(a + 1, a + 2, a + 3)
    if fermer:
        for z, r, sens in ((hauteur, haut, 1), (0, rayon, -1)):
            if r <= 0:
                continue
            centre = m.sommet((0, 0, z), (0, 0, sens), c)
            premier = m.nombre
            for j in range(details + 1):
                theta = 2 * math.pi * j / details
                m.sommet((math.cos(theta) * r, math.sin(theta) * r, z), (0, 0, sens), c)
            for j in range(details):
                if sens > 0:
                    m.triangle(centre, premier + j, premier + j + 1)
                else:
                    m.triangle(centre, premier + j + 1, premier + j)
    return m.noeud()


def cone(couleur, rayon=1.0, hauteur=1.0, details=10):
    return cylindre(couleur, rayon, hauteur, details, rayon_haut=0.0)


def disque(couleur, rayon=1.0, details=24, alpha=1.0):
    """Un disque plat, face vers le haut, en z=0."""
    m = Maillage("disque")
    c = rgba(couleur, alpha)
    centre = m.sommet((0, 0, 0), (0, 0, 1), c)
    for j in range(details + 1):
        theta = 2 * math.pi * j / details
        m.sommet((math.cos(theta) * rayon, math.sin(theta) * rayon, 0), (0, 0, 1), c)
    for j in range(details):
        m.triangle(centre, centre + 1 + j, centre + 2 + j)
    return m.noeud()


def anneau(couleur, rayon_dedans, rayon_dehors, details=24, alpha=1.0):
    """Un anneau plat, face vers le haut."""
    m = Maillage("anneau")
    c = rgba(couleur, alpha)
    for j in range(details + 1):
        theta = 2 * math.pi * j / details
        x, y = math.cos(theta), math.sin(theta)
        m.sommet((x * rayon_dedans, y * rayon_dedans, 0), (0, 0, 1), c)
        m.sommet((x * rayon_dehors, y * rayon_dehors, 0), (0, 0, 1), c)
    for j in range(details):
        a = j * 2
        m.triangle(a, a + 1, a + 2)
        m.triangle(a + 1, a + 3, a + 2)
    return m.noeud()


def bande(couleur, debut, fin, largeur, z=0.0, alpha=1.0):
    """Un rectangle plat qui va de "debut" à "fin" (points (x, y)), face vers le haut."""
    m = Maillage("bande")
    m.bande(debut, fin, largeur, z, rgba(couleur, alpha))
    return m.noeud()


def boite(couleur, sx=1.0, sy=1.0, sz=1.0):
    """Une boîte centrée en x et y, posée sur z=0."""
    m = Maillage("boite")
    c = rgba(couleur)
    faces = (
        ((0, 0, 1), [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]),
        ((0, 0, -1), [(-1, 1, 0), (1, 1, 0), (1, -1, 0), (-1, -1, 0)]),
        ((1, 0, 0), [(1, -1, 0), (1, 1, 0), (1, 1, 1), (1, -1, 1)]),
        ((-1, 0, 0), [(-1, 1, 0), (-1, -1, 0), (-1, -1, 1), (-1, 1, 1)]),
        ((0, 1, 0), [(1, 1, 0), (-1, 1, 0), (-1, 1, 1), (1, 1, 1)]),
        ((0, -1, 0), [(-1, -1, 0), (1, -1, 0), (1, -1, 1), (-1, -1, 1)]),
    )
    for n, coins in faces:
        premier = m.nombre
        for x, y, z in coins:
            m.sommet((x * sx / 2, y * sy / 2, z * sz), n, c)
        m.triangle(premier, premier + 1, premier + 2)
        m.triangle(premier, premier + 2, premier + 3)
    return m.noeud()


def baton(couleur, debut, fin, rayon, details=6):
    """Un cylindre fin entre deux points 3D : pattes, antennes, tuyaux."""
    noeud = cylindre(couleur, rayon, 1.0, details)
    dx, dy, dz = fin[0] - debut[0], fin[1] - debut[1], fin[2] - debut[2]
    longueur = math.sqrt(dx * dx + dy * dy + dz * dz) or 1e-6
    noeud.setPos(*debut)
    # Le cylindre monte selon z : on l'oriente avec le cap (heading) et l'inclinaison (pitch)
    cap = math.degrees(math.atan2(-dx, dy))
    inclinaison = math.degrees(math.atan2(math.hypot(dx, dy), dz))
    noeud.setHpr(cap, -inclinaison, 0)
    noeud.setScale(1, 1, longueur)
    return noeud
