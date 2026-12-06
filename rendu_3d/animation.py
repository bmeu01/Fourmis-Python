"""Les fourmis, l'acide, les phéromones et la nourriture, animés d'après la simulation.

Les mêmes fonctions servent à l'animation enregistrée (images clés) et au mode
« en direct », où le moteur du projet tourne pendant qu'on regarde.
"""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from rendu_3d import fourmis_debout, materiaux
from rendu_3d.construction import _angle_libre, ruban_le_long, tube_le_long
from rendu_3d.outils_blender import (
    PREFIXE,
    ajouter_attribut,
    cles_aux_changements,
    courbe,
    gabarit_sphere,
    maillage,
    objet,
)

TAILLES = {"VOLEUSE": 1.08, "GUERRIERE": 1.15, "POMPIER": 1.3}  # par rapport à une exploratrice
# Une vraie fourmi serait invisible à l'échelle du plateau : on l'agrandit
ECHELLE_FOURMI = 1.6
Z_FOURMI = 0.001  # au-dessus du sable
ECART_LIBRE = math.radians(55)  # autour du nid, ce côté reste à la reine et aux œufs


# ---------- Le modèle de fourmi ----------


def maillage_fourmi(type_fourmi, materiaux_):
    """Une fourmi d'environ 8 cm de long (une salle mesure environ 70 cm de large).

    Emplacement 0 : la carapace (couleur de l'équipe), 1 : les yeux, 2 : le casque.
    """
    bm = bmesh.new()
    grosse_tete = 1.35 if type_fourmi == "GUERRIERE" else 1.0

    def colorer(resultat, emplacement):
        faces = {f for v in resultat["verts"] for f in v.link_faces}
        for face in faces:
            face.material_index = emplacement

    def ellipsoide(centre, rayons, emplacement=0, segments=12):
        matrice = Matrix.Translation(centre) @ Matrix.Diagonal((*rayons, 1.0))
        colorer(bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=8, radius=1.0,
                                          matrix=matrice), emplacement)

    def membre(a, b, r1, r2, emplacement=0):
        a, b = Vector(a), Vector(b)
        direction = b - a
        tourne = direction.to_track_quat("Z", "Y").to_matrix().to_4x4()
        matrice = Matrix.Translation((a + b) / 2) @ tourne
        colorer(bmesh.ops.create_cone(bm, cap_ends=True, segments=5, radius1=r1, radius2=r2,
                                      depth=direction.length, matrix=matrice), emplacement)

    gros_ventre = 1.6 if type_fourmi == "REINE" else 1.0
    ellipsoide((-0.016 * gros_ventre, 0, 0.009), (0.0125 * gros_ventre, 0.0088 * gros_ventre ** 0.7,
                                                  0.0078 * gros_ventre ** 0.7))  # abdomen
    ellipsoide((-0.0048, 0, 0.0085), (0.0025, 0.002, 0.0028), segments=8)  # pétiole
    ellipsoide((0.0025, 0, 0.0088), (0.0078, 0.0042, 0.0045))  # thorax
    tete = 0.012 + 0.0055 * grosse_tete
    ellipsoide((tete, 0, 0.0098), (0.0055 * grosse_tete, 0.0052 * grosse_tete, 0.0045 * grosse_tete))
    avant = tete + 0.0055 * grosse_tete
    for cote in (-1, 1):
        ellipsoide((tete + 0.002, cote * 0.0044 * grosse_tete, 0.0108), (0.0016, 0.0012, 0.0014), 1, 8)
        base = (avant - 0.001, cote * 0.0022 * grosse_tete, 0.0085)
        pointe = (avant + 0.0042 * grosse_tete, cote * 0.0006, 0.0076)
        membre(base, pointe, 0.0009 * grosse_tete, 0.0003)  # mandibule
        coude = (tete + 0.005, cote * 0.0058, 0.0195)
        membre((tete + 0.003, cote * 0.0018, 0.0122), coude, 0.00055, 0.0005)  # antenne
        membre(coude, (tete + 0.0125, cote * 0.0085, 0.0165), 0.0005, 0.0003)
        for attache, genou, pied in ((0.0055, 0.004, 0.011), (0.0025, 0.0, 0.0005),
                                     (-0.0005, -0.004, -0.012)):
            hanche = (attache, cote * 0.0035, 0.0075)
            articulation = (attache + genou, cote * 0.0105, 0.013)
            membre(hanche, articulation, 0.0008, 0.0006)  # cuisse
            membre(articulation, (attache + pied, cote * 0.0165, 0.0004), 0.0006, 0.0003)
        if type_fourmi == "REINE":  # les ailes de la reine
            aile = bmesh.ops.create_circle(bm, cap_ends=True, segments=10, radius=1.0, matrix=(
                Matrix.Translation((-0.012, cote * 0.012, 0.016)) @ Matrix.Rotation(cote * 0.25, 4, "Z")
                @ Matrix.Diagonal((0.02, 0.007, 1.0, 1.0))))
            colorer(aile, 1)

    if type_fourmi == "POMPIER":
        ellipsoide((tete, 0, 0.0122), (0.0062, 0.006, 0.0036), 2)  # casque jaune

    echelle = TAILLES.get(type_fourmi, 1.0) * ECHELLE_FOURMI
    bmesh.ops.scale(bm, vec=(echelle,) * 3, verts=bm.verts)
    for face in bm.faces:
        face.smooth = True
    me = bpy.data.meshes.new(PREFIXE + f"Fourmi_{type_fourmi.lower()}")
    bm.to_mesh(me)
    bm.free()
    for mat in materiaux_:
        me.materials.append(mat)
    return me


