"""Les fourmis qui marchent debout, sur deux pattes, avec quatre bras.

Chaque fourmi est un objet "corps" avec quatre enfants qui bougent : les deux
jambes et les deux bras du haut. Ils se balancent d'après deux propriétés du
corps : "pas" (la phase du pas, qui avance avec la distance parcourue) et
"marche" (0 à l'arrêt, 1 en marche). Le même réglage sert à l'animation
enregistrée et au mode en direct.

- exploratrice : une fourmi toute simple ;
- pompier : un masque à gaz, et sur le dos un réservoir avec un canon qui aspire l'acide ;
- guerrière : un casque militaire et des grenades attachées sur le dos.
"""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from rendu_3d import materiaux
from rendu_3d.outils_blender import PREFIXE, objet

# Emplacements de matériaux
CORPS, NOIR, JAUNE, METAL, KAKI, LUEUR = range(6)

TAILLES = {"EXPLORATRICE": 1.0, "VOLEUSE": 1.04, "GUERRIERE": 1.08, "POMPIER": 1.15}
FOULEE = 0.075  # mètres parcourus pendant un pas complet (gauche + droite)
JAMBE = 0.6  # balancement des jambes, en radians
BRAS = 0.45
HAUTEUR_MORTE = 0.028  # une fourmi morte est couchée sur le dos


class Sculpteur:
    """Assemble des formes simples (ellipsoïdes, membres, objets tournés) dans un maillage."""

    def __init__(self, echelle=1.0):
        self.bm = bmesh.new()
        self.echelle = echelle

    def _colorer(self, verts, emplacement):
        for face in {f for v in verts for f in v.link_faces}:
            face.material_index = emplacement

    def ellipsoide(self, centre, rayons, emplacement=CORPS, segments=14, inclinaison=0.0):
        matrice = (Matrix.Translation(centre) @ Matrix.Rotation(inclinaison, 4, "Y")
                   @ Matrix.Diagonal((*rayons, 1.0)))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=segments, v_segments=max(6, segments * 2 // 3),
                                        radius=1.0, matrix=matrice)
        self._colorer(res["verts"], emplacement)

    def membre(self, points, rayons, emplacement=CORPS, segments=7):
        """Une suite de cylindres effilés, avec une boule à chaque articulation."""
        for (a, b), (r1, r2) in zip(zip(points[:-1], points[1:]), zip(rayons[:-1], rayons[1:])):
            a, b = Vector(a), Vector(b)
            direction = b - a
            tourne = direction.to_track_quat("Z", "Y").to_matrix().to_4x4()
            res = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=segments, radius1=r1, radius2=r2,
                                        depth=direction.length, matrix=Matrix.Translation((a + b) / 2) @ tourne)
            self._colorer(res["verts"], emplacement)
        for p, r in zip(points[1:-1], rayons[1:-1]):
            self.ellipsoide(p, (r * 1.05,) * 3, emplacement, 8)

    def tourne(self, profil, base, axe, emplacement, segments=18):
        """Un objet tourné autour d'un axe : profil = [(rayon, hauteur), ...]."""
        rotation = Vector((0, 0, 1)).rotation_difference(Vector(axe).normalized())
        verts = []
        anneaux = []
        for r, h in profil:
            anneau = []
            for k in range(segments):
                a = 2 * math.pi * k / segments
                p = rotation @ Vector((r * math.cos(a), r * math.sin(a), h)) + Vector(base)
                v = self.bm.verts.new(p)
                anneau.append(v)
                verts.append(v)
            anneaux.append(anneau)
        for bas, haut in zip(anneaux[:-1], anneaux[1:]):
            for k in range(segments):
                j = (k + 1) % segments
                try:
                    self.bm.faces.new((bas[k], bas[j], haut[j], haut[k]))
                except ValueError:
                    pass
        self._colorer(verts, emplacement)

    def maillage(self, nom, materiaux_):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-6)
        bmesh.ops.scale(self.bm, vec=(self.echelle,) * 3, verts=self.bm.verts)
        for face in self.bm.faces:
            face.smooth = True
        me = bpy.data.meshes.new(PREFIXE + nom)
        self.bm.to_mesh(me)
        self.bm.free()
        for mat in materiaux_:
            me.materials.append(mat)
        return me


