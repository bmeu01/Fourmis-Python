"""Les matériaux : sable du diorama, bois, mousse, pierre, fourmis, phéromones et acide.

Tout est procédural (aucune image à télécharger) : les textures viennent de
nœuds de bruit. Les couleurs sont choisies d'après la photo d'inspiration.
"""

import bpy

from rendu_3d.outils_blender import PREFIXE

COULEURS_EQUIPES = [
    (0.32, 0.07, 0.025),  # équipe 1 : fourmis rousses, comme sur la photo
    (0.035, 0.028, 0.024),  # équipe 2 : fourmis noires
    (0.45, 0.28, 0.05),  # équipes suivantes
    (0.12, 0.13, 0.16),
]
VERT_ACIDE = (0.55, 1.0, 0.12)


class Graphe:
    """Aide à écrire un arbre de nœuds de matériau sans répéter le même code."""

    def __init__(self, arbre):
        self.arbre = arbre
        arbre.nodes.clear()

    def n(self, type_noeud, x, y, **reglages):
        noeud = self.arbre.nodes.new(type_noeud)
        noeud.location = (x, y)
        for nom, valeur in reglages.items():
            if hasattr(noeud, nom):
                setattr(noeud, nom, valeur)
            else:
                noeud.inputs[nom.replace("_", " ")].default_value = valeur
        return noeud

    def lier(self, sortie, entree):
        self.arbre.links.new(sortie, entree)

    def valeur(self, noeud, nom, valeur):
        noeud.inputs[nom].default_value = valeur

    def rampe(self, x, y, couleurs):
        """Une rampe de couleurs : [(position, (r, v, b)), ...]."""
        noeud = self.n("ShaderNodeValToRGB", x, y)
        elements = noeud.color_ramp.elements
        while len(elements) > len(couleurs):
            elements.remove(elements[-1])
        while len(elements) < len(couleurs):
            elements.new(1.0)
        for element, (position, couleur) in zip(elements, couleurs):
            element.position = position
            element.color = (*couleur, 1.0)
        return noeud

    def calcul(self, x, y, operation, a=None, b=None, borne=False):
        noeud = self.n("ShaderNodeMath", x, y, operation=operation, use_clamp=borne)
        for i, entree in enumerate((a, b)):
            if entree is None:
                continue
            if isinstance(entree, (int, float)):
                noeud.inputs[i].default_value = entree
            else:
                self.lier(entree, noeud.inputs[i])
        return noeud.outputs[0]

    def plage(self, x, y, entree, de_min, de_max, vers_min=0.0, vers_max=1.0):
        noeud = self.n("ShaderNodeMapRange", x, y, clamp=True)
        self.lier(entree, noeud.inputs["Value"])
        noeud.inputs["From Min"].default_value = de_min
        noeud.inputs["From Max"].default_value = de_max
        noeud.inputs["To Min"].default_value = vers_min
        noeud.inputs["To Max"].default_value = vers_max
        return noeud.outputs["Result"]

    def melange(self, x, y, facteur, a, b, mode="MIX"):
        noeud = self.n("ShaderNodeMixRGB", x, y, blend_type=mode)
        for entree, socket in ((facteur, "Fac"), (a, "Color1"), (b, "Color2")):
            if isinstance(entree, (int, float)):
                noeud.inputs[socket].default_value = entree
            elif isinstance(entree, tuple):
                noeud.inputs[socket].default_value = (*entree, 1.0)
            else:
                self.lier(entree, noeud.inputs[socket])
        return noeud.outputs["Color"]

    def bruit(self, x, y, vecteur, echelle, detail=6.0, rugosite=0.55):
        noeud = self.n("ShaderNodeTexNoise", x, y)
        self.lier(vecteur, noeud.inputs["Vector"])
        self.valeur(noeud, "Scale", echelle)
        self.valeur(noeud, "Detail", detail)
        self.valeur(noeud, "Roughness", rugosite)
        return noeud

    def attribut(self, x, y, nom, type_attribut="GEOMETRY"):
        return self.n("ShaderNodeAttribute", x, y, attribute_name=nom, attribute_type=type_attribut)


def _nouveau(nom):
    """Renvoie le matériau "nom", vidé pour être reconstruit."""
    mat = bpy.data.materials.get(PREFIXE + nom) or bpy.data.materials.new(PREFIXE + nom)
    try:
        mat.use_nodes = True
    except AttributeError:
        pass  # dans les versions récentes, les matériaux utilisent toujours les nœuds
    return mat, Graphe(mat.node_tree)


def _surface(g, x=900):
    bsdf = g.n("ShaderNodeBsdfPrincipled", x - 300, 0)
    sortie = g.n("ShaderNodeOutputMaterial", x, 0)
    g.lier(bsdf.outputs[0], sortie.inputs["Surface"])
    return bsdf, sortie


def _relief(g, bsdf, hauteur, force, distance=0.004):
    bosse = g.n("ShaderNodeBump", 500, -500)
    g.valeur(bosse, "Strength", force)
    g.valeur(bosse, "Distance", distance)
    g.lier(hauteur, bosse.inputs["Height"])
    g.lier(bosse.outputs["Normal"], bsdf.inputs["Normal"])


