"""Les fourmis en 3D, avec le même style par métier que la 2D.

- exploratrice : fine, abdomen rayé, très longues antennes à bouts dorés ;
- voleuse : tout en noir et cagoulée, pied-de-biche rouge dans le dos, foulard et
  sac de butin aux couleurs de l'équipe (on la reconnaît de loin) ;
- guerrière : grosse tête et mandibules en faucille aux couleurs de l'équipe, treillis
  camouflé, casque militaire à bande de l'équipe, grenades sur le dos (celle du milieu,
  verte, est l'acide : elle brille tant que la guerrière en a) ;
- pompier : casque jaune, réservoir d'eau bleu et tuyau jusqu'à la tête.

Un modèle est construit une fois par (métier, couleur d'équipe). Comme les sprites
de la 2D, il est ensuite « photographié » dans 8 positions des pattes, chacune
fusionnée en un seul objet : une fourmi ne coûte qu'un objet à dessiner, ce qui
permet d'en afficher des centaines. Seuls la graine portée, le sac, la glande et
l'équipement restent à part, car ils apparaissent ou changent pendant la partie.
La fourmi regarde vers +Y et mesure environ 2,6 unités pour un poids de 1.
"""

import math
import random

from panda3d.core import NodePath, TransparencyAttrib

from model.enums import TypeFourmi
from ui_3d.maillages import materiau
from ui_3d.formes import baton, boite, cylindre, sphere
from ui_pygame.couleurs import clair, melanger, sombre

NOIR = (25, 18, 12)
CASQUE = (250, 200, 40)
RESERVOIR = (58, 141, 222)
METAL = (200, 200, 210)
GLANDE = (173, 255, 47)
BOUT_ANTENNE = (255, 214, 90)
GRAINE = (196, 214, 84)
TENUE = (24, 24, 28)  # la tenue noire des voleuses
YEUX = (238, 236, 228)
PIED_DE_BICHE = (205, 28, 22)
TREILLIS = (82, 92, 52)  # vert olive, avec des taches kaki, brunes et vert sombre
TACHES = ((138, 124, 82), (72, 52, 32), (44, 58, 30))
CASQUE_MILITAIRE = (74, 84, 46)
GRENADE = (52, 64, 36)
CROISSANCE_PAR_POIDS = 0.15  # comme en 2D : +15 % de taille par unité de poids
AMPLITUDE_PATTES = 26  # degrés de balancement des pattes en marchant
NB_IMAGES = 8  # positions des pattes pour un pas complet
PIECES = ("graine", "sac", "glande", "equipement")  # les pièces qui changent pendant la partie

# Les pattes d'un côté : (attache sur le thorax, genou, pied), côté x positif
PATTES = (
    ((0.14, 0.28, 0.40), (0.62, 0.62, 0.70), (0.95, 1.00, 0.0)),  # avant
    ((0.16, 0.10, 0.38), (0.70, 0.12, 0.68), (1.05, 0.02, 0.0)),  # milieu
    ((0.14, -0.08, 0.38), (0.62, -0.45, 0.66), (0.95, -0.95, 0.0)),  # arrière
)


def _ellipsoide(couleur, centre, echelle, parent):
    noeud = sphere(couleur, 1.0, 14)
    noeud.setPos(*centre)
    noeud.setScale(*echelle)
    noeud.reparentTo(parent)
    return noeud


def _anneau_abdomen(couleur, y, parent, centre_y=-0.75, demi_longueur=0.6, rx=0.42, rz=0.38, z=0.45):
    """Une rayure : un cylindre plat qui suit la section de l'abdomen."""
    part = 1 - ((y - centre_y) / demi_longueur) ** 2
    if part <= 0:
        return
    rayure = cylindre(couleur, 1.0, 0.07, 14)
    rayure.setPos(0, y + 0.035, z)
    rayure.setP(90)  # couché le long de la fourmi
    rayure.setScale(rx * math.sqrt(part) * 1.03, rz * math.sqrt(part) * 1.03, 1)
    rayure.reparentTo(parent)


def _camoufler(centre, echelle, parent, graine):
    """Des taches de treillis : des petites bosses aplaties qui affleurent sur la surface."""
    hasard = random.Random(graine)
    for k in range(16):
        a = hasard.uniform(0, 2 * math.pi)
        h = hasard.uniform(-0.25, 1.0)  # surtout sur le dessus, qu'on voit d'en haut
        d = (math.cos(a) * math.sqrt(1 - h * h), math.sin(a) * math.sqrt(1 - h * h), h)
        point = tuple(c + 0.9 * e * v for c, e, v in zip(centre, echelle, d))
        r = min(echelle) * hasard.uniform(0.45, 0.75)
        _ellipsoide(TACHES[k % len(TACHES)], point, (r * 1.3, r, r * 0.55), parent)