# ---------- Les morceaux de la fourmi (en mètres, l'avant vers +x, les pieds en z = 0) ----------

EPAULE = (0.004, 0.0095, 0.093)  # bras du haut (y : côté gauche)
HANCHE = (-0.004, 0.0075, 0.058)


def _corps(s, type_fourmi):
    grosse_tete = 1.15 if type_fourmi == "GUERRIERE" else 1.0
    s.ellipsoide((-0.027, 0, 0.06), (0.024, 0.017, 0.019), inclinaison=-0.35)  # abdomen, en arrière
    s.ellipsoide((-0.007, 0, 0.065), (0.0055, 0.0045, 0.005), segments=8)  # pétiole
    s.ellipsoide((0.002, 0, 0.083), (0.0105, 0.0095, 0.02), inclinaison=0.15)  # thorax, bien droit
    s.ellipsoide((0.007, 0, 0.103), (0.0045, 0.004, 0.005), segments=8)  # cou
    tete = (0.012, 0, 0.116)
    g = grosse_tete
    s.ellipsoide(tete, (0.015 * g, 0.0125 * g, 0.0135 * g))
    for cote in (-1, 1):
        if type_fourmi != "POMPIER":  # le pompier a des lunettes à la place
            s.ellipsoide((0.012 + 0.0105 * g, cote * 0.0085 * g, 0.12), (0.004, 0.0035, 0.0045), NOIR, 10)
        # Mandibules (plus grosses chez la guerrière)
        m = 1.5 if type_fourmi == "GUERRIERE" else 1.0
        s.membre([(0.012 + 0.012 * g, cote * 0.004, 0.108), (0.012 + 0.012 * g + 0.007 * m, cote * 0.0012, 0.104)],
                 [0.0016 * m, 0.0005], CORPS, 6)
        # Antennes coudées
        s.membre([(0.016, cote * 0.004, 0.126), (0.02, cote * 0.011, 0.146), (0.034, cote * 0.017, 0.152)],
                 [0.0009, 0.0008, 0.0005], CORPS, 5)
        # Les bras du bas, fixes, mains en avant
        s.membre([(0.004, cote * 0.009, 0.077), (0.006, cote * 0.019, 0.066), (0.016, cote * 0.017, 0.058)],
                 [0.0019, 0.0016, 0.0013], CORPS, 6)
        s.ellipsoide((0.018, cote * 0.017, 0.057), (0.0024,) * 3, CORPS, 8)
    if type_fourmi == "POMPIER":
        _equipement_pompier(s)
    elif type_fourmi == "GUERRIERE":
        _equipement_guerriere(s, g)


def _equipement_pompier(s):
    # Masque à gaz : un groin en caoutchouc, une cartouche filtrante et deux lunettes rondes
    s.tourne([(0.0085, 0.0), (0.0082, 0.005), (0.0062, 0.011), (0.0, 0.0115)], (0.019, 0, 0.11), (1, 0, -0.25), NOIR)
    s.tourne([(0.0062, 0.0), (0.0064, 0.009), (0.0048, 0.0105), (0.0, 0.0108)], (0.029, 0, 0.107), (1, 0, -0.35), METAL)
    for cote in (-1, 1):
        s.tourne([(0.0066, 0.0), (0.0066, 0.002), (0.0052, 0.0025), (0.0, 0.0027)],
                 (0.022, cote * 0.0075, 0.121), (1, cote * 0.35, 0.1), METAL, 16)
        s.ellipsoide((0.0245, cote * 0.0083, 0.1215), (0.0012, 0.0048, 0.0048), NOIR, 12)  # le verre
        s.membre([(0.02, cote * 0.0115, 0.121), (0.008, cote * 0.0135, 0.123), (-0.002, cote * 0.006, 0.124)],
                 [0.0011, 0.0011, 0.0011], NOIR, 5)  # la sangle
    # Le réservoir d'acide aspiré, jaune, sur le dos
    s.tourne([(0.0, 0.0), (0.0085, 0.0008), (0.0098, 0.004), (0.0098, 0.031), (0.0085, 0.0345), (0.0, 0.0355)],
             (-0.021, 0, 0.068), (0, 0, 1), JAUNE, 20)
    for h in (0.075, 0.093):
        s.tourne([(0.0101, 0.0), (0.0101, 0.0018)], (-0.021, 0, h), (0, 0, 1), METAL, 20)
    s.ellipsoide((-0.0215, 0.0094, 0.084), (0.0028, 0.0009, 0.006), LUEUR, 12)  # on voit l'acide dedans
    for cote in (-1, 1):  # les bretelles
        s.membre([(0.006, cote * 0.009, 0.099), (0.0, cote * 0.011, 0.1), (-0.014, cote * 0.008, 0.096)],
                 [0.0012, 0.0012, 0.0012], NOIR, 5)
    # Le canon aspirateur : un tuyau qui passe par-dessus l'épaule, puis un embout évasé
    # (sur l'épaule gauche, bien à côté de la tête)
    s.membre([(-0.021, 0.003, 0.103), (-0.017, 0.016, 0.112), (-0.006, 0.024, 0.11), (0.004, 0.025, 0.106)],
             [0.0032, 0.0032, 0.0032, 0.0032], METAL, 8)
    s.tourne([(0.0038, 0.0), (0.0038, 0.014), (0.0068, 0.022), (0.0076, 0.024)], (0.004, 0.025, 0.106),
             (1, 0, -0.15), METAL, 18)
    s.ellipsoide((0.0275, 0.025, 0.1025), (0.0006, 0.0064, 0.0064), NOIR, 14)  # le trou de l'aspirateur
    s.ellipsoide((0.0272, 0.025, 0.1025), (0.0006, 0.0072, 0.0072), LUEUR, 14)