def _mousse_sur_le_dessus(g, vecteur, couleur, debut=0.55, fin=0.85, en_plus=None):
    """Ajoute de la mousse sur les surfaces tournées vers le ciel."""
    geometrie = g.n("ShaderNodeNewGeometry", -900, -700)
    xyz = g.n("ShaderNodeSeparateXYZ", -700, -700)
    g.lier(geometrie.outputs["Normal"], xyz.inputs[0])
    vers_le_ciel = g.plage(-500, -700, xyz.outputs["Z"], debut, fin)
    taches = g.bruit(-700, -900, vecteur, 2.2, 6.0)
    plaques = g.plage(-500, -900, taches.outputs["Fac"], 0.5, 0.64)
    facteur = g.calcul(-300, -800, "MULTIPLY", vers_le_ciel, plaques)
    if en_plus is not None:
        facteur = g.calcul(-150, -800, "MULTIPLY", facteur, en_plus)
    teinte = g.bruit(-500, -1100, vecteur, 28.0, 4.0)
    mousse = g.rampe(-300, -1100, [(0.3, (0.035, 0.07, 0.015)), (0.75, (0.13, 0.19, 0.04))])
    g.lier(teinte.outputs["Fac"], mousse.inputs["Fac"])
    return g.melange(0, -600, facteur, couleur, mousse.outputs["Color"]), facteur


# ---------- Sol ----------


def _brume(g, shader, sortie, debut=14.0, fin=120.0, force=0.8):
    """Les objets lointains prennent la couleur bleutée de l'air, comme dans la vraie vie."""
    camera = g.n("ShaderNodeCameraData", -200, -900)
    facteur = g.plage(0, -900, camera.outputs["View Distance"], debut, fin, 0.0, force)
    air = g.n("ShaderNodeEmission", 0, -1100)
    g.valeur(air, "Color", (0.58, 0.68, 0.8, 1.0))
    g.valeur(air, "Strength", 1.0)
    mix = g.n("ShaderNodeMixShader", sortie.location.x - 150, -300)
    g.lier(facteur, mix.inputs["Fac"])
    g.lier(shader, mix.inputs[1])
    g.lier(air.outputs[0], mix.inputs[2])
    g.lier(mix.outputs[0], sortie.inputs["Surface"])


def sol():
    """Terre battue et mousse sous la fourmilière, prairie tout autour, collines au loin."""
    mat, g = _nouveau("Sol")
    bsdf, sortie = _surface(g, 1400)
    coords = g.n("ShaderNodeTexCoord", -1600, 0).outputs["Object"]

    grain = g.bruit(-1300, 500, coords, 3.5, 10.0, 0.62)
    terre_ = g.rampe(-1100, 500, [
        (0.0, (0.07, 0.05, 0.033)), (0.42, (0.15, 0.108, 0.072)),
        (0.72, (0.23, 0.172, 0.115)), (1.0, (0.31, 0.245, 0.175)),
    ])
    g.lier(grain.outputs["Fac"], terre_.inputs["Fac"])
    points = g.n("ShaderNodeTexVoronoi", -1300, 250)
    g.lier(coords, points.inputs["Vector"])
    g.valeur(points, "Scale", 140.0)
    sable_ = g.plage(-1100, 250, points.outputs["Distance"], 0.12, 0.0)
    terre_battue = g.melange(-850, 400, g.calcul(-950, 250, "MULTIPLY", sable_, 0.5),
                             terre_.outputs["Color"], (0.46, 0.4, 0.31))
    # Plaques de mousse sur la terre battue
    taches = g.bruit(-1300, 0, coords, 1.4, 5.0)
    mousse = g.plage(-1100, 0, taches.outputs["Fac"], 0.56, 0.66)
    teinte = g.bruit(-1300, -200, coords, 24.0, 4.0)
    vert_mousse = g.rampe(-1100, -200, [(0.3, (0.04, 0.08, 0.016)), (0.75, (0.13, 0.2, 0.04))])
    g.lier(teinte.outputs["Fac"], vert_mousse.inputs["Fac"])
    terre_battue = g.melange(-650, 300, mousse, terre_battue, vert_mousse.outputs["Color"])

    # La prairie : un sol vert et brun, plus ou moins sec par endroits
    pre = g.bruit(-1300, -450, coords, 0.55, 5.0, 0.6)
    vert = g.rampe(-1100, -450, [
        (0.25, (0.06, 0.085, 0.02)), (0.5, (0.1, 0.16, 0.03)),
        (0.7, (0.16, 0.22, 0.05)), (0.9, (0.24, 0.24, 0.09)),
    ])
    g.lier(pre.outputs["Fac"], vert.inputs["Fac"])
    clairiere = g.attribut(-1100, -700, "clairiere").outputs["Fac"]
    couleur = g.melange(-400, 100, clairiere, vert.outputs["Color"], terre_battue)
    # La rive de la mare est sombre et mouillée
    rive = g.attribut(-1100, -850, "rive").outputs["Fac"]
    couleur = g.melange(-200, 100, g.calcul(-400, -850, "MULTIPLY", rive, 0.6),
                        couleur, (0.35, 0.32, 0.28), "MULTIPLY")
    g.lier(couleur, bsdf.inputs["Base Color"])
    g.lier(g.plage(400, -700, rive, 0.0, 1.0, 0.9, 0.35), bsdf.inputs["Roughness"])

    fin = g.bruit(-200, -500, coords, 50.0, 10.0, 0.6)
    _relief(g, bsdf, fin.outputs["Fac"], 0.35, 0.003)
    _brume(g, bsdf.outputs[0], sortie)
    return mat