# ---------- D'un état de la simulation à une position ----------


def angle_libre(salle):
    """Le côté de la salle sans tunnel (calculé une seule fois par salle)."""
    if getattr(salle, "_angle_libre", None) is None:
        salle._angle_libre = _angle_libre(salle)
    return salle._angle_libre


class Pose:
    """Se souvient de ce qu'il faut pour placer une fourmi d'une image à la suivante."""

    def __init__(self, numero):
        rng = np.random.default_rng(numero)
        self.numero = numero
        self.voie = (numero % 3) - 1  # les fourmis marchent sur trois files
        self.angle_place = rng.uniform(0, 2 * np.pi)
        self.distance_place = rng.uniform(0.0, 1.0)
        self.cap = rng.uniform(0, 2 * np.pi)
        self.xy = None

    def placer(self, etat, dispo):
        """Renvoie (x, y, cap, visible, vivante, porte) pour un état enregistré.

        etat : ["A", arête, noeud d'origine, progression, vivante, porte]
               ["N", noeud, attend, vivante, porte] ou None (absente).
        """
        position = None
        vivante = porte = False
        if etat is not None and etat[0] == "A":
            _, id_arete, id_origine, progression, vivante, porte = etat
            tunnel = dispo.tunnels_par_id.get(id_arete)
            if tunnel is not None:
                depuis_depart = id_origine == tunnel.depart.id
                s = progression if depuis_depart else 1.0 - progression
                point, direction = tunnel.point(s)
                if not depuis_depart:
                    direction = -direction
                direction = direction / (float(np.hypot(*direction)) or 1.0)
                normale = np.array([-direction[1], direction[0]])
                # Au bout du tunnel, la fourmi rejoint le milieu de sa file en douceur
                file = self.voie * 0.45 * tunnel.demi_largeur * min(1.0, 4.0 * min(s, 1.0 - s) + 0.25)
                position = point + normale * file
                self.cap = math.atan2(direction[1], direction[0])
        elif etat is not None:
            _, id_salle, attend, vivante, porte = etat
            salle = dispo.salles_par_id.get(id_salle)
            if salle is not None:
                if attend:
                    # En attente au nid : autour de l'entrée, tête vers l'extérieur,
                    # sans marcher sur la reine ni sur les œufs
                    angle = angle_libre(salle) + ECART_LIBRE + (self.numero * 2.4) % (2 * np.pi - 2 * ECART_LIBRE)
                    rayon = salle.rayon * (0.3 + 0.24 * ((self.numero * 0.618) % 1.0))
                    position = salle.point + rayon * np.array([math.cos(angle), math.sin(angle)])
                    self.cap = angle
                else:
                    # Dans une salle de nourriture, les fourmis tournent autour du tas
                    debut = 0.65 if salle.type == "NOURRITURE" else 0.15
                    distance = salle.rayon_fond * (debut + (0.92 - debut) * self.distance_place)
                    position = salle.point + distance * np.array(
                        [math.cos(self.angle_place), math.sin(self.angle_place)])
        if position is None:
            xy = self.xy if self.xy is not None else np.zeros(2)
            return xy[0], xy[1], self.cap, False, False, False
        self.xy = position
        return position[0], position[1], self.cap, True, bool(vivante), bool(porte)