def _equipement_guerriere(s, g):
    # Le casque militaire, kaki, avec un petit rebord et une jugulaire
    base = 0.116 + 0.0015
    s.tourne([(0.0225 * g, -0.0012), (0.0228 * g, 0.0004), (0.0185 * g, 0.0022), (0.0186 * g, 0.006),
              (0.0158 * g, 0.0115), (0.0095 * g, 0.0158), (0.0, 0.0172 * g)], (0.011, 0, base), (0, 0, 1), KAKI, 24)
    for cote in (-1, 1):
        s.membre([(0.012, cote * 0.0175, base), (0.02, cote * 0.009, 0.103), (0.022, 0, 0.1)],
                 [0.001, 0.001, 0.001], NOIR, 5)
    # Une cartouchière en travers de la poitrine
    s.membre([(0.006, 0.0105, 0.099), (0.0125, 0.0, 0.086), (0.008, -0.0105, 0.069), (-0.006, -0.012, 0.072),
              (-0.012, 0.0, 0.09), (-0.004, 0.011, 0.1)], [0.0016] * 6, NOIR, 6)
    # Quatre grenades attachées sur le dos
    for k, y in enumerate((-0.0105, -0.0035, 0.0035, 0.0105)):
        z = 0.09 + 0.002 * (k % 2)
        s.ellipsoide((-0.016, y, z), (0.0042, 0.0037, 0.0056), KAKI, 12)
        for dz in (-0.002, 0.002):  # les rainures
            s.tourne([(0.0041, 0.0), (0.0041, 0.0006)], (-0.016, y, z + dz), (0, 0, 1), NOIR, 12)
        s.tourne([(0.0019, 0.0), (0.0019, 0.0025), (0.0, 0.0027)], (-0.016, y, z + 0.005), (0, 0, 1), METAL, 10)
        s.tourne([(0.0016, -0.0003), (0.0016, 0.0003)], (-0.0185, y, z + 0.007), (0, 1, 0), METAL, 10)  # goupille
    s.membre([(-0.015, -0.015, 0.088), (-0.019, 0.0, 0.087), (-0.015, 0.015, 0.088)], [0.0013] * 3, NOIR, 5)


def _jambe(s, cote):
    """Une jambe, dessinée depuis la hanche (son point d'attache est l'origine)."""
    s.membre([(0, 0, 0), (0.009, cote * 0.003, -0.026), (-0.002, cote * 0.004, -0.053),
              (0.01, cote * 0.004, -0.0575)], [0.0034, 0.0026, 0.0018, 0.0012], CORPS, 7)


def _bras(s, cote):
    s.membre([(0, 0, 0), (-0.002, cote * 0.009, -0.016), (0.01, cote * 0.008, -0.028)],
             [0.0022, 0.0017, 0.0013], CORPS, 6)
    s.ellipsoide((0.012, cote * 0.008, -0.029), (0.0026,) * 3, CORPS, 8)


