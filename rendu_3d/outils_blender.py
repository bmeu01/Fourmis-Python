"""Petits outils Blender partagés : collections, maillages numpy, gabarits, images clés."""

import bmesh
import bpy
import numpy as np

PREFIXE = "FM_"  # tout ce que le générateur crée commence par ce préfixe


# ---------- Collections ----------


def collection(nom, parent=None):
    """Renvoie la collection, créée et rangée sous "parent" si besoin."""
    col = bpy.data.collections.get(nom)
    if col is None:
        col = bpy.data.collections.new(nom)
    parent = parent or bpy.context.scene.collection
    if col.name not in parent.children:
        parent.children.link(col)
    return col


def vider_collection(col):
    """Supprime les objets de la collection et de ses sous-collections."""
    for enfant in list(col.children):
        vider_collection(enfant)
        bpy.data.collections.remove(enfant)
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def nettoyer_donnees_orphelines():
    """Supprime les maillages, courbes, actions... créés avant et devenus inutiles."""
    for groupe in (bpy.data.meshes, bpy.data.curves, bpy.data.actions,
                   bpy.data.lights, bpy.data.cameras):
        for donnee in list(groupe):
            if donnee.name.startswith(PREFIXE) and donnee.users == 0:
                groupe.remove(donnee)


def objet(nom, donnee, col):
    obj = bpy.data.objects.new(nom, donnee)
    col.objects.link(obj)
    return obj


# ---------- Maillages construits avec numpy ----------


def maillage(nom, sommets, faces, lisse=True):
    """Crée un maillage à partir de tableaux numpy.

    faces : tableau (m, 3) de triangles ou (m, 4) de quadrilatères.
    """
    sommets = np.ascontiguousarray(sommets, dtype=np.float32)
    faces = np.ascontiguousarray(faces, dtype=np.int32)
    cotes = faces.shape[1]
    me = bpy.data.meshes.new(PREFIXE + nom)
    me.vertices.add(len(sommets))
    me.vertices.foreach_set("co", sommets.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, cotes, dtype=np.int32))
    me.update(calc_edges=True)
    if lisse:
        me.shade_smooth()
    return me


def ajouter_attribut(me, nom, valeurs):
    """Ajoute une valeur par sommet, lisible dans un matériau (nœud Attribut)."""
    attribut = me.attributes.new(nom, "FLOAT", "POINT")
    attribut.data.foreach_set("value", np.ascontiguousarray(valeurs, dtype=np.float32).ravel())


def ajouter_couleurs(me, couleurs):
    """Ajoute l'attribut "couleur" (une couleur RVB par sommet)."""
    couleurs = np.asarray(couleurs, dtype=np.float32)
    rgba = np.ones((len(couleurs), 4), dtype=np.float32)
    rgba[:, :3] = couleurs
    attribut = me.color_attributes.new("couleur", "FLOAT_COLOR", "POINT")
    attribut.data.foreach_set("color", rgba.ravel())


def gabarit(construire):
    """Renvoie (sommets, triangles) d'une petite forme construite avec bmesh."""
    bm = bmesh.new()
    construire(bm)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    sommets = np.array([v.co[:] for v in bm.verts], dtype=float)
    index = {v: i for i, v in enumerate(bm.verts)}
    triangles = np.array([[index[v] for v in f.verts] for f in bm.faces], dtype=np.int32)
    bm.free()
    return sommets, triangles


def gabarit_sphere(subdivisions=1):
    return gabarit(
        lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)
    )


def rotations(rz, ry=None, rx=None):
    """Matrices de rotation (n, 3, 3) : d'abord autour de x, puis y, puis z."""
    rz = np.asarray(rz, dtype=float)
    n = len(rz)
    ry = np.zeros(n) if ry is None else np.asarray(ry, dtype=float)
    rx = np.zeros(n) if rx is None else np.asarray(rx, dtype=float)
    cz, sz = np.cos(rz), np.sin(rz)
    cy, sy = np.cos(ry), np.sin(ry)
    cx, sx = np.cos(rx), np.sin(rx)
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


def assembler(nom, gabarit_, positions, echelles, matrices, couleurs):
    """Copie un gabarit à chaque position et fusionne tout en un seul maillage.

    Un seul objet pour des centaines de cailloux reste rapide à afficher.
    """
    sommets_g, triangles_g = gabarit_
    n = len(positions)
    if n == 0:
        return None
    k = len(sommets_g)
    locaux = sommets_g[None, :, :] * np.asarray(echelles, dtype=float)[:, None, :]
    tournes = np.einsum("nij,nkj->nki", matrices, locaux)
    sommets = (tournes + np.asarray(positions, dtype=float)[:, None, :]).reshape(-1, 3)
    triangles = (triangles_g[None, :, :] + (np.arange(n) * k)[:, None, None]).reshape(-1, 3)
    me = maillage(nom, sommets, triangles)
    ajouter_couleurs(me, np.repeat(np.asarray(couleurs, dtype=float), k, axis=0))
    return me


def couleurs_aleatoires(rng, palette, n, variation=0.12):
    """Choisit n couleurs dans la palette, chacune un peu plus claire ou foncée."""
    palette = np.asarray(palette, dtype=float)
    choix = palette[rng.integers(0, len(palette), n)]
    return np.clip(choix * rng.uniform(1 - variation, 1 + variation, (n, 1)), 0, 1)


# ---------- Images clés ----------


def courbe(obj, chemin, index, images, valeurs, interpolation=None):
    """Remplit d'un coup une courbe d'animation (beaucoup plus rapide que keyframe_insert)."""
    donnees = obj.animation_data_create()
    if donnees.action is None:
        donnees.action = bpy.data.actions.new(PREFIXE + obj.name)
    fc = donnees.action.fcurve_ensure_for_datablock(obj, chemin, index=index)
    fc.keyframe_points.clear()
    images = np.asarray(images, dtype=np.float32)
    valeurs = np.asarray(valeurs, dtype=np.float32)
    fc.keyframe_points.add(len(images))
    fc.keyframe_points.foreach_set("co", np.column_stack([images, valeurs]).ravel())
    if interpolation is not None:
        for point in fc.keyframe_points:
            point.interpolation = interpolation
    fc.update()
    return fc


def cles_aux_changements(valeurs, transition=18):
    """Garde seulement les images où la valeur change, plus la première et la dernière.

    Chaque changement s'étale sur "transition" images : un nuage qui passe de
    0,2 à 0,4 s'épaissit donc progressivement au lieu de sauter.
    """
    valeurs = [float(v) for v in valeurs]
    if not valeurs:
        return [0], [0.0]
    images, cles = [0], [valeurs[0]]
    for image in range(1, len(valeurs)):
        if abs(valeurs[image] - valeurs[image - 1]) > 1e-6:
            debut = max(images[-1] + 1, image - transition)
            if debut < image:
                images.append(debut)
                cles.append(valeurs[image - 1])
            images.append(image)
            cles.append(valeurs[image])
    if images[-1] != len(valeurs) - 1:
        images.append(len(valeurs) - 1)
        cles.append(valeurs[-1])
    return images, cles