# ---------- Métal, eau, pierre, bois ----------


def laiton(nom="Laiton", couleur=(0.8, 0.58, 0.28)):
    mat, g = _nouveau(nom)
    bsdf, _ = _surface(g)
    g.valeur(bsdf, "Base Color", (*couleur, 1.0))
    g.valeur(bsdf, "Metallic", 1.0)
    coords = g.n("ShaderNodeTexCoord", -900, -200).outputs["Object"]
    usure = g.bruit(-700, -200, coords, 30.0, 6.0)
    g.lier(g.plage(-500, -200, usure.outputs["Fac"], 0.3, 0.7, 0.22, 0.45), bsdf.inputs["Roughness"])
    mat.diffuse_color = (*couleur, 1.0)
    return mat


def eau():
    """L'eau sombre de la mare, avec de petites rides."""
    mat, g = _nouveau("Eau")
    bsdf, sortie = _surface(g)
    g.valeur(bsdf, "Base Color", (0.012, 0.03, 0.025, 1.0))
    g.valeur(bsdf, "Roughness", 0.03)
    coords = g.n("ShaderNodeTexCoord", -900, -300).outputs["Object"]
    rides = g.n("ShaderNodeTexNoise", -700, -300, noise_dimensions="4D")
    g.lier(coords, rides.inputs["Vector"])
    g.valeur(rides, "Scale", 4.0)
    rides.inputs["W"].driver_add("default_value").driver.expression = "frame / 90"
    _relief(g, bsdf, rides.outputs["Fac"], 0.25, 0.01)
    _brume(g, bsdf.outputs[0], sortie)
    return mat


def roche():
    mat, g = _nouveau("Roche")
    bsdf, _ = _surface(g)
    coords = g.n("ShaderNodeTexCoord", -1300, 0).outputs["Object"]
    taches = g.bruit(-1000, 200, coords, 2.5, 8.0, 0.6)
    pierre = g.rampe(-800, 200, [
        (0.2, (0.16, 0.155, 0.145)), (0.55, (0.33, 0.32, 0.3)), (0.9, (0.5, 0.48, 0.44)),
    ])
    g.lier(taches.outputs["Fac"], pierre.inputs["Fac"])
    couleur, _ = _mousse_sur_le_dessus(g, coords, pierre.outputs["Color"], 0.5, 0.8)
    g.lier(couleur, bsdf.inputs["Base Color"])
    g.valeur(bsdf, "Roughness", 0.85)
    fissures = g.n("ShaderNodeTexVoronoi", -200, -500)
    g.lier(coords, fissures.inputs["Vector"])
    g.valeur(fissures, "Scale", 6.0)
    _relief(g, bsdf, fissures.outputs["Distance"], 0.6, 0.02)
    return mat


def ecorce():
    mat, g = _nouveau("Ecorce")
    bsdf, _ = _surface(g)
    coords = g.n("ShaderNodeTexCoord", -1500, 0).outputs["Object"]
    # Un bruit étiré le long du tronc et des racines dessine les sillons de l'écorce
    etirement = g.n("ShaderNodeMapping", -1300, 200)
    g.lier(coords, etirement.inputs["Vector"])
    etirement.inputs["Scale"].default_value = (7.0, 7.0, 0.9)
    sillons = g.bruit(-1000, 200, etirement.outputs["Vector"], 3.0, 9.0, 0.65)
    bois = g.rampe(-800, 200, [(0.25, (0.045, 0.033, 0.024)), (0.7, (0.22, 0.17, 0.13))])
    g.lier(sillons.outputs["Fac"], bois.inputs["Fac"])
    couleur, _ = _mousse_sur_le_dessus(g, coords, bois.outputs["Color"], 0.45, 0.8)
    g.lier(couleur, bsdf.inputs["Base Color"])
    g.valeur(bsdf, "Roughness", 0.9)
    _relief(g, bsdf, sillons.outputs["Fac"], 0.8, 0.02)
    return mat


