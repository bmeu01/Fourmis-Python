"""Construit le diorama : bloc de sable, socle en bois, salles, nids, nourriture, repères, lumière, caméras.

Le plateau est un bloc de sable orangé posé sur un socle en bois. Les chemins
et les salles y sont juste un peu creusés (voir geometrie.Relief). Tout est
recalculé d'après le graphe : une salle ajoutée ou supprimée donne toujours un
plateau propre.
"""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from rendu_3d import materiaux
from rendu_3d.geometrie import DEBORD_SOCLE, ECHELLE, EPAISSEUR_TERRE, PIXELS_PAR_LONGUEUR, SOCLE
from rendu_3d.outils_blender import (
    PREFIXE,
    ajouter_attribut,
    assembler,
    couleurs_aleatoires,
    gabarit,
    gabarit_sphere,
    maillage,
    objet,
    rotations,
)

TERRE = [(0.2, 0.13, 0.08), (0.28, 0.19, 0.12), (0.14, 0.09, 0.055)]
CAILLOUX = [(0.42, 0.4, 0.37), (0.55, 0.52, 0.47), (0.3, 0.28, 0.26), (0.72, 0.69, 0.63)]
FEUILLES_VERTES = [(0.1, 0.24, 0.035), (0.2, 0.36, 0.06), (0.15, 0.3, 0.05)]
MOUSSES = [(0.07, 0.15, 0.025), (0.13, 0.24, 0.04), (0.2, 0.3, 0.06)]
GRAINES = [(0.78, 0.71, 0.58), (0.86, 0.82, 0.72), (0.62, 0.5, 0.33)]
OEUFS = [(0.93, 0.91, 0.84), (0.97, 0.95, 0.9), (0.88, 0.85, 0.76)]


def triangles_de_quads(quads):
    quads = np.asarray(quads)
    return np.vstack([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])


def fusionner(morceaux):
    """Assemble plusieurs (sommets, triangles) en un seul maillage."""
    sommets, triangles, decalage = [], [], 0
    for s, t in morceaux:
        if s is None or len(s) == 0:
            continue
        sommets.append(np.asarray(s, dtype=float))
        triangles.append(np.asarray(t, dtype=np.int64) + decalage)
        decalage += len(s)
    if not sommets:
        return None, None
    return np.vstack(sommets), np.vstack(triangles)


# ---------- Petites formes ----------


def gabarit_disque(rayon=1.0, segments=72, anneaux=6):
    """Un disque à plat découpé en anneaux."""
    sommets = [(0.0, 0.0, 0.0)]
    thetas = np.linspace(0.0, 2 * np.pi, segments, endpoint=False)
    for r in np.linspace(0, rayon, anneaux + 1)[1:]:
        for t in thetas:
            sommets.append((r * math.cos(t), r * math.sin(t), 0.0))
    triangles = [(0, 1 + j, 1 + (j + 1) % segments) for j in range(segments)]
    for i in range(anneaux - 1):
        a0, b0 = 1 + i * segments, 1 + (i + 1) * segments
        for j in range(segments):
            k = (j + 1) % segments
            triangles += [(a0 + j, b0 + j, b0 + k), (a0 + j, b0 + k, a0 + k)]
    return np.array(sommets), np.array(triangles)


def _reperes_le_long(chemin):
    """Pour chaque point d'un chemin 2D : direction et normale (horizontales)."""
    avant = np.gradient(chemin, axis=0)
    avant /= np.maximum(np.linalg.norm(avant, axis=1, keepdims=True), 1e-9)
    normale = np.column_stack([-avant[:, 1], avant[:, 0]])
    return avant, normale