def pieces(type_fourmi, materiaux_):
    """{nom: (maillage, point d'attache)} : le corps et les quatre membres qui bougent."""
    t = TAILLES.get(type_fourmi, 1.0)
    nom = type_fourmi.lower()
    resultat = {}
    s = Sculpteur(t)
    _corps(s, type_fourmi)
    resultat["corps"] = (s.maillage(f"Fourmi_{nom}", materiaux_), (0.0, 0.0, 0.0))
    for cote, lettre in ((1, "g"), (-1, "d")):
        s = Sculpteur(t)
        _jambe(s, cote)
        attache = (HANCHE[0] * t, cote * HANCHE[1] * t, HANCHE[2] * t)
        resultat["jambe_" + lettre] = (s.maillage(f"Fourmi_{nom}_jambe_{lettre}", materiaux_), attache)
        s = Sculpteur(t)
        _bras(s, cote)
        attache = (EPAULE[0] * t, cote * EPAULE[1] * t, EPAULE[2] * t)
        resultat["bras_" + lettre] = (s.maillage(f"Fourmi_{nom}_bras_{lettre}", materiaux_), attache)
    return resultat


# Quel membre part en avant quand : la jambe gauche avec le bras droit, comme nous
BALANCEMENTS = {"jambe_g": JAMBE, "jambe_d": -JAMBE, "bras_g": -BRAS, "bras_d": BRAS}


def materiaux_equipement():
    """Les matériaux des emplacements 1 à 5 (le 0 est la couleur de l'équipe)."""
    return [
        materiaux.uni("Fourmi_noir", (0.012, 0.012, 0.014), 0.25),
        materiaux.uni("Pompier_jaune", (0.95, 0.62, 0.02), 0.35),
        materiaux.metal("Fourmi_metal", (0.62, 0.62, 0.6), 0.28),
        materiaux.uni("Guerriere_kaki", (0.11, 0.14, 0.05), 0.65),
        materiaux.uni("Acide_lumineux", (0.3, 0.9, 0.06), 0.3, 1.2),
    ]


def _pilote(piece, fourmi, amplitude):
    courbe = piece.driver_add("rotation_euler", 1)
    pilote = courbe.driver
    pilote.type = "SCRIPTED"
    for nom, chemin in (("p", '["pas"]'), ("m", '["marche"]')):
        variable = pilote.variables.new()
        variable.name = nom
        variable.type = "SINGLE_PROP"
        variable.targets[0].id_type = "OBJECT"
        variable.targets[0].id = fourmi
        variable.targets[0].data_path = chemin
    pilote.expression = f"sin(p) * {amplitude:.3f} * m"


def creer(nom, type_fourmi, maillages, corps, col):
    """Crée une fourmi (corps + membres qui se balancent). maillages : résultat de pieces()."""
    me, _ = maillages["corps"]
    fourmi = objet(PREFIXE + nom, me, col)
    fourmi["pas"] = 0.0
    fourmi["marche"] = 0.0
    fourmi.material_slots[0].link = "OBJECT"
    fourmi.material_slots[0].material = corps
    for morceau, (me, attache) in maillages.items():
        if morceau == "corps":
            continue
        piece = objet(PREFIXE + nom.replace("Fourmi_", "Membre_") + "_" + morceau, me, col)
        piece.parent = fourmi
        piece.location = attache
        piece.material_slots[0].link = "OBJECT"
        piece.material_slots[0].material = corps
        _pilote(piece, fourmi, BALANCEMENTS[morceau])
    return fourmi


def phase_de_marche(x, y, visible):
    """Pour une trajectoire : la phase "pas" et l'envie de marcher "marche" à chaque image."""
    deplacement = np.hypot(np.diff(x, prepend=x[0]), np.diff(y, prepend=y[0])) * (visible > 0)
    deplacement = np.minimum(deplacement, 0.03)  # pas de grand saut quand elle réapparaît
    pas = np.cumsum(deplacement) / FOULEE * 2 * np.pi
    marche = np.clip(deplacement / 0.002, 0.0, 1.0)
    noyau = np.ones(7) / 7  # elle s'arrête et repart en douceur
    marche = np.convolve(np.pad(marche, 3, mode="edge"), noyau, mode="valid")
    return pas, marche