def couleur_par_sommet(nom, rugosite=0.8, translucide=0.0, relief=0.2, brume=False):
    """Matériau qui lit l'attribut "couleur" : cailloux, feuilles, mousse, graines...

    brume : l'objet se fond dans l'air bleuté quand il est loin (collines, forêt).
    """
    mat, g = _nouveau(nom)
    bsdf, sortie = _surface(g)
    sortie.location.x = 1100
    couleur = g.attribut(-900, 200, "couleur").outputs["Color"]
    coords = g.n("ShaderNodeTexCoord", -1300, -200).outputs["Object"]
    variation = g.bruit(-900, -100, coords, 40.0, 4.0)
    nuance = g.plage(-700, -100, variation.outputs["Fac"], 0.3, 0.7, 0.8, 1.15)
    g.lier(g.melange(-400, 100, 1.0, couleur, nuance, "MULTIPLY"), bsdf.inputs["Base Color"])
    g.valeur(bsdf, "Roughness", rugosite)
    if relief:
        _relief(g, bsdf, g.bruit(-200, -500, coords, 120.0, 4.0).outputs["Fac"], relief, 0.002)
    if translucide:
        lumiere = g.n("ShaderNodeBsdfTranslucent", 500, -250)
        g.lier(g.melange(-200, -250, 1.0, couleur, (0.9, 1.0, 0.6), "MULTIPLY"),
               lumiere.inputs["Color"])
        mix = g.n("ShaderNodeMixShader", 700, -100)
        g.valeur(mix, "Fac", translucide)
        g.lier(bsdf.outputs[0], mix.inputs[1])
        g.lier(lumiere.outputs[0], mix.inputs[2])
        g.lier(mix.outputs[0], sortie.inputs["Surface"])
        final = mix.outputs[0]
    else:
        final = bsdf.outputs[0]
    if brume:
        _brume(g, final, sortie)
    return mat


# ---------- Le diorama ----------


def _coords(g, x=-1500, y=0):
    return g.n("ShaderNodeTexCoord", x, y).outputs["Object"]


def sable_diorama():
    """Le sable orangé du diorama, tacheté, plus sombre et tassé au fond des chemins.

    Lit les attributs "chemin" (1 au fond d'un chemin ou d'une salle) et
    "rebord" (le petit bourrelet au bord des chemins).
    """
    mat, g = _nouveau("Sable_diorama")
    bsdf, _ = _surface(g, 1200)
    coords = _coords(g)
    taches = g.bruit(-1300, 300, coords, 0.9, 4.0, 0.55)
    couleur = g.rampe(-1100, 300, [(0.36, (0.48, 0.11, 0.045)), (0.5, (0.72, 0.25, 0.12)),
                                   (0.64, (0.86, 0.41, 0.23))])
    g.lier(taches.outputs["Fac"], couleur.inputs["Fac"])
    grain = g.bruit(-1300, 0, coords, 70.0, 6.0, 0.6)
    eclat = g.plage(-1100, 0, grain.outputs["Fac"], 0.35, 0.65, 0.86, 1.08)
    teinte = g.melange(-800, 250, 1.0, couleur.outputs["Color"], eclat, "MULTIPLY")
    chemin = g.attribut(-1100, -250, "chemin").outputs["Fac"]
    teinte = g.melange(-550, 250, g.calcul(-800, -250, "MULTIPLY", chemin, 0.32), teinte, (0.4, 0.11, 0.045))
    rebord = g.attribut(-1100, -450, "rebord").outputs["Fac"]
    teinte = g.melange(-300, 250, g.calcul(-800, -450, "MULTIPLY", rebord, 0.3), teinte, (0.9, 0.52, 0.32))
    # Au bord du marécage, le sable mouillé devient une boue sombre et luisante
    mouille = g.attribut(-1100, -650, "mouille").outputs["Fac"]
    teinte = g.melange(-100, 250, g.calcul(-800, -650, "MULTIPLY", mouille, 0.85), teinte, (0.16, 0.09, 0.05))
    g.lier(teinte, bsdf.inputs["Base Color"])
    g.lier(g.calcul(-300, -650, "ADD", g.calcul(-500, -650, "MULTIPLY", mouille, -0.4), 0.92), bsdf.inputs["Roughness"])
    g.valeur(bsdf, "Sheen Weight", 0.35)  # l'aspect doux, comme du sable fin
    _relief(g, bsdf, grain.outputs["Fac"], 0.25, 0.002)
    mat.diffuse_color = (0.72, 0.25, 0.12, 1.0)
    return mat


def terre_tranche():
    """Les côtés du bloc de sable : des couches de terre, comme une coupe."""
    mat, g = _nouveau("Terre_tranche")
    bsdf, _ = _surface(g)
    etirement = g.n("ShaderNodeMapping", -1300, 200)
    g.lier(_coords(g), etirement.inputs["Vector"])
    etirement.inputs["Scale"].default_value = (1.5, 1.5, 22.0)
    couches = g.bruit(-1000, 200, etirement.outputs["Vector"], 1.0, 5.0, 0.6)
    couleur = g.rampe(-800, 200, [(0.32, (0.2, 0.06, 0.03)), (0.5, (0.36, 0.12, 0.055)),
                                  (0.68, (0.55, 0.22, 0.1))])
    g.lier(couches.outputs["Fac"], couleur.inputs["Fac"])
    g.lier(couleur.outputs["Color"], bsdf.inputs["Base Color"])
    g.valeur(bsdf, "Roughness", 0.95)
    _relief(g, bsdf, g.bruit(-600, -300, _coords(g, -800, -300), 90.0, 6.0).outputs["Fac"], 0.4, 0.002)
    mat.diffuse_color = (0.36, 0.12, 0.055, 1.0)
    return mat