def tube_le_long(chemin, rayon, hauteur_centre, cotes=22, ferme=False):
    """Un tube qui suit un chemin 2D. hauteur_centre : un nombre ou une hauteur par point."""
    _, normale = _reperes_le_long(chemin)
    angles = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
    n = len(chemin)
    hauteur = np.broadcast_to(np.asarray(hauteur_centre, dtype=float), (n,))
    sommets = np.empty((n, cotes, 3))
    for k, a in enumerate(angles):
        sommets[:, k, 0] = chemin[:, 0] + normale[:, 0] * np.cos(a) * rayon
        sommets[:, k, 1] = chemin[:, 1] + normale[:, 1] * np.cos(a) * rayon
        sommets[:, k, 2] = hauteur + np.sin(a) * rayon
    sommets = sommets.reshape(-1, 3)
    quads = []
    for i in range(n - 1):
        for k in range(cotes):
            quads.append((i * cotes + k, i * cotes + (k + 1) % cotes,
                          (i + 1) * cotes + (k + 1) % cotes, (i + 1) * cotes + k))
    triangles = triangles_de_quads(quads)
    if ferme:
        debut, fin = len(sommets), len(sommets) + 1
        centres = np.array([[*chemin[0], hauteur[0]], [*chemin[-1], hauteur[-1]]])
        sommets = np.vstack([sommets, centres])
        bouchons = [(debut, (k + 1) % cotes, k) for k in range(cotes)]
        dernier = (n - 1) * cotes
        bouchons += [(fin, dernier + k, dernier + (k + 1) % cotes) for k in range(cotes)]
        triangles = np.vstack([triangles, bouchons])
    return sommets, triangles


def ruban_le_long(chemin, demi_largeur, z):
    """Une bande plate le long du chemin, 3 sommets de large. z : un nombre ou une hauteur par point.

    Renvoie aussi "travers" : 0 au milieu de la bande, 1 sur ses bords.
    """
    _, normale = _reperes_le_long(chemin)
    n = len(chemin)
    sommets = np.empty((n, 3, 3))
    for k, cote in enumerate((-1.0, 0.0, 1.0)):
        sommets[:, k, :2] = chemin + normale * cote * demi_largeur
        sommets[:, k, 2] = z
    quads = []
    for i in range(n - 1):
        for k in range(2):
            # Sens inverse des aiguilles d'une montre vu d'en haut : la face regarde le ciel
            quads.append((i * 3 + k, (i + 1) * 3 + k, (i + 1) * 3 + k + 1, i * 3 + k + 1))
    travers = np.tile([1.0, 0.0, 1.0], n)
    return sommets.reshape(-1, 3), triangles_de_quads(quads), travers


def eparpiller(nom, gabarit_, positions, echelles, angles, couleurs, materiau, col,
               inclinaison=0.0, rng=None):
    if len(positions) == 0:
        return None
    n = len(positions)
    if inclinaison and rng is not None:
        ry = rng.normal(0, inclinaison, n)
        rx = rng.normal(0, inclinaison, n)
    else:
        ry = rx = None
    me = assembler(nom, gabarit_, positions, echelles, rotations(angles, ry, rx), couleurs)
    me.materials.append(materiau)
    return objet(PREFIXE + nom, me, col)


# ---------- Le diorama ----------