def trajectoire(numero, infos, dispo, relief, nombre_images):
    """Calcule position, orientation et visibilité d'une fourmi à chaque image."""
    pose = Pose(numero)
    etats = infos["etats"]
    resultat = np.zeros((nombre_images, 6))
    for i in range(nombre_images):
        etat = etats[i] if i < len(etats) else None
        resultat[i] = pose.placer(etat, dispo)
    x, y, cap, visible, vivante, porte = resultat.T

    # Un léger lissage efface les petits sauts entre un tunnel et une salle
    noyau = np.array([1, 2, 3, 2, 1], dtype=float)
    for valeurs in (x, y):
        lisse = np.convolve(np.pad(valeurs, 2, mode="edge"), noyau / noyau.sum(), mode="valid")
        valeurs[:] = np.where(visible > 0, lisse, valeurs)
    dos = np.where(vivante > 0, 0.0, 1.0) * visible
    pas, marche = fourmis_debout.phase_de_marche(x, y, visible)
    return {
        "x": x, "y": y, "z": relief.hauteur(x, y) + Z_FOURMI + dos * fourmis_debout.HAUTEUR_MORTE,
        # Morte, elle tombe en arrière, couchée sur le dos
        "cap": np.unwrap(cap), "dos": -dos * np.pi / 2, "visible": visible, "porte": porte,
        "pas": pas, "marche": marche * (1 - dos),
    }


def numeros_equipes(dispo):
    equipes = {}
    for salle in dispo.salles:
        if salle.type == "NID":
            equipes[salle.id] = len(equipes)
    return equipes


def creer_fourmis(liste, dispo, col):
    """Crée un objet par fourmi : [(type, id du nid), ...] -> [objets]."""
    equipes = numeros_equipes(dispo)
    equipement = fourmis_debout.materiaux_equipement()
    sommets, triangles = gabarit_sphere(1)
    graine_me = maillage("Graine_portee", sommets * np.array([0.011, 0.008, 0.007]), triangles)
    graine_me.materials.append(materiaux.uni("Graine_portee", (0.85, 0.8, 0.68), 0.45))
    maillages = {}
    objets = []
    for numero, (type_fourmi, id_nid) in enumerate(liste):
        equipe = equipes.get(id_nid, 0)
        corps = materiaux.fourmi(equipe)
        if type_fourmi not in maillages:
            maillages[type_fourmi] = fourmis_debout.pieces(type_fourmi, [corps] + equipement)
        fourmi = fourmis_debout.creer(f"Fourmi_{numero + 1:03d}_{type_fourmi.lower()}", type_fourmi,
                                      maillages[type_fourmi], corps, col)
        fourmi["equipe"] = equipe + 1
        fourmi["type"] = type_fourmi
        # La graine portée est tenue au-dessus de la tête
        graine = objet(PREFIXE + f"Graine_portee_{numero + 1:03d}", graine_me, col)
        graine.parent = fourmi
        taille = fourmis_debout.TAILLES.get(type_fourmi, 1.0)
        graine.location = (0.008 * taille, 0.0, 0.142 * taille)
        fourmi["graine"] = graine.name
        objets.append(fourmi)
    return objets


def animer_fourmis(enreg, dispo, relief, col):
    nombre = enreg["nombre_images"]
    images = np.arange(1, nombre + 1)
    liste = [(infos["type"], infos["equipe"]) for infos in enreg["fourmis"]]
    for numero, (fourmi, infos) in enumerate(zip(creer_fourmis(liste, dispo, col), enreg["fourmis"])):
        t = trajectoire(numero, infos, dispo, relief, nombre)
        for index, cle in enumerate(("x", "y", "z")):
            courbe(fourmi, "location", index, images, t[cle])
        courbe(fourmi, "rotation_euler", 1, images, t["dos"])
        courbe(fourmi, "rotation_euler", 2, images, t["cap"])
        courbe(fourmi, '["pas"]', 0, images, t["pas"])
        courbe(fourmi, '["marche"]', 0, images, t["marche"])
        cles, valeurs = cles_aux_changements(t["visible"], transition=0)
        for index in range(3):
            courbe(fourmi, "scale", index, np.array(cles) + 1, valeurs, "CONSTANT")
        graine = bpy.data.objects[fourmi["graine"]]
        cles, valeurs = cles_aux_changements(t["porte"], transition=0)
        for index in range(3):
            courbe(graine, "scale", index, np.array(cles) + 1, valeurs, "CONSTANT")