def bois_socle():
    """Le bois clair et verni du socle, avec ses veines."""
    mat, g = _nouveau("Bois_socle")
    bsdf, _ = _surface(g)
    etirement = g.n("ShaderNodeMapping", -1300, 200)
    g.lier(_coords(g), etirement.inputs["Vector"])
    etirement.inputs["Scale"].default_value = (0.35, 9.0, 9.0)  # les veines suivent la longueur
    veines = g.bruit(-1000, 200, etirement.outputs["Vector"], 2.0, 8.0, 0.62)
    couleur = g.rampe(-800, 200, [(0.3, (0.27, 0.13, 0.055)), (0.55, (0.5, 0.29, 0.14)),
                                  (0.75, (0.62, 0.4, 0.21))])
    g.lier(veines.outputs["Fac"], couleur.inputs["Fac"])
    g.lier(couleur.outputs["Color"], bsdf.inputs["Base Color"])
    g.valeur(bsdf, "Roughness", 0.45)
    g.valeur(bsdf, "Coat Weight", 0.25)
    _relief(g, bsdf, veines.outputs["Fac"], 0.15, 0.002)
    mat.diffuse_color = (0.5, 0.29, 0.14, 1.0)
    return mat


def mousse_rocher():
    """Les rochers et les cailloux couverts de mousse, doux comme du velours."""
    mat, g = _nouveau("Mousse_rocher")
    bsdf, _ = _surface(g)
    coords = _coords(g)
    taches = g.bruit(-1100, 200, coords, 5.0, 4.0, 0.55)
    couleur = g.rampe(-900, 200, [(0.38, (0.09, 0.18, 0.035)), (0.5, (0.22, 0.37, 0.09)),
                                  (0.62, (0.4, 0.5, 0.16))])
    g.lier(taches.outputs["Fac"], couleur.inputs["Fac"])
    g.lier(couleur.outputs["Color"], bsdf.inputs["Base Color"])
    g.valeur(bsdf, "Roughness", 1.0)
    g.valeur(bsdf, "Sheen Weight", 0.6)
    g.valeur(bsdf, "Sheen Tint", (0.75, 0.9, 0.55, 1.0))
    _relief(g, bsdf, g.bruit(-600, -300, coords, 140.0, 8.0, 0.7).outputs["Fac"], 0.6, 0.003)
    mat.diffuse_color = (0.22, 0.37, 0.09, 1.0)
    return mat


def racine_vernie():
    """Les racines en arche au-dessus des chemins : brun orangé, brillantes."""
    mat, g = _nouveau("Racine")
    bsdf, _ = _surface(g)
    coords = _coords(g)
    stries = g.bruit(-1100, 200, coords, 9.0, 6.0, 0.6)
    couleur = g.rampe(-900, 200, [(0.35, (0.14, 0.035, 0.01)), (0.55, (0.38, 0.1, 0.02)),
                                  (0.7, (0.55, 0.18, 0.04))])
    g.lier(stries.outputs["Fac"], couleur.inputs["Fac"])
    g.lier(couleur.outputs["Color"], bsdf.inputs["Base Color"])
    g.valeur(bsdf, "Roughness", 0.32)
    g.valeur(bsdf, "Coat Weight", 0.4)
    _relief(g, bsdf, stries.outputs["Fac"], 0.3, 0.003)
    mat.diffuse_color = (0.38, 0.1, 0.02, 1.0)
    return mat


def fond_studio():
    """La table sous le diorama : beige rosé, comme le fond de l'image d'inspiration."""
    return uni("Fond_studio", (0.55, 0.4, 0.31), 0.7)


def studio():
    """Une lumière d'atelier douce et chaude, au lieu du ciel."""
    world = bpy.data.worlds.get(PREFIXE + "Studio") or bpy.data.worlds.new(PREFIXE + "Studio")
    try:
        world.use_nodes = True
    except AttributeError:
        pass
    g = Graphe(world.node_tree)
    fond = g.n("ShaderNodeBackground", 0, 0)
    g.valeur(fond, "Color", (0.6, 0.45, 0.36, 1.0))
    g.valeur(fond, "Strength", 0.55)
    sortie = g.n("ShaderNodeOutputWorld", 300, 0)
    g.lier(fond.outputs[0], sortie.inputs["Surface"])
    bpy.context.scene.world = world
    return world


# ---------- Fourmis ----------


def fourmi(numero_equipe):
    """La carapace brillante d'une équipe."""
    couleur = COULEURS_EQUIPES[numero_equipe % len(COULEURS_EQUIPES)]
    mat, g = _nouveau(f"Fourmi_equipe_{numero_equipe + 1}")
    bsdf, _ = _surface(g)
    g.valeur(bsdf, "Base Color", (*couleur, 1.0))
    g.valeur(bsdf, "Roughness", 0.32)
    g.valeur(bsdf, "Coat Weight", 0.6)
    g.valeur(bsdf, "Coat Roughness", 0.15)
    g.valeur(bsdf, "Subsurface Weight", 0.15)
    mat.diffuse_color = (*couleur, 1.0)
    return mat