def _voleuse(corps, couleur):
    """Cagoule avec la fente des yeux, foulard de l'équipe, pied-de-biche rouge en travers du dos."""
    _ellipsoide(TENUE, (0, 0.6, 0.53), (0.32, 0.32, 0.28), corps)  # la cagoule, par-dessus la tête
    _ellipsoide(TENUE, (0, 0.55, 0.83), (0.09, 0.09, 0.08), corps)  # le pompon
    fente = boite(couleur, 0.5, 0.12, 0.13)  # la fente : on voit la peau, aux couleurs de l'équipe
    fente.setPos(0, 0.82, 0.52)
    fente.reparentTo(corps)
    for cote in (-1, 1):
        _ellipsoide(YEUX, (0.13 * cote, 0.86, 0.585), (0.075, 0.06, 0.06), corps)
        _ellipsoide(NOIR, (0.13 * cote, 0.92, 0.585), (0.035, 0.03, 0.035), corps)
    foulard = cylindre(couleur, 0.2, 0.12, 12)
    foulard.setPos(0, 0.4, 0.45)
    foulard.setP(90)
    foulard.setScale(1.15, 1.15, 1)
    foulard.reparentTo(corps)
    # Le pied-de-biche : une barre droite, et la griffe recourbée au bout
    debut, fin = (0.3, -0.25, 0.7), (-0.22, 0.42, 0.78)
    baton(PIED_DE_BICHE, debut, fin, 0.045, 8).reparentTo(corps)
    baton(PIED_DE_BICHE, fin, (-0.3, 0.5, 0.92), 0.04, 8).reparentTo(corps)
    baton(PIED_DE_BICHE, (-0.3, 0.5, 0.92), (-0.2, 0.55, 1.0), 0.035, 8).reparentTo(corps)
    baton(PIED_DE_BICHE, debut, (0.38, -0.3, 0.62), 0.04, 8).reparentTo(corps)  # le bout plat


def _guerriere(corps, couleur, tete):
    """Treillis camouflé, casque militaire avec la bande de l'équipe, grenades sur le dos."""
    _camoufler((0, -0.75, 0.45), (0.42, 0.6, 0.38), corps, 1)
    _camoufler((0, 0.12, 0.45), (0.22, 0.36, 0.2), corps, 2)
    casque = sphere(CASQUE_MILITAIRE, 1.0, 14, demi=True)
    casque.setPos(0, 0.58, 0.6)
    casque.setScale(0.37 * tete, 0.4 * tete, 0.27 * tete)
    casque.reparentTo(corps)
    bord = cylindre(sombre(CASQUE_MILITAIRE, 0.2), 0.43 * tete, 0.03, 18)
    bord.setPos(0, 0.58, 0.58)
    bord.setScale(1, 1.08, 1)
    bord.reparentTo(corps)
    bande = cylindre(couleur, 0.375 * tete, 0.11, 18)  # la bande aux couleurs de l'équipe
    bande.setPos(0, 0.58, 0.6)
    bande.setScale(1, 1.07, 1)
    bande.reparentTo(corps)
    ceinture = cylindre(couleur, 0.235, 0.12, 12)  # et le ceinturon qui tient les grenades
    ceinture.setPos(0, -0.04, 0.45)
    ceinture.setP(90)
    ceinture.setScale(1, 0.92, 1)
    ceinture.reparentTo(corps)
    for x in (-0.24, 0.24):  # les deux grenades du côté (celle du milieu est la pièce "glande")
        _grenade(GRENADE, (x, -0.38, 0.78), corps)


def _grenade(couleur, pied, parent):
    """Une grenade debout : le corps ovale, la tête de métal, la cuillère et l'anneau."""
    x, y, z = pied
    _ellipsoide(couleur, (x, y, z + 0.13), (0.12, 0.12, 0.15), parent)
    for h in (0.08, 0.17):  # les rainures
        anneau = cylindre(sombre(couleur, 0.35), 0.125, 0.02, 10)
        anneau.setPos(x, y, z + h)
        anneau.reparentTo(parent)
    tete = cylindre(METAL, 0.055, 0.08, 8)
    tete.setPos(x, y, z + 0.27)
    tete.reparentTo(parent)
    baton(METAL, (x, y + 0.04, z + 0.34), (x, y + 0.13, z + 0.12), 0.02, 4).reparentTo(parent)  # la cuillère
    goupille = cylindre(METAL, 0.05, 0.015, 8)
    goupille.setPos(x + 0.07, y, z + 0.31)
    goupille.setR(90)
    goupille.reparentTo(parent)