def placer_cameras(enreg, dispo, col):
    """Crée une caméra qui suit l'exploratrice qui reste visible le plus longtemps."""
    fourmis = [o for o in col.objects if o.name.startswith(PREFIXE + "Fourmi_")]
    duree = {}
    for numero, infos in enumerate(enreg["fourmis"]):
        if infos["type"] == "EXPLORATRICE":
            duree[numero] = sum(1 for e in infos["etats"] if e is not None and e[-1])
    if not duree or not fourmis:
        return
    meilleure = max(duree, key=duree.get)
    fourmi = next((o for o in fourmis if o.name.startswith(PREFIXE + f"Fourmi_{meilleure + 1:03d}")), None)
    if fourmi is None:
        return
    donnees = bpy.data.cameras.new(PREFIXE + "Camera_suivi")
    donnees.lens = 30
    donnees.dof.use_dof = True
    donnees.dof.aperture_fstop = 5.6
    donnees.dof.focus_object = fourmi
    donnees.clip_end = 400
    suivi = bpy.data.objects.new(PREFIXE + "Camera_suivi", donnees)
    autre = bpy.data.objects.get(PREFIXE + "Camera")
    (autre.users_collection[0] if autre is not None else col).objects.link(suivi)
    donnees.lens = 24
    suivi.location = (0.0, -0.4, 0.22)  # à hauteur de fourmi, juste derrière
    position = suivi.constraints.new("COPY_LOCATION")
    position.target = fourmi
    position.use_offset = True
    regard = suivi.constraints.new("TRACK_TO")
    regard.target = fourmi
    regard.track_axis = "TRACK_NEGATIVE_Z"
    regard.up_axis = "UP_Y"


# ---------- Le nuage d'acide ----------


APLATI = 0.42  # le nuage d'une salle est un dôme posé au fond du creux


def _echelle_nuage(nuage, facteur):
    """L'échelle (x, y, z) du dôme d'une salle pour un facteur de gonflement."""
    r = nuage["rayon"] * facteur
    return (r, r, r * nuage.get("aplati", 1.0))


def creer_nuage_salle(salle, col, relief, lumiere=True):
    mat = materiaux.nuage_acide("Nuage_acide_salle", True)
    sphere = bpy.data.meshes.get(PREFIXE + "Nuage_sphere")
    if sphere is None:
        sphere = maillage("Nuage_sphere", *gabarit_sphere(3))
        sphere.materials.append(mat)
    nuage = objet(PREFIXE + f"Acide_salle_{salle.id[-4:]}", sphere, col)
    fond = float(relief.hauteur(salle.x, salle.y))
    nuage.location = (salle.x, salle.y, fond)
    nuage["acide"] = 0.0
    nuage["rayon"] = salle.rayon * 0.95
    nuage["aplati"] = APLATI
    nuage.scale = _echelle_nuage(nuage, 1.0)
    nuage["id_graphe"] = salle.id
    if lumiere:
        # Une lueur verte éclaire le sable de la salle
        donnees = bpy.data.lights.new(PREFIXE + f"Lueur_{salle.id[-4:]}", "POINT")
        donnees.color = materiaux.VERT_ACIDE
        donnees.shadow_soft_size = salle.rayon * 0.5
        donnees.energy = 0.0
        try:
            donnees.use_shadow = False
        except AttributeError:
            pass
        lueur = objet(PREFIXE + f"Lueur_{salle.id[-4:]}", donnees, col)
        lueur.location = (salle.x, salle.y, fond + 0.12)
        nuage["lueur"] = lueur.name
    return nuage