def metal(nom, couleur, rugosite=0.3):
    """Un métal un peu usé (le canon et les boucles des fourmis)."""
    mat, g = _nouveau(nom)
    bsdf, _ = _surface(g)
    g.valeur(bsdf, "Base Color", (*couleur, 1.0))
    g.valeur(bsdf, "Metallic", 1.0)
    g.valeur(bsdf, "Roughness", rugosite)
    mat.diffuse_color = (*couleur, 1.0)
    return mat


def uni(nom, couleur, rugosite=0.4, emission=0.0):
    mat, g = _nouveau(nom)
    bsdf, _ = _surface(g)
    g.valeur(bsdf, "Base Color", (*couleur, 1.0))
    g.valeur(bsdf, "Roughness", rugosite)
    if emission:
        g.valeur(bsdf, "Emission Color", (*couleur, 1.0))
        g.valeur(bsdf, "Emission Strength", emission)
    mat.diffuse_color = (*couleur, 1.0)
    return mat


# ---------- Le monde miniature : lueurs, rosée, brume ----------


def lueur(nom, couleur, force=2.5):
    """Une matière qui brille doucement (champignons lumineux)."""
    mat, g = _nouveau(nom)
    bsdf, _ = _surface(g)
    g.valeur(bsdf, "Base Color", (*couleur, 1.0))
    g.valeur(bsdf, "Roughness", 0.35)
    g.valeur(bsdf, "Emission Color", (*couleur, 1.0))
    # Des taches plus vives sur le chapeau
    taches = g.bruit(-700, -200, _coords(g, -900, -200), 60.0, 3.0)
    g.lier(g.plage(-450, -200, taches.outputs["Fac"], 0.35, 0.7, force * 0.5, force * 1.4),
           bsdf.inputs["Emission Strength"])
    mat.diffuse_color = (*couleur, 1.0)
    return mat


def pierre_moussue():
    """Les pierres des grandes arches : grises et veinées, avec de la mousse sur le dessus."""
    mat, g = _nouveau("Pierre_moussue")
    bsdf, _ = _surface(g)
    coords = _coords(g)
    veines = g.bruit(-1100, 200, coords, 6.0, 6.0, 0.6)
    pierre = g.rampe(-900, 200, [(0.35, (0.16, 0.14, 0.12)), (0.55, (0.36, 0.33, 0.29)),
                                 (0.7, (0.5, 0.46, 0.4))])
    g.lier(veines.outputs["Fac"], pierre.inputs["Fac"])
    couleur, mousse = _mousse_sur_le_dessus(g, coords, pierre.outputs["Color"], 0.1, 0.55)
    g.lier(couleur, bsdf.inputs["Base Color"])
    g.lier(g.calcul(-200, -400, "ADD", g.calcul(-400, -400, "MULTIPLY", mousse, 0.2), 0.78),
           bsdf.inputs["Roughness"])
    _relief(g, bsdf, veines.outputs["Fac"], 0.7, 0.01)
    mat.diffuse_color = (0.36, 0.33, 0.29, 1.0)
    return mat


def lucioles():
    """De petits points lumineux qui clignotent chacun à son rythme."""
    mat, g = _nouveau("Lucioles")
    sortie = g.n("ShaderNodeOutputMaterial", 600, 0)
    lumiere = g.n("ShaderNodeEmission", 300, 0)
    g.valeur(lumiere, "Color", (1.0, 0.82, 0.32, 1.0))
    # Chaque luciole est à une place différente : le bruit 4D la fait clignoter à part
    position = g.n("ShaderNodeTexCoord", -700, 0).outputs["Object"]
    rythme = g.n("ShaderNodeTexNoise", -450, 0, noise_dimensions="4D")
    g.lier(position, rythme.inputs["Vector"])
    g.valeur(rythme, "Scale", 3.0)
    rythme.inputs["W"].driver_add("default_value").driver.expression = "frame / 30"
    g.lier(g.plage(-150, 0, rythme.outputs["Fac"], 0.42, 0.62, 0.2, 12.0), lumiere.inputs["Strength"])
    g.lier(lumiere.outputs[0], sortie.inputs["Surface"])
    mat.diffuse_color = (1.0, 0.82, 0.32, 1.0)
    return mat


def rosee():
    """Les gouttes de rosée : de l'eau claire comme du verre."""
    mat, g = _nouveau("Rosee")
    bsdf, _ = _surface(g)
    g.valeur(bsdf, "Base Color", (0.9, 0.97, 1.0, 1.0))
    g.valeur(bsdf, "Roughness", 0.02)
    g.valeur(bsdf, "Transmission Weight", 1.0)
    g.valeur(bsdf, "IOR", 1.33)
    mat.diffuse_color = (0.8, 0.9, 1.0, 0.6)
    return mat