def construire(type_fourmi, couleur):
    """Le modèle d'une fourmi de ce métier, aux couleurs de son équipe."""
    racine = NodePath(f"fourmi-{type_fourmi.name}")
    corps = racine.attachNewNode("corps")
    voleuse = type_fourmi == TypeFourmi.VOLEUSE
    guerriere = type_fourmi == TypeFourmi.GUERRIERE
    vive = clair(couleur, 0.1)  # la couleur de l'équipe, pour les vêtements
    carapace = melanger(couleur, (40, 20, 10), 0.45)  # une vraie carapace : la couleur, assombrie
    teinte = TENUE if voleuse else TREILLIS if guerriere else carapace
    fonce = sombre(TENUE if voleuse else carapace, 0.45)
    tete = 1.22 if guerriere else 1.0
    couleur_tete = TENUE if voleuse else carapace

    _ellipsoide(teinte, (0, -0.75, 0.45), (0.42, 0.6, 0.38), corps)  # abdomen
    _ellipsoide(fonce, (0, -0.16, 0.40), (0.11, 0.12, 0.11), corps)  # pétiole
    _ellipsoide(teinte, (0, 0.12, 0.45), (0.22, 0.36, 0.2), corps)  # thorax
    _ellipsoide(couleur_tete, (0, 0.62, 0.5), (0.3 * tete, 0.3 * tete, 0.25 * tete), corps)  # tête
    if not voleuse:  # la voleuse a ses yeux dans la fente de la cagoule
        for cote in (-1, 1):
            _ellipsoide(NOIR, (0.2 * cote * tete, 0.74, 0.58), (0.08, 0.08, 0.08), corps)  # yeux
            _ellipsoide(clair(couleur_tete, 0.6), (0.18 * cote * tete, 0.79, 0.61), (0.025, 0.025, 0.025), corps)

    # Antennes : coude puis fouet ; très longues pour l'exploratrice
    longueur = 1.35 if type_fourmi == TypeFourmi.EXPLORATRICE else 1.0
    for cote in (-1, 1):
        base, coude = (0.1 * cote, 0.8, 0.64), (0.32 * cote, 1.0, 0.98)
        bout = (0.32 * cote + 0.28 * cote * longueur, 1.0 + 0.45 * longueur, 0.98 - 0.05 * longueur)
        baton(fonce, base, coude, 0.035).reparentTo(corps)
        baton(fonce, coude, bout, 0.03).reparentTo(corps)
        if type_fourmi == TypeFourmi.EXPLORATRICE:
            _ellipsoide(BOUT_ANTENNE, bout, (0.07, 0.07, 0.07), corps)

    # Mandibules : en faucille pour la guerrière
    for cote in (-1, 1):
        if guerriere:
            milieu, pointe = (0.26 * cote, 1.12, 0.42), (0.05 * cote, 1.36, 0.42)
            baton(fonce, (0.14 * cote, 0.88, 0.44), milieu, 0.07).reparentTo(corps)
            baton(NOIR, milieu, pointe, 0.05).reparentTo(corps)
        else:
            baton(fonce, (0.1 * cote, 0.86, 0.44), (0.04 * cote, 1.06, 0.42), 0.04).reparentTo(corps)

    if type_fourmi == TypeFourmi.EXPLORATRICE:
        for y in (-0.55, -0.78, -1.0):
            _anneau_abdomen(sombre(teinte, 0.35), y, corps)
    elif guerriere:
        _guerriere(corps, vive, tete)
    elif voleuse:
        _voleuse(corps, vive)

    # Les pièces qui changent pendant la partie restent à part
    if type_fourmi == TypeFourmi.POMPIER:
        equipement = racine.attachNewNode("equipement")
        casque = sphere(CASQUE, 1.0, 14, demi=True)
        casque.setPos(0, 0.6, 0.6)
        casque.setScale(0.33, 0.34, 0.24)
        casque.reparentTo(equipement)
        visiere = cylindre(CASQUE, 0.4, 0.03, 16)
        visiere.setPos(0, 0.62, 0.58)
        visiere.setScale(1, 1.08, 1)
        visiere.reparentTo(equipement)
        reservoir = cylindre(RESERVOIR, 0.2, 0.75, 14)
        reservoir.setPos(0, 0.25, 0.88)
        reservoir.setP(90)  # couché vers l'arrière, sur le dos
        reservoir.reparentTo(equipement)
        for y in (0.1, -0.3):
            cercle = cylindre(METAL, 0.215, 0.05, 14)
            cercle.setPos(0, y, 0.88)
            cercle.setP(90)
            cercle.reparentTo(equipement)
        baton(METAL, (0.12, 0.2, 0.95), (0.3, 0.55, 0.7), 0.04).reparentTo(equipement)  # le tuyau
        baton(METAL, (0.3, 0.55, 0.7), (0.2, 0.9, 0.6), 0.04).reparentTo(equipement)
        equipement.flattenStrong()
    if guerriere:
        # La grenade d'acide, au milieu du dos : vive tant que la guerrière a son acide
        glande = racine.attachNewNode("glande")
        _grenade(GLANDE, (0, -0.42, 0.8), glande)
        glande.flattenStrong()
    if voleuse:
        sac = sphere(vive, 0.3, 12)  # le butin, dans un sac aux couleurs de l'équipe
        sac.setPos(0, 0, 0)
        sac.setScale(1, 1.1, 0.9)
        porte_sac = racine.attachNewNode("sac")
        porte_sac.setPos(0, -0.72, 0.95)
        sac.reparentTo(porte_sac)
        noeud_sac = sphere(sombre(vive, 0.4), 0.1, 8)
        noeud_sac.setPos(0, 0, 0.27)
        noeud_sac.reparentTo(porte_sac)
    graine = sphere(GRAINE, 0.22, 10)
    graine.setPos(0, 1.22, 0.5)
    graine.reparentTo(racine.attachNewNode("graine"))

    # Les six pattes, chacune autour de son attache sur le thorax
    for i, (attache, genou, pied) in enumerate(PATTES):
        for cote in (-1, 1):
            patte = racine.attachNewNode(f"patte{i}{'g' if cote < 0 else 'd'}")
            patte.setPos(attache[0] * cote, attache[1], attache[2])
            local = lambda p: ((p[0] - attache[0]) * cote, p[1] - attache[1], p[2] - attache[2])
            baton(fonce, local(attache), local(genou), 0.05).reparentTo(patte)
            baton(fonce, local(genou), local(pied), 0.035).reparentTo(patte)
            patte.flattenStrong()

    corps.flattenStrong()
    return racine