def creer_nuage_tunnel(tunnel, col, relief):
    chemin = tunnel.chemin_hors_salles(0.75)
    if chemin is None:
        return None
    chemin = chemin[:: max(1, len(chemin) // 30)]
    # Un tube couché au fond du chemin : sa moitié haute dépasse du sable
    fond = relief.hauteur(chemin[:, 0], chemin[:, 1])
    me = maillage(f"Acide_tunnel_{tunnel.id[-4:]}",
                  *tube_le_long(chemin, tunnel.demi_largeur * 1.5, fond, 12, ferme=True))
    me.materials.append(materiaux.nuage_acide("Nuage_acide_tunnel", False))
    nuage = objet(PREFIXE + f"Acide_tunnel_{tunnel.id[-4:]}", me, col)
    nuage["acide"] = 0.0
    nuage["id_graphe"] = tunnel.id
    return nuage


def regler_nuage(nuage, acide):
    """Mode direct : met le nuage (et sa lueur) au niveau d'acide donné."""
    acide = float(np.clip(acide, 0.0, 1.0))
    nuage["acide"] = acide
    if "rayon" in nuage:
        nuage.scale = _echelle_nuage(nuage, 0.88 + 0.12 * acide)
    lueur = bpy.data.objects.get(nuage.get("lueur", ""))
    if lueur is not None:
        lueur.data.energy = acide ** 1.3 * 6.0
    nuage.update_tag()


def _animer_acide(obj, valeurs):
    cles, niveaux = cles_aux_changements(np.clip(valeurs, 0.0, 1.0))
    images = np.array(cles) + 1
    courbe(obj, '["acide"]', 0, images, niveaux)
    if "rayon" in obj:
        # Le nuage gonfle un peu quand il s'épaissit, sans sortir de la salle
        facteur = obj["rayon"] * (0.88 + 0.12 * np.array(niveaux))
        for index, aplati in enumerate((1.0, 1.0, obj.get("aplati", 1.0))):
            courbe(obj, "scale", index, images, facteur * aplati)
    lueur = bpy.data.objects.get(obj.get("lueur", ""))
    if lueur is not None:
        courbe(lueur.data, "energy", 0, images, np.array(niveaux) ** 1.3 * 6.0)


def animer_acide(enreg, dispo, relief, col):
    """Un nuage par salle ou tunnel que l'acide touche pendant la simulation."""
    lueurs = 0
    for id_salle, valeurs in enreg["acide_noeuds"].items():
        salle = dispo.salles_par_id.get(id_salle)
        if salle is None:
            continue
        nuage = creer_nuage_salle(salle, col, relief, lumiere=lueurs < 32)
        lueurs += 1
        _animer_acide(nuage, valeurs)
    for id_tunnel, valeurs in enreg["acide_aretes"].items():
        tunnel = dispo.tunnels_par_id.get(id_tunnel)
        nuage = creer_nuage_tunnel(tunnel, col, relief) if tunnel is not None else None
        if nuage is not None:
            _animer_acide(nuage, valeurs)


# ---------- Les phéromones ----------


def creer_pistes(dispo, relief, col):
    """Une trace lumineuse au fond de chaque chemin, éteinte au départ. Renvoie {id: objet}."""
    mat = materiaux.piste()
    pistes = {}
    for tunnel in dispo.tunnels:
        # La trace s'arrête au milieu du fond des salles (pas sur le tas de graines)
        chemin = tunnel.chemin_hors_salles(0.5)
        if chemin is None:
            chemin = tunnel.chemin
        chemin = np.vstack([chemin[:: max(1, len(chemin) // 60)], chemin[-1:]])
        z = relief.hauteur(chemin[:, 0], chemin[:, 1]) + 0.004
        sommets, triangles, travers = ruban_le_long(chemin, tunnel.demi_largeur * 0.35, z)
        me = maillage(f"Piste_{tunnel.id[-4:]}", sommets, triangles)
        ajouter_attribut(me, "travers", travers)
        me.materials.append(mat)
        piste = objet(PREFIXE + f"Piste_{tunnel.id[-4:]}", me, col)
        piste["ph_nourriture"] = 0.0
        piste["ph_deplacement"] = 0.0
        piste["id_graphe"] = tunnel.id
        piste.visible_shadow = False
        pistes[tunnel.id] = piste
    return pistes


def animer_pheromones(enreg, pistes):
    for id_tunnel, (nourriture, deplacement) in enreg.get("pheromones", {}).items():
        piste = pistes.get(id_tunnel)
        if piste is None:
            continue
        for cle, valeurs in (('["ph_nourriture"]', nourriture), ('["ph_deplacement"]', deplacement)):
            # Une clé toutes les 6 images suffit : l'odeur change lentement
            valeurs = np.asarray(valeurs, dtype=float)
            images = np.arange(0, len(valeurs), 6)
            courbe(piste, cle, 0, images + 1, valeurs[images])


# ---------- La nourriture ----------


def animer_nourriture(enreg, tas):
    """Le tas de graines rétrécit quand les fourmis se servent."""
    for id_salle, valeurs in enreg["nourriture"].items():
        objet_tas = tas.get(id_salle)
        if objet_tas is None or not valeurs or max(valeurs) <= 0:
            continue
        depart = max(valeurs[0], 1e-6)
        objet_tas["quantite_depart"] = depart
        part = np.sqrt(np.clip(np.array(valeurs) / depart, 0.0, 1.0))
        cles, niveaux = cles_aux_changements(part, transition=6)
        for index in range(3):
            courbe(objet_tas, "scale", index, np.array(cles) + 1, niveaux)