def brume():
    """Une brume légère et dorée, plus épaisse au ras du sable (rayons de soleil sous les arches)."""
    mat, g = _nouveau("Brume")
    sortie = g.n("ShaderNodeOutputMaterial", 600, 0)
    volume = g.n("ShaderNodeVolumePrincipled", 300, 0)
    g.valeur(volume, "Color", (1.0, 0.9, 0.78, 1.0))
    g.valeur(volume, "Anisotropy", 0.55)  # la lumière traverse surtout vers l'avant : des rayons
    coords = g.n("ShaderNodeTexCoord", -900, 0).outputs["Generated"]
    xyz = g.n("ShaderNodeSeparateXYZ", -700, 0)
    g.lier(coords, xyz.inputs[0])
    bas = g.plage(-500, 0, xyz.outputs["Z"], 0.0, 1.0, 1.0, 0.0)
    nappes = g.bruit(-700, -250, coords, 3.0, 2.0)
    densite = g.calcul(-250, 0, "MULTIPLY", bas, g.plage(-450, -250, nappes.outputs["Fac"], 0.35, 0.7, 0.2, 1.0))
    g.lier(g.calcul(0, 0, "MULTIPLY", densite, 0.14), volume.inputs["Density"])
    g.lier(volume.outputs[0], sortie.inputs["Volume"])
    return mat


# ---------- Marécage ----------

# Couleur de l'eau selon le remplissage (comme dans tkinter) : bleu, olive à 75 %, brun-rouge plein
COULEURS_EAU = [(0.0, (0.024, 0.15, 0.43)), (0.5, (0.04, 0.2, 0.36)), (0.75, (0.19, 0.27, 0.027)), (1.0, (0.30, 0.045, 0.013))]


def eau_marecage(nom):
    """L'eau du marécage. Sa couleur suit la propriété "remplissage" de l'objet (0 à 1).

    La propriété est animée par la simulation enregistrée, ou réglée en direct.
    """
    mat, g = _nouveau(nom)
    bsdf, _ = _surface(g)
    remplissage = g.attribut(-900, 250, "remplissage", "OBJECT").outputs["Fac"]
    couleur = g.rampe(-650, 250, COULEURS_EAU)
    g.lier(remplissage, couleur.inputs["Fac"])
    g.lier(couleur.outputs["Color"], bsdf.inputs["Base Color"])
    g.valeur(bsdf, "Roughness", 0.16)
    g.valeur(bsdf, "Alpha", 0.62)  # assez transparente pour voir les chemins au fond
    coords = g.n("ShaderNodeTexCoord", -900, -300).outputs["Object"]
    rides = g.n("ShaderNodeTexNoise", -700, -300, noise_dimensions="4D")
    g.lier(coords, rides.inputs["Vector"])
    g.valeur(rides, "Scale", 9.0)
    rides.inputs["W"].driver_add("default_value").driver.expression = "frame / 70"
    _relief(g, bsdf, rides.outputs["Fac"], 0.15, 0.004)
    for reglage, valeur in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED")):
        if hasattr(mat, reglage):
            try:
                setattr(mat, reglage, valeur)
            except TypeError:
                pass
    mat.diffuse_color = (*COULEURS_EAU[0][1], 0.8)
    return mat


# ---------- Acide ----------


def nuage_acide(nom, forme_ronde):
    """Un volume vert dont l'opacité suit la propriété "acide" de l'objet (0 à 1).

    forme_ronde : le nuage s'estompe vers le bord de la sphère (salles). Les
    tunnels gardent la forme de leur tube.
    """
    mat, g = _nouveau(nom)
    volume = g.n("ShaderNodeVolumePrincipled", 600, 0)
    sortie = g.n("ShaderNodeOutputMaterial", 900, 0)
    g.lier(volume.outputs[0], sortie.inputs["Volume"])
    g.valeur(volume, "Color", (*VERT_ACIDE, 1.0))
    g.valeur(volume, "Emission Color", (0.35, 1.0, 0.08, 1.0))
    g.valeur(volume, "Anisotropy", 0.35)

    acide = g.attribut(-1200, 300, "acide", "OBJECT").outputs["Fac"]
    acide = g.calcul(-1000, 300, "MAXIMUM", acide, 0.0)
    # L'opacité augmente plus vite que le taux : 0,2 reste léger, 0,8 est épais
    epaisseur = g.calcul(-800, 300, "POWER", acide, 1.35)

    coords = g.n("ShaderNodeTexCoord", -1400, -200).outputs["Object"]
    tourbillon = g.n("ShaderNodeTexNoise", -1000, -200, noise_dimensions="4D")
    g.lier(coords, tourbillon.inputs["Vector"])
    g.valeur(tourbillon, "Scale", 3.2 if forme_ronde else 11.0)
    g.valeur(tourbillon, "Detail", 6.0)
    g.valeur(tourbillon, "Distortion", 1.2)
    # Le nuage tourbillonne : le temps fait avancer la quatrième dimension du bruit
    pilote = tourbillon.inputs["W"].driver_add("default_value").driver
    pilote.expression = "frame / 60"
    masque = g.plage(-800, -200, tourbillon.outputs["Fac"], 0.4, 0.78)

    if forme_ronde:
        distance = g.n("ShaderNodeVectorMath", -1000, -500, operation="LENGTH")
        g.lier(coords, distance.inputs[0])
        bord = g.plage(-800, -500, distance.outputs["Value"], 1.0, 0.45)
        masque = g.calcul(-600, -350, "MULTIPLY", masque, bord)

    densite = g.calcul(-400, 100, "MULTIPLY", epaisseur, masque)
    g.lier(g.calcul(-200, 100, "MULTIPLY", densite, 22.0), volume.inputs["Density"])
    g.lier(g.calcul(-200, -100, "MULTIPLY", densite, 0.5), volume.inputs["Emission Strength"])
    mat.diffuse_color = (*VERT_ACIDE, 0.3)
    return mat