_exclamation = None


def exclamation():
    """Un point d'exclamation dans un disque jaune, fait une fois et partagé par toutes."""
    global _exclamation
    if _exclamation is None:
        _exclamation = NodePath("exclamation")
        disque = cylindre((255, 204, 40), 0.55, 0.08, 22)
        disque.setP(90)  # debout, face à la caméra (le support est un panneau qui la regarde)
        disque.setY(0.04)
        disque.setMaterial(materiau(0.6, emission=(0.95, 0.72, 0.08)), 2)  # il brille : on le voit de loin
        disque.reparentTo(_exclamation)
        contour = cylindre((110, 55, 0), 0.62, 0.06, 22)
        contour.setP(90)
        contour.setY(0.06)
        contour.reparentTo(_exclamation)
        barre = boite((55, 22, 0), 0.15, 0.2, 0.46)
        barre.setPos(0, 0, -0.1)
        barre.reparentTo(_exclamation)
        point = sphere((55, 22, 0), 0.09, 10)
        point.setPos(0, 0, -0.28)
        point.reparentTo(_exclamation)
    return _exclamation


def angle_patte(phase, rang, cote):
    """Les pattes avancent par trépied : avant et arrière d'un côté avec le milieu de l'autre.
    La phase fait un pas complet de 0 à 4, comme les 4 images de la 2D."""
    trepied = (rang % 2 == 0) == (cote == "g")
    angle = math.sin(phase * math.pi / 2 + (0 if trepied else math.pi)) * AMPLITUDE_PATTES
    return angle if cote == "g" else -angle