def construire_diorama(relief, col, table=True):
    """Le bloc de sable (dessus creusé et côtés), son socle en bois et la table dessous."""
    sommets, quads, attributs = relief.maillage()
    me = maillage("Diorama_sable", sommets, quads)
    for nom, valeurs in attributs.items():
        ajouter_attribut(me, nom, valeurs)
    me.materials.append(materiaux.sable_diorama())
    dessus = objet(PREFIXE + "Diorama_sable", me, col)

    sommets, quads = relief.tranche()
    me = maillage("Diorama_cotes", sommets, quads, lisse=False)
    me.materials.append(materiaux.terre_tranche())
    objet(PREFIXE + "Diorama_cotes", me, col)

    # Le socle : une planche épaisse aux arêtes arrondies
    x0, x1 = relief.x0 - DEBORD_SOCLE, relief.x1 + DEBORD_SOCLE
    y0, y1 = relief.y0 - DEBORD_SOCLE, relief.y1 + DEBORD_SOCLE
    haut, bas = -EPAISSEUR_TERRE, -EPAISSEUR_TERRE - SOCLE
    boite = np.array([(x, y, z) for z in (bas, haut) for y in (y0, y1) for x in (x0, x1)])
    faces = np.array([(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    me = maillage("Socle", boite, faces, lisse=False)
    me.materials.append(materiaux.bois_socle())
    socle = objet(PREFIXE + "Socle", me, col)
    arrondi = socle.modifiers.new("Arrondi", "BEVEL")
    arrondi.width = 0.035
    arrondi.segments = 4

    if table:
        cote = 80.0
        sol = np.array([(-cote, -cote, bas), (cote, -cote, bas), (cote, cote, bas), (-cote, cote, bas)])
        me = maillage("Table", sol + [(relief.x0 + relief.x1) / 2, (relief.y0 + relief.y1) / 2, 0],
                      np.array([(0, 1, 2, 3)]), lisse=False)
        me.materials.append(materiaux.fond_studio())
        objet(PREFIXE + "Table", me, col)
    return dessus


# ---------- Les salles ----------


def _angle_libre(salle):
    """L'angle autour de la salle le plus loin de ses tunnels (pour poser un objet)."""
    directions = []
    for tunnel in salle.tunnels:
        autre = tunnel.arrive if tunnel.depart is salle else tunnel.depart
        directions.append(math.atan2(autre.y - salle.y, autre.x - salle.x))
    if not directions:
        return math.pi / 2
    essais = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    ecart = np.min(np.abs(np.angle(np.exp(1j * (essais[:, None] - np.array(directions)[None])))), axis=1)
    return float(essais[int(np.argmax(ecart))])


def construire_salles(dispo, relief, col, rng, equipes):
    """Le contenu des salles : nids et tas de graines. Renvoie {id de salle: tas de graines}."""
    _contenu_des_nids(dispo, relief, col, rng, equipes)
    return construire_nourriture(dispo, relief, col, rng)


def _contenu_des_nids(dispo, relief, col, rng, equipes):
    """Dans chaque nid : l'entrée du terrier, les œufs, la reine et un drapeau d'équipe."""
    from rendu_3d.animation import maillage_fourmi

    mat_oeufs = materiaux.couleur_par_sommet("Oeufs", 0.35, 0.25, 0.0)
    mat_trou = materiaux.uni("Trou", (0.004, 0.003, 0.002), 1.0)
    mat_mottes = materiaux.couleur_par_sommet("Mottes", 0.9, 0.0, 0.4)
    mat_hampe = materiaux.laiton()
    yeux = materiaux.uni("Yeux", (0.01, 0.01, 0.012), 0.1)
    sphere = gabarit_sphere(2)
    for salle in dispo.salles:
        if salle.type != "NID":
            continue
        equipe = equipes.get(salle.id, 0)
        couleur = materiaux.COULEURS_EQUIPES[equipe % len(materiaux.COULEURS_EQUIPES)]
        libre = _angle_libre(salle)
        R = salle.rayon
        fond = float(relief.hauteur(salle.x, salle.y))

        # L'entrée du terrier : un trou noir entouré de petites mottes de sable
        sommets, triangles = gabarit_disque(0.12 * R, 32, 2)
        sommets[:, 0] *= 1.25  # un peu ovale, comme sur l'image
        me = maillage(f"Trou_{salle.id[-4:]}", sommets, triangles)
        me.materials.append(mat_trou)
        trou = objet(PREFIXE + f"Trou_{salle.id[-4:]}", me, col)
        trou.location = (salle.x, salle.y, fond + 0.0015)
        trou.rotation_euler.z = libre
        trou["salle_graphe"] = salle.id  # cliquer sur le nid choisit sa salle (pour l'acide)
        n = 70
        angle = rng.uniform(0, 2 * np.pi, n)
        distance = R * rng.uniform(0.15, 0.24, n)
        taille = rng.uniform(0.006, 0.013, n)
        xy = np.column_stack([salle.x + 1.15 * distance * np.cos(angle), salle.y + distance * np.sin(angle)])
        sable = [(0.62, 0.22, 0.1), (0.5, 0.16, 0.07), (0.75, 0.32, 0.16)]
        eparpiller(f"Mottes_{salle.id[-4:]}", gabarit_sphere(1), relief.poser(xy),
                   np.column_stack([taille, taille, taille * 0.6]), rng.uniform(0, 6.3, n),
                   couleurs_aleatoires(rng, sable, n, 0.15), mat_mottes, col)

        # Les œufs, en tas du côté sans tunnel (les fourmis qui attendent laissent ce côté libre)
        cx = salle.x + 0.74 * R * math.cos(libre)
        cy = salle.y + 0.74 * R * math.sin(libre)
        n = 40
        r = 0.11 * R * np.sqrt(rng.random(n))
        a = rng.uniform(0, 2 * np.pi, n)
        xy = np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])
        z = relief.hauteur(xy[:, 0], xy[:, 1]) + 0.005 + 0.01 * (1 - r / (0.11 * R)) * rng.random(n)
        taille = rng.uniform(0.0045, 0.0065, n)
        eparpiller(f"Oeufs_{salle.id[-4:]}", sphere, np.column_stack([xy, z]),
                   np.column_stack([taille * 1.5, taille, taille]), rng.uniform(0, 6.3, n),
                   couleurs_aleatoires(rng, OEUFS, n, 0.04), mat_oeufs, col, 0.4, rng)

        # La reine, deux fois plus grande, veille sur les œufs
        corps = materiaux.fourmi(equipe)
        casque = materiaux.uni("Casque_pompier", (0.95, 0.62, 0.02), 0.35)
        me = maillage_fourmi("REINE", [corps, yeux, casque])
        reine = objet(PREFIXE + f"Reine_{salle.id[-4:]}", me, col)
        rx = salle.x + 0.44 * R * math.cos(libre)
        ry = salle.y + 0.44 * R * math.sin(libre)
        reine.location = (rx, ry, float(relief.hauteur(rx, ry)))
        reine.rotation_euler.z = libre  # tournée vers ses œufs
        reine.scale = (2.0,) * 3
        reine["salle_graphe"] = salle.id

        # Le drapeau de l'équipe, planté au bord du nid
        fx = salle.x + (R + 0.07) * math.cos(libre)
        fy = salle.y + (R + 0.07) * math.sin(libre)
        fz = float(relief.hauteur(fx, fy)) - 0.01
        hampe = maillage(f"Hampe_{salle.id[-4:]}", *gabarit(lambda bm: bmesh.ops.create_cone(
            bm, cap_ends=True, segments=8, radius1=0.006, radius2=0.004, depth=0.55,
            matrix=Matrix.Translation((0, 0, 0.275)))))
        hampe.materials.append(mat_hampe)
        objet(PREFIXE + f"Hampe_{salle.id[-4:]}", hampe, col).location = (fx, fy, fz)
        sommets = np.array([(0, 0, 0.53), (0, 0, 0.38), (0.2, 0, 0.47), (0.1, 0, 0.455)])
        tissu = maillage(f"Drapeau_{salle.id[-4:]}", sommets, np.array([(0, 1, 3), (0, 3, 2), (1, 2, 3)]),
                         lisse=False)
        tissu.materials.append(materiaux.uni(f"Drapeau_equipe_{equipe + 1}", couleur, 0.7, 0.4))
        drapeau = objet(PREFIXE + f"Drapeau_{salle.id[-4:]}", tissu, col)
        drapeau.location = (fx, fy, fz)
        drapeau.rotation_euler.z = libre + math.pi / 2


def construire_nourriture(dispo, relief, col, rng):
    """Un tas de graines par source : sa taille suit la quantité. Renvoie {id: objet}."""
    mat_graines = materiaux.couleur_par_sommet("Graines", 0.45, 0.0, 0.1)
    sphere = gabarit_sphere(1)
    tas = {}
    for salle in dispo.salles:
        if salle.type != "NOURRITURE":
            continue
        n = int(np.clip(salle.quantite * 1.5, 30, 260))
        rayon = salle.rayon_fond * 0.6
        distance = rayon * np.sqrt(rng.random(n))
        angle = rng.uniform(0, 2 * np.pi, n)
        x, y = distance * np.cos(angle), distance * np.sin(angle)
        z = 0.05 * (1 - (distance / rayon) ** 2) * rng.uniform(0.6, 1.0, n) + 0.004
        taille = rng.uniform(0.006, 0.011, n)
        echelles = np.column_stack([taille, taille * 0.7, taille * 0.6])
        me = assembler(f"Nourriture_{salle.id[-4:]}", sphere, np.column_stack([x, y, z]), echelles,
                       rotations(rng.uniform(0, 6.3, n), rng.normal(0, 0.5, n), rng.normal(0, 0.5, n)),
                       couleurs_aleatoires(rng, GRAINES, n))
        me.materials.append(mat_graines)
        graines = objet(PREFIXE + f"Nourriture_{salle.id[-4:]}", me, col)
        graines.location = (salle.x, salle.y, float(relief.hauteur(salle.x, salle.y)))
        graines["id_graphe"] = salle.id
        graines["salle_graphe"] = salle.id
        tas[salle.id] = graines
    return tas


def construire_sens_uniques(dispo, relief, col):
    """De petites flèches de pierre claire au fond des chemins à sens unique."""
    fleche = gabarit(lambda bm: bmesh.ops.create_cone(
        bm, cap_ends=True, segments=3, radius1=1.0, radius2=0.0, depth=0.3))
    morceaux = []
    for tunnel in dispo.tunnels:
        if tunnel.double_sens:
            continue
        for s_ in (0.35, 0.5, 0.65):
            point, direction = tunnel.point(s_)
            angle = math.atan2(direction[1], direction[0])
            taille = tunnel.demi_largeur * 0.6
            rot = rotations([angle])[0]
            sommets = (fleche[0] * np.array([taille, taille * 0.7, taille * 0.25])) @ rot.T
            z = float(relief.hauteur(point[0], point[1])) + 0.003
            morceaux.append((sommets + np.array([*point, z]), fleche[1]))
    sommets, triangles = fusionner(morceaux)
    if sommets is None:
        return
    me = maillage("Sens_uniques", sommets, triangles)
    me.materials.append(materiaux.uni("Fleches", (0.85, 0.78, 0.64), 0.6))
    objet(PREFIXE + "Sens_uniques", me, col)


# ---------- Repères modifiables à la main ----------


def creer_reperes(dispo, col):
    """Une sphère vide par salle et une croix par tunnel, modifiables dans Blender.

    Déplacer, dupliquer ou supprimer ces repères puis cliquer sur
    « Reconstruire depuis les repères » refait tout le plateau.
    """
    for salle in dispo.salles:
        repere = bpy.data.objects.new(f"Salle {salle.type.lower()} {salle.id[-4:]}", None)
        col.objects.link(repere)
        repere.empty_display_type = "SPHERE"
        repere.empty_display_size = salle.rayon
        repere.location = (salle.x, salle.y, 0.05)
        repere.hide_render = True
        for cle in ("id", "type_salle", "capacite_max", "quantite", "nom_equipe", "taux_acide",
                    "capteur_acide", "accessibilite", "taux_occupation", "statut"):
            if cle in salle.donnees:
                repere[cle] = salle.donnees[cle]
        repere["fourmiliere"] = "salle"

    for tunnel in dispo.tunnels:
        milieu, _ = tunnel.point(0.5)
        repere = bpy.data.objects.new(f"Tunnel {tunnel.id[-4:]}", None)
        col.objects.link(repere)
        repere.empty_display_type = "PLAIN_AXES"
        repere.empty_display_size = 0.06
        repere.location = (*milieu, 0.05)
        repere.hide_render = True
        distance_px = math.dist(
            (tunnel.depart.x, tunnel.depart.y), (tunnel.arrive.x, tunnel.arrive.y)
        ) / ECHELLE
        for cle in ("id", "depart", "arrive", "largeur", "longueur", "double_sens", "taux_acide",
                    "capacite_max", "accessibilite", "taux_occupation", "statut"):
            if cle in tunnel.donnees:
                repere[cle] = tunnel.donnees[cle]
        # Si la longueur suit la distance, elle suivra aussi les salles déplacées
        repere["longueur_auto"] = abs(tunnel.longueur * PIXELS_PAR_LONGUEUR - distance_px) < 0.05 * distance_px
        repere["fourmiliere"] = "tunnel"


# ---------- Lumière, caméras, rendu ----------


def _regarder(obj, cible):
    obj.rotation_euler = (cible - obj.location).to_track_quat("-Z", "Y").to_euler()


def _cadrer(camera, donnees, points, marge=1.06, format_image=16 / 9):
    """Recule et décale la caméra (sans la tourner) pour voir tous les points. Renvoie sa distance."""
    rotation = camera.rotation_euler.to_matrix()
    inverse = rotation.transposed()
    tan_h = donnees.sensor_width / 2 / donnees.lens / marge
    tan_v = tan_h / format_image
    centre = sum(points, Vector()) / len(points)
    for _ in range(6):
        locaux = [inverse @ (p - centre) for p in points]  # la caméra posée au centre
        recul = max(max(abs(q.x) / tan_h, abs(q.y) / tan_v) + q.z for q in locaux)
        xs = [q.x / (recul - q.z) for q in locaux]
        ys = [q.y / (recul - q.z) for q in locaux]
        # Recentre l'image : les points proches paraissent plus grands que les lointains
        centre += rotation @ Vector(((max(xs) + min(xs)) / 2 * recul, (max(ys) + min(ys)) / 2 * recul, 0.0))
    locaux = [inverse @ (p - centre) for p in points]
    recul = max(max(abs(q.x) / tan_h, abs(q.y) / tan_v) + q.z for q in locaux)
    camera.location = centre + rotation @ Vector((0.0, 0.0, recul))
    return recul


def construire_eclairage(dispo, relief, col, prairie=False):
    """Le soleil, le fond (atelier ou ciel) et les caméras."""
    soleil_donnees = bpy.data.lights.new(PREFIXE + "Soleil", "SUN")
    soleil = objet(PREFIXE + "Soleil", soleil_donnees, col)
    if prairie:
        materiaux.monde()
        soleil_donnees.energy = 3.6
        soleil_donnees.color = (1.0, 0.86, 0.68)
        soleil_donnees.angle = math.radians(2.0)
        # Même direction que le soleil du ciel (voir materiaux.SOLEIL_*)
        soleil.rotation_euler = (math.radians(90.0 - materiaux.SOLEIL_ELEVATION), 0.0,
                                 math.radians(materiaux.SOLEIL_AZIMUT))
    else:
        # Lumière de fin d'après-midi : chaude, rasante, venue de l'arrière gauche.
        # Elle allonge les ombres et passe sous les arches à travers la brume.
        materiaux.studio()
        soleil_donnees.energy = 3.8
        soleil_donnees.color = (1.0, 0.8, 0.58)
        soleil_donnees.angle = math.radians(3.0)
        soleil.rotation_euler = (math.radians(63.0), 0.0, math.radians(-145.0))
        # Une lumière bleutée et douce de l'autre côté : les ombres ne sont pas noires
        ciel_donnees = bpy.data.lights.new(PREFIXE + "Lumiere_ciel", "SUN")
        ciel_donnees.energy = 0.6
        ciel_donnees.color = (0.6, 0.75, 1.0)
        ciel_donnees.angle = math.radians(30.0)
        ciel = objet(PREFIXE + "Lumiere_ciel", ciel_donnees, col)
        ciel.rotation_euler = (math.radians(35.0), 0.0, math.radians(40.0))
        _brume_du_diorama(relief, col)

    x0, x1, y0, y1 = relief.x0, relief.x1, relief.y0, relief.y1
    centre = Vector(((x0 + x1) / 2, (y0 + y1) / 2, -0.08))
    largeur, hauteur = x1 - x0 + 2 * DEBORD_SOCLE, y1 - y0 + 2 * DEBORD_SOCLE

    # Caméra principale : le diorama entier en biais, socle compris, comme sur l'image d'inspiration
    cam_donnees = bpy.data.cameras.new(PREFIXE + "Camera")
    cam_donnees.lens = 50
    cam_donnees.sensor_width = 36
    camera = objet(PREFIXE + "Camera", cam_donnees, col)
    camera.rotation_euler = (math.radians(90 - 36), 0.0, math.radians(-12))
    coins = [Vector((x, y, z)) for x in (x0 - DEBORD_SOCLE, x1 + DEBORD_SOCLE)
             for y in (y0 - DEBORD_SOCLE, y1 + DEBORD_SOCLE) for z in (-EPAISSEUR_TERRE - SOCLE, 0.3)]
    distance = _cadrer(camera, cam_donnees, coins)
    cam_donnees.dof.use_dof = True
    cam_donnees.dof.focus_distance = distance
    cam_donnees.dof.aperture_fstop = 1.0  # flou devant et derrière : l'effet « maquette » d'un monde miniature
    cam_donnees.clip_end = 400

    # Caméra de dessus : la même vue que l'éditeur tkinter
    dessus_donnees = bpy.data.cameras.new(PREFIXE + "Camera_dessus")
    dessus_donnees.type = "ORTHO"
    dessus_donnees.ortho_scale = max(largeur, hauteur * 16 / 9) * 1.04
    dessus = objet(PREFIXE + "Camera_dessus", dessus_donnees, col)
    dessus.location = centre + Vector((0, 0, 30))
    dessus_donnees.clip_end = 80

    if prairie:
        # Caméra « univers » : au ras de l'herbe, on voit le diorama, la prairie et le ciel
        univers_donnees = bpy.data.cameras.new(PREFIXE + "Camera_univers")
        univers_donnees.lens = 22
        univers_donnees.clip_end = 400
        univers = objet(PREFIXE + "Camera_univers", univers_donnees, col)
        univers.location = Vector((x0 - 0.9, y0 - 1.6, 2.4))
        _regarder(univers, centre + Vector((0.4, 1.2, 0.0)))
        univers_donnees.dof.use_dof = True
        univers_donnees.dof.focus_distance = (univers.location - centre).length * 0.7
        univers_donnees.dof.aperture_fstop = 11.0

    # Caméra proche : un nid vu de près
    proche_donnees = bpy.data.cameras.new(PREFIXE + "Camera_proche")
    proche_donnees.lens = 30
    proche_donnees.dof.use_dof = True
    proche_donnees.dof.aperture_fstop = 5.6
    proche = objet(PREFIXE + "Camera_proche", proche_donnees, col)
    nid = next((s for s in dispo.salles if s.type == "NID"), dispo.salles[0])
    cible = Vector((nid.x, nid.y, float(relief.hauteur(nid.x, nid.y)) + 0.02))
    vers_centre = Vector((centre.x - nid.x, centre.y - nid.y, 0.0))
    vers_centre = vers_centre.normalized() if vers_centre.length > 1e-3 else Vector((0, -1, 0))
    proche.location = cible + vers_centre * (nid.rayon * 2.4 + 0.35) + Vector((0, 0, nid.rayon * 1.8 + 0.3))
    _regarder(proche, cible)
    proche_donnees.dof.focus_distance = (proche.location - cible).length

    _camera_arche(relief, col)
    bpy.context.scene.camera = camera
    return camera


def _brume_du_diorama(relief, col):
    """Une boîte de brume légère posée sur le sable : plus épaisse au ras du sol."""
    from rendu_3d.outils_blender import maillage

    x0, x1, y0, y1 = relief.x0, relief.x1, relief.y0, relief.y1
    bas, haut = -0.03, 0.55
    sommets = np.array([(x, y, z) for z in (bas, haut) for y in (y0, y1) for x in (x0, x1)])
    faces = np.array([(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    me = maillage("Brume", sommets, faces, lisse=False)
    me.materials.append(materiaux.brume())
    brume = objet(PREFIXE + "Brume", me, col)
    brume.hide_select = True
    return brume


def _camera_arche(relief, col):
    """Une caméra au ras du sable, devant la première grande arche, avec un fond flou."""
    arche = next((o for o in bpy.data.objects if o.name.startswith((PREFIXE + "Arche_pierre_",
                                                                     PREFIXE + "Racine_torsadee_"))), None)
    if arche is None:
        return None
    coins = [arche.matrix_world @ Vector(c) for c in arche.bound_box]
    cible = sum(coins, Vector()) / 8
    direction = Vector((*arche["direction_chemin"], 0.0)) if "direction_chemin" in arche else None
    if direction is None:
        # Arche de pierres : on regarde le long du chemin, perpendiculaire à l'arche
        largeur = max(coins, key=lambda v: v.x).x - min(coins, key=lambda v: v.x).x
        profondeur = max(coins, key=lambda v: v.y).y - min(coins, key=lambda v: v.y).y
        direction = Vector((0.0, 1.0, 0.0)) if largeur > profondeur else Vector((1.0, 0.0, 0.0))
    donnees = bpy.data.cameras.new(PREFIXE + "Camera_arche")
    donnees.lens = 28
    donnees.dof.use_dof = True
    donnees.dof.aperture_fstop = 2.2
    camera = objet(PREFIXE + "Camera_arche", donnees, col)
    sol = float(relief.hauteur(cible.x, cible.y))
    camera.location = cible - direction.normalized() * 1.15
    camera.location.z = sol + 0.16
    _regarder(camera, Vector((cible.x, cible.y, sol + 0.2)))
    donnees.dof.focus_distance = (camera.location - cible).length
    return camera


def regler_rendu(nombre_images, images_par_seconde):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = int(images_par_seconde)
    scene.frame_start = 1
    scene.frame_end = max(1, int(nombre_images))
    eevee = scene.eevee
    for nom, valeur in (
        ("taa_render_samples", 64),
        ("taa_samples", 16),
        ("use_shadows", True),
        ("use_raytracing", True),
        ("use_volumetric_shadows", True),
        ("volumetric_tile_size", "4"),
        ("volumetric_samples", 64),
        ("volumetric_end", 60.0),
        ("use_fast_gi", True),
    ):
        try:
            setattr(eevee, nom, valeur)
        except (AttributeError, TypeError, ValueError):
            pass
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