# ---------- Phéromones ----------


def piste():
    """La trace lumineuse des phéromones au fond d'un chemin.

    Lit deux propriétés de l'objet : "ph_nourriture" (doré : le chemin vers la
    nourriture) et "ph_deplacement" (bleu : les fourmis qui partent chercher).
    """
    mat, g = _nouveau("Piste_pheromones")
    sortie = g.n("ShaderNodeOutputMaterial", 1000, 0)
    nourriture = g.calcul(-1000, 200, "MAXIMUM", g.attribut(-1200, 200, "ph_nourriture", "OBJECT").outputs["Fac"], 0.0)
    deplacement = g.calcul(-1000, 0, "MAXIMUM", g.attribut(-1200, 0, "ph_deplacement", "OBJECT").outputs["Fac"], 0.0)
    total = g.calcul(-800, 100, "ADD", nourriture, deplacement)
    part = g.calcul(-600, 250, "DIVIDE", nourriture, g.calcul(-800, 300, "MAXIMUM", total, 0.0001))
    couleur = g.melange(-400, 250, part, (0.05, 0.35, 1.0), (1.0, 0.42, 0.02))
    # Beaucoup de phéromones : la trace brille fort, puis elle sature doucement
    eclat = g.calcul(-400, 0, "SUBTRACT", 1.0, g.calcul(-600, 0, "EXPONENT", g.calcul(-800, -100, "MULTIPLY", total, -0.6)))
    travers = g.attribut(-800, -300, "travers").outputs["Fac"]
    bord = g.plage(-600, -300, travers, 1.0, 0.2)
    lumiere = g.n("ShaderNodeEmission", -100, 200)
    g.lier(couleur, lumiere.inputs["Color"])
    g.lier(g.calcul(-200, 0, "MULTIPLY", eclat, 1.0), lumiere.inputs["Strength"])
    transparent = g.n("ShaderNodeBsdfTransparent", -100, -100)
    mix = g.n("ShaderNodeMixShader", 300, 0)
    # Sur le sable, la trace reste à moitié transparente : on voit le chemin dessous
    g.lier(g.calcul(100, -250, "MULTIPLY", g.calcul(-100, -350, "MULTIPLY", eclat, bord), 0.5), mix.inputs["Fac"])
    g.lier(transparent.outputs[0], mix.inputs[1])
    g.lier(lumiere.outputs[0], mix.inputs[2])
    g.lier(mix.outputs[0], sortie.inputs["Surface"])
    for nom, valeur in (("surface_render_method", "BLENDED"), ("use_backface_culling", True)):
        if hasattr(mat, nom):
            setattr(mat, nom, valeur)
    mat.diffuse_color = (1.0, 0.7, 0.2, 0.5)
    return mat


# ---------- Le ciel ----------

# Le soleil de la prairie vient de l'arrière gauche, assez bas : l'herbe s'illumine
SOLEIL_ELEVATION = 35.0  # degrés au-dessus de l'horizon
SOLEIL_AZIMUT = -143.0  # degrés (même convention que la texture de ciel de Blender)


def monde():
    """Un vrai ciel calculé par Blender, avec le soleil au même endroit que la lampe."""
    import math

    world = bpy.data.worlds.get(PREFIXE + "Ciel") or bpy.data.worlds.new(PREFIXE + "Ciel")
    try:
        world.use_nodes = True
    except AttributeError:
        pass
    g = Graphe(world.node_tree)
    fond = g.n("ShaderNodeBackground", 0, 0)
    sortie = g.n("ShaderNodeOutputWorld", 300, 0)
    g.lier(fond.outputs[0], sortie.inputs["Surface"])
    try:
        ciel = g.n("ShaderNodeTexSky", -300, 0)
        ciel.sky_type = "MULTIPLE_SCATTERING"
        ciel.sun_elevation = math.radians(SOLEIL_ELEVATION)
        ciel.sun_rotation = math.radians(SOLEIL_AZIMUT)
        ciel.sun_disc = True
        ciel.air_density = 1.0
        ciel.aerosol_density = 1.6  # un air un peu laiteux, comme en fin d'après-midi
        g.lier(ciel.outputs[0], fond.inputs["Color"])
        g.valeur(fond, "Strength", 0.13)
    except (AttributeError, TypeError, RuntimeError):
        g.valeur(fond, "Color", (0.5, 0.62, 0.78, 1.0))
        g.valeur(fond, "Strength", 0.8)
    bpy.context.scene.world = world
    return world