def photographier(modele):
    """Les NB_IMAGES positions du corps et des pattes, chacune fusionnée en un objet."""
    images = []
    for k in range(NB_IMAGES):
        image = NodePath(f"image{k}")
        for enfant in modele.getChildren():
            if enfant.getName() not in PIECES:
                enfant.copyTo(image)
        for patte in image.findAllMatches("patte*"):
            nom = patte.getName()
            patte.setH(angle_patte(k * 4 / NB_IMAGES, int(nom[5]), nom[6]))
        image.flattenStrong()
        images.append(image)
    return images


class Modele:
    def __init__(self, type_fourmi, couleur):
        racine = construire(type_fourmi, couleur)
        self.images = photographier(racine)
        self.pieces = {nom: racine.find(nom) for nom in PIECES}


class MemoireModeles:
    def __init__(self):
        self.modeles = {}

    def modele(self, type_fourmi, couleur):
        cle = (type_fourmi, tuple(couleur))
        if cle not in self.modeles:
            self.modeles[cle] = Modele(type_fourmi, couleur)
        return self.modeles[cle]


class Fourmi3D:
    """Une fourmi de la simulation : les images de son modèle, une seule visible à la fois."""

    def __init__(self, modele, parent, poid, taille=1.0):
        self.noeud = parent.attachNewNode("fourmi")
        self.echelle = taille * (1 + CROISSANCE_PAR_POIDS * (poid - 1))
        self.noeud.setScale(self.echelle)
        self.images = [image.copyTo(self.noeud) for image in modele.images]  # la géométrie reste partagée
        for image in self.images[1:]:
            image.hide()
        self.image = 0
        self.graine, self.sac, self.glande, self.equipement = (
            NodePath() if modele.pieces[nom].isEmpty() else modele.pieces[nom].copyTo(self.noeud) for nom in PIECES)
        self.etat = None
        self.alerte = None  # le point d'exclamation, fait la première fois qu'elle est bloquée

    def placer(self, x, y, cap, phase, marche, morte, intoxication, charge, acide, abandon, estompee, roulis=0.0,
               bloquee=False):
        if morte:
            self.noeud.setPosHpr(x, y, 1.0 * self.echelle, cap, 0, 180)  # sur le dos
            image = 0
        else:
            self.noeud.setPosHpr(x, y, 0, cap, 0, roulis)  # roulis : une fourmi intoxiquée titube
            image = int(phase * NB_IMAGES / 4) % NB_IMAGES if marche else 0
        if bloquee and not morte and not estompee:
            if self.alerte is None:
                self.alerte = self.noeud.attachNewNode("alerte")
                exclamation().instanceTo(self.alerte)
                self.alerte.setBillboardPointEye()  # toujours tourné vers la caméra
                self.alerte.setScale(1.7)
                self.alerte.setColorScaleOff(10)  # ni la couleur du poison ni l'estompage
            self.alerte.show()
            self.alerte.setZ(2.3 + 0.35 * abs(math.sin(phase * 0.9)))  # il sautille
        elif self.alerte is not None and not self.alerte.isHidden():
            self.alerte.hide()
        if image != self.image:
            self.images[self.image].hide()
            self.images[image].show()
            self.image = image
        etat = (morte, round(intoxication, 1), charge, acide, abandon, estompee)
        if etat == self.etat:
            return
        self.etat = etat
        if morte:
            couleur = (0.45, 0.85, 0.35, 1) if intoxication >= 1 else (0.5, 0.48, 0.45, 1)
        else:
            vert = intoxication  # le poison la verdit, de plus en plus
            couleur = (1 - 0.55 * vert, 1 + 0.6 * vert, 1 - 0.6 * vert, 1)
            if abandon:
                couleur = (0.62, 0.6, 0.58, 1)
        if estompee:
            couleur = (*couleur[:3], 0.14)
            self.noeud.setTransparency(TransparencyAttrib.MAlpha)
        else:
            self.noeud.clearTransparency()  # une fourmi opaque se dessine bien plus vite
        self.noeud.setColorScale(*couleur)
        if not self.graine.isEmpty():
            # La voleuse range son butin dans son sac, qui gonfle
            if self.sac.isEmpty():
                self.graine.show() if charge and not morte else self.graine.hide()
            else:
                self.graine.hide()
                self.sac.setScale(1.45 if charge else 1.0)
        if not self.glande.isEmpty():
            self.glande.setColorScale((1.6, 1.6, 1.6, 1) if acide and not morte else (0.45, 0.5, 0.4, 1))
        if not self.equipement.isEmpty():
            self.equipement.hide() if abandon else self.equipement.show()

    def retirer(self):
        self.noeud.removeNode()
