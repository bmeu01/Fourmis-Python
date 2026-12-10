"""La fenêtre 3D (Panda3D), ouverte à côté de la fenêtre pygame.

Elle ne fait tourner aucune simulation : à chaque image, la fenêtre pygame
avance le moteur, puis la vue 3D relit le même graphe et les mêmes fourmis.
Les deux fenêtres montrent donc toujours exactement la même partie.

Le décor est le diorama du rendu Blender (voir diorama.py), éclairé en PBR
avec simplepbr : lumière chaude de fin d'après-midi, ombres, matériaux
brillants ou mats comme dans Blender.

Commandes dans la fenêtre 3D :
- clic gauche + glisser : tourner autour du diorama ;
- clic droit + glisser, ou flèches : se déplacer ;
- molette : zoomer ;  F : tout voir ;
- 1 à 5 : suivre une fourmi au hasard de cette équipe (encore : une autre) ;
  V : derrière elle ou à travers ses yeux ;  Échap : arrêter de la suivre ;
- L : la légende ;  S : les statistiques (ou leurs boutons à l'écran).
"""

import math
import random

import numpy as np
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectFrame import DirectFrame
from panda3d.core import (AmbientLight, DirectionalLight, KeyboardButton, MouseButton, Point2, Point3, TextNode, Vec3,
                          WindowProperties, loadPrcFileData)

from model.arete import Arete
from model.enums import GameState, TypePheromone
from model.nourriture import Nourriture
from rendu_3d import geometrie as G
from model.racine import SEUIL_CONTAGION
from ui_3d import brume as B
from ui_3d import maillages as M
from ui_3d.diorama import GRAINES, Diorama, boite_englobante
from ui_3d.fourmis_3d import Fourmi3D, MemoireModeles
from ui_3d.panneau_stats import PanneauStats, bouton
from ui_pygame import couleurs as C
from ui_pygame.decor import couleur_equipe

TAILLE_FOURMIS = 0.045  # le modèle mesure 2,6 : une fourmi fait environ 12 cm sur le diorama
VITESSE_PATTES = 0.28  # la même qu'en 2D
ACTUALISATION = 0.2  # secondes entre deux mises à jour des phéromones et des textes
ATTENTE_RECONSTRUCTION = 0.4  # on attend que la carte ne bouge plus avant de tout refaire
GRAINES_MAX = 36
DISTANCE_MIN, DISTANCE_MAX = 4, 420
EXPOSITION = -0.6
FOND = (0.6, 0.45, 0.36)  # l'atelier, comme le fond du rendu Blender
SOLEIL_ELEVATION, SOLEIL_AZIMUT = 35.0, -143.0  # comme dans rendu_3d/materiaux.py
# Les phéromones : (couleur de la 2D, côté du chemin)
TRACES = {TypePheromone.DEPLACEMENT: (C.TURQUOISE, -0.45), TypePheromone.NOURRITURE: (C.VIOLET, 0.45)}
ACTUALISATION_ACIDE = 0.1  # secondes entre deux mises à jour des nuages d'acide
# Couleurs linéaires, plus fortes que 1 : le tonemap les ramène, la brume garde son éclat
ACIDE_FAIBLE = np.array((0.9, 1.5, 0.22))  # vert-jaune pâle, au début
ACIDE_FORT = np.array((0.3, 1.9, 0.04))  # vert franc, quand l'acide est fort
BULLE = (1.1, 1.6, 0.6)
SEUIL_INTOXICATION = 0.15  # comme les bulles de la 2D
ECHELLE_LEGENDE = 0.75
AIDE = ("Clic gauche + glisser : tourner     Clic droit + glisser / flèches : se déplacer     Molette : zoom     "
        "F : tout voir     1 à 5 : suivre une fourmi     L : légende     S : stats")
# La légende : (couleur de la pastille ou None pour une note, texte) ; None seul = titre de partie
LEGENDE = (
    (None, "PHÉROMONES : la brume dans les galeries"),
    (C.TURQUOISE, "turquoise : « je cherche » (fourmi vide)"),
    (C.VIOLET, "violet : « j'en rapporte » (fourmi chargée)"),
    ("note", "brume large et dense = odeur forte"),
    ("note", "chaque équipe ne sent que ses propres odeurs"),
    (None, "NOURRITURE"),
    (C.GRAINE, "tas de graines : de la nourriture, il fond"),
    (C.GRAINE_FONCE, "graine sur le dos : la fourmi en rapporte une"),
    (None, "DANGERS"),
    (C.VERT_ACIDE, "nuage vert : acide, il se répand et grossit"),
    ((150, 230, 90), "halo vert et bulles : fourmi intoxiquée"),
    ((255, 204, 40), "panneau « ! » : fourmi bloquée"),
)
NOMS_TYPES = {"Exploratrice": "une exploratrice", "Guerriere": "une guerrière", "Voleuse": "une voleuse",
              "Pompier": "une pompière"}
SUIVI_MIN, SUIVI_MAX = 1.5, 40  # distance de la caméra à la fourmi suivie
# La caméra ne saute jamais : elle est tirée par des ressorts amortis. Le nombre est
# le temps (en secondes) qu'elle met environ à arriver ; plus petit, plus vif.
TEMPS_LIBRE = 0.16  # caméra libre : tourner, zoomer, se déplacer
TEMPS_RETOUR = 0.4  # les longs trajets : F (tout voir), fin du suivi
TEMPS_POSITION = 0.12  # suivi : le point suivi rattrape la fourmi (elle saute un peu dans les salles)
TEMPS_CAP = 0.45  # suivi : la caméra repasse lentement dans son dos quand elle tourne
TEMPS_CAP_YEUX = 0.2  # vue des yeux : le regard suit plus vite
TEMPS_ENVOL = 0.45  # le vol de la caméra vers la fourmi au début du suivi
CHAMP_LIBRE, CHAMP_SUIVI, CHAMP_YEUX = 50.0, 55.0, 70.0  # angle de vue en degrés


def ecart_angle(depart, arrivee):
    """Le plus petit angle (en degrés, de -180 à 180) pour aller de "depart" à "arrivee"."""
    return (arrivee - depart + 180) % 360 - 180


class Ressort:
    """Une valeur (un nombre ou un tableau) tirée vers sa cible par un ressort amorti.

    Elle démarre en douceur, ne dépasse jamais la cible et s'arrête en douceur. Le
    calcul est exact quel que soit le temps entre deux images : le mouvement est le
    même à 30 ou à 60 images par seconde.
    """

    def __init__(self, valeur, temps):
        self.valeur = np.array(valeur, dtype=float)
        self.vitesse = np.zeros_like(self.valeur)
        self.temps = temps

    def aller(self, voulu, duree):
        omega = 2.0 / self.temps
        x = omega * duree
        amorti = 1.0 / (1.0 + x + 0.48 * x * x + 0.235 * x * x * x)
        ecart = self.valeur - voulu
        elan = (self.vitesse + omega * ecart) * duree
        self.vitesse = (self.vitesse - omega * elan) * amorti
        self.valeur = voulu + (ecart + elan) * amorti
        return self.valeur

    def arrive(self, voulu):
        return np.max(np.abs(self.valeur - voulu)) < 1e-4 and np.max(np.abs(self.vitesse)) < 1e-4


_base = None  # Panda3D n'accepte qu'un seul ShowBase : on le garde d'une carte à l'autre
_pipeline = None  # le rendu PBR (simplepbr), refait quand la fenêtre est rouverte


def panda3d_disponible():
    try:
        import panda3d.core  # noqa: F401
    except ImportError:
        return False
    return True


def obtenir_base(titre):
    """Crée la fenêtre 3D la première fois, puis la rouvre si elle a été fermée."""
    global _base, _pipeline
    if _base is None:
        loadPrcFileData("", "\n".join((
            "window-title Fourmilière 3D", "win-size 1280 800", "win-origin 120 60", "sync-video 0",
            "audio-library-name null", "notify-level warning", "default-directnotify-level warning",
        )))
        from direct.showbase.ShowBase import ShowBase

        class Base(ShowBase):
            # Panda3D dort 0,1 s par image quand sa fenêtre est réduite (ou qu'il le croit) :
            # comme il partage la boucle de la fenêtre 2D, elle ralentirait d'autant.
            mainWinMinimized = property(lambda self: False, lambda self, valeur: None)

        _base = Base()
        _base.disableMouse()
    elif _base.win is None:
        _base.openMainWindow()
    proprietes = WindowProperties()
    proprietes.setTitle(titre)
    proprietes.setMinimized(False)  # certains lanceurs ouvrent les fenêtres réduites
    _base.win.requestProperties(proprietes)
    if _pipeline is None:
        import simplepbr

        _pipeline = simplepbr.init(msaa_samples=4, enable_shadows=True, exposure=EXPOSITION, shadow_bias=0.0006)
    return _base


def fermer_pipeline():
    """Défait le rendu PBR avant de fermer la fenêtre : il sera refait à la réouverture."""
    global _pipeline
    if _pipeline is not None:
        _pipeline._filtermgr.cleanup()
        _base.taskMgr.remove("simplepbr update")
        _base.render.clearShader()
        _base.render.clearMaterial()
        _pipeline = None


def cap_vers(dx, dy):
    """Le cap Panda3D (en degrés) qui fait regarder l'axe +Y vers la direction (dx, dy)."""
    return math.degrees(math.atan2(-dx, dy))


class Vue3D:
    def __init__(self, app):
        self.app = app
        nom = app.infos.get("nom", "carte")
        self.base = obtenir_base(f"Fourmilière 3D : {nom}")
        self.base.win.setCloseRequestEvent("fermeture-3d")
        self.base.setBackgroundColor(*FOND)
        self.fermee = False
        self.evenements = ["fermeture-3d", "wheel_up", "wheel_down", "f", "v", "escape", "l"]
        self.base.accept("fermeture-3d", self._demande_fermeture)
        self.base.accept("wheel_up", self._zoomer, [1 / 1.15])
        self.base.accept("wheel_down", self._zoomer, [1.15])
        self.base.accept("f", self.cadrer)
        self.base.accept("v", self._changer_vue_suivi)
        self.base.accept("escape", self.arreter_suivi)
        self.base.accept("l", self._basculer_legende)
        self.base.accept("s", self._basculer_stats)
        self.evenements.append("s")
        for equipe in range(5):
            self.base.accept(str(equipe + 1), self.suivre_equipe, [equipe])
            self.evenements.append(str(equipe + 1))
        # La fourmi suivie par la caméra (touches 1 à 5), ou None
        self.suivie = None
        self.pose_suivie = None  # (x, y, z, cap) dans le diorama, relevée à chaque image
        self.yeux = False  # False : derrière elle ; True : à travers ses yeux
        self.distance_suivi = 6.5
        self.ancre = None  # les ressorts du suivi : point suivi, cap, recul, caméra
        self.envol = 0.0  # 1 au début du suivi, puis 0 : la caméra vole vers la fourmi
        # La caméra libre : cap, inclinaison, distance et cible sont où on veut aller,
        # self.vue est où elle est vraiment [cap, inclinaison, distance, x, y]
        self.vue = None
        self.champ = Ressort(CHAMP_LIBRE, TEMPS_LIBRE * 2)

        self.modeles = MemoireModeles()
        self.materiau_fourmi = M.materiau(0.3)
        self.fourmis = {}  # {fourmi de la simulation: Fourmi3D}
        self.racine = None
        self.diorama = None
        self.signature = None
        self.attente_construction = 0.0
        self.temps = 0.0
        self.temps_textes = ACTUALISATION
        self.souris_avant = None
        self.etiquettes = []
        self._eclairer()
        self._creer_textes(nom)
        self.stats = PanneauStats(self)
        self.construire()
        self.cadrer()

    # ---------- La fenêtre ----------

    def _demande_fermeture(self):
        self.fermee = True  # la fenêtre pygame s'en aperçoit et appelle fermer()

    def fermer(self):
        for evenement in self.evenements:
            self.base.ignore(evenement)
        self.stats.detruire()
        for texte in (*self.textes, *self.widgets_legende):
            texte.destroy()
        self.legende.removeNode()
        self._effacer_etiquettes()
        if self.racine is not None:
            self.racine.removeNode()
            self.racine = None
        for lumiere in self.lumieres:
            lumiere.removeNode()
        self.base.render.clearLight()
        fermer_pipeline()
        if self.base.win is not None:
            self.base.closeWindow(self.base.win)
            self.base.graphicsEngine.renderFrame()  # sans cela la fenêtre peut rester à l'écran
        self.fermee = True

    def changer_de_carte(self, app):
        """Montre la carte de "app" dans la même fenêtre, sans la fermer."""
        self.app = app
        nom = app.infos.get("nom", "carte")
        proprietes = WindowProperties()
        proprietes.setTitle(f"Fourmilière 3D : {nom}")
        self.base.win.requestProperties(proprietes)
        self.titre.setText(f"Fourmilière 3D : {nom}")
        self.suivie = None
        self.texte_suivi.setText("")
        self.vue = None  # la caméra se place d'emblée sur la nouvelle carte
        self.champ = Ressort(CHAMP_LIBRE, TEMPS_LIBRE * 2)
        self.souris_avant = None
        self.attente_construction = 0.0
        self.construire()
        self.cadrer()

    def patienter(self):
        """Pendant le choix d'une carte : la fenêtre reste ouverte et répond."""
        self.etat.setText("Choisissez une carte dans la fenêtre 2D")
        self.base.taskMgr.step()

    def _eclairer(self):
        """Comme dans Blender : un soleil chaud et rasant qui fait des ombres, un ciel bleuté et l'atelier."""
        render = self.base.render
        render.clearLight()
        ambiante = AmbientLight("atelier")
        ambiante.setColor((0.42, 0.36, 0.32, 1))
        noeud_ambiante = render.attachNewNode(ambiante)
        render.setLight(noeud_ambiante)
        self.soleil = DirectionalLight("soleil")
        self.soleil.setColor((3.2, 2.8, 2.3, 1))
        self.soleil.setShadowCaster(True, 4096, 4096)
        self.noeud_soleil = render.attachNewNode(self.soleil)
        render.setLight(self.noeud_soleil)
        ciel = DirectionalLight("ciel")
        ciel.setColor((0.35, 0.42, 0.55, 1))
        noeud_ciel = render.attachNewNode(ciel)
        noeud_ciel.lookAt(1, 1, -1)
        render.setLight(noeud_ciel)
        self.lumieres = [noeud_ambiante, self.noeud_soleil, noeud_ciel]

    def _placer_soleil(self):
        """Le soleil couvre tout le diorama : sa carte d'ombre suit sa taille."""
        x0, x1, y0, y1 = boite_englobante(self.diorama)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        cote = max(x1 - x0, y1 - y0) * 1.2
        lentille = self.soleil.getLens()
        lentille.setFilmSize(cote, cote)
        lentille.setNearFar(1, cote * 3)
        el, az = math.radians(SOLEIL_ELEVATION), math.radians(SOLEIL_AZIMUT + 90)
        loin = cote * 1.2
        self.noeud_soleil.setPos(cx + loin * math.cos(el) * math.cos(az), cy + loin * math.cos(el) * math.sin(az),
                                 loin * math.sin(el))
        self.noeud_soleil.lookAt(cx, cy, 0)

    def _creer_textes(self, nom):
        from direct.gui.OnscreenText import OnscreenText

        commun = dict(shadow=(0, 0, 0, 0.8), align=TextNode.ALeft, mayChange=True)
        self.titre = OnscreenText(text=f"Fourmilière 3D : {nom}", parent=self.base.a2dTopLeft, pos=(0.05, -0.09),
                                  scale=0.06, fg=(1, 0.84, 0, 1), **commun)
        self.etat = OnscreenText(text="", parent=self.base.a2dTopLeft, pos=(0.05, -0.16), scale=0.045,
                                 fg=(1, 0.96, 0.88, 1), **commun)
        self.aide = OnscreenText(text=AIDE, parent=self.base.a2dBottomLeft, pos=(0.05, 0.05), scale=0.038,
                                 fg=(1, 0.94, 0.86, 1), **commun)
        self.texte_suivi = OnscreenText(text="", parent=self.base.a2dTopLeft, pos=(0.05, -0.23), scale=0.045,
                                        fg=(1, 0.84, 0.3, 1), **commun)
        self.textes = [self.titre, self.etat, self.aide, self.texte_suivi]
        self._creer_legende(OnscreenText, commun)

    def _creer_legende(self, OnscreenText, commun):
        """En haut à droite : ce que veulent dire les couleurs. L la cache ou la montre."""
        from panda3d.core import CardMaker

        self.legende = self.base.a2dTopRight.attachNewNode("legende")
        self.legende.setBin("gui-popup", 0)  # par-dessus les noms des salles et des nids
        self.legende.setScale(ECHELLE_LEGENDE)
        largeur, pas, taille = 1.02, 0.052, 0.036
        hauteur = 0.12 + pas * len(LEGENDE)
        gauche = -largeur - 0.04
        # state=NORMAL : glisser sur la légende ne tourne pas la caméra
        fond = DirectFrame(parent=self.legende, frameSize=(gauche, -0.04, -0.04 - hauteur, -0.04),
                           frameColor=(0.08, 0.055, 0.04, 0.82), state=DGG.NORMAL)
        fermer = bouton(self.legende, "Fermer (L)", -0.19, -0.105, self._basculer_legende, 0.25, 0.034)
        self.btn_legende = bouton(self.base.a2dTopRight, "Légende (L)", -0.19, -0.11, self._basculer_legende)
        self.btn_legende.setBin("gui-popup", 0)
        self.btn_legende.hide()
        self.widgets_legende = [fond, fermer, self.btn_legende]
        OnscreenText(text="Légende", parent=self.legende, pos=(gauche + 0.04, -0.11), scale=0.05,
                     fg=(1, 0.84, 0, 1), **commun)
        y = -0.12
        for couleur, texte in LEGENDE:
            y -= pas
            if couleur is None:  # titre de partie
                OnscreenText(text=texte, parent=self.legende, pos=(gauche + 0.04, y), scale=0.034,
                             fg=(0.7, 0.63, 0.53, 1), **commun)
                continue
            if couleur == "note":
                OnscreenText(text=texte, parent=self.legende, pos=(gauche + 0.14, y), scale=taille * 0.88,
                             fg=(0.82, 0.76, 0.66, 1), **commun)
                continue
            pastille = CardMaker("pastille")
            pastille.setFrame(gauche + 0.05, gauche + 0.11, y - 0.004, y + 0.026)
            self.legende.attachNewNode(pastille.generate()).setColor(*(c / 255 for c in couleur), 1)
            OnscreenText(text=texte, parent=self.legende, pos=(gauche + 0.14, y), scale=taille,
                         fg=(1, 0.96, 0.88, 1), **commun)

    def _basculer_legende(self):
        if self.legende.isHidden():
            self.legende.show()
            self.btn_legende.hide()
        else:
            self.legende.hide()
            self.btn_legende.show()

    def _basculer_stats(self):
        self.stats.basculer()

    @property
    def stats_ouvertes(self):
        return self.stats.ouvert

    # ---------- La caméra ----------

    def cadrer(self):
        """F : tout le plateau. La caméra y glisse (la première fois, elle y est d'emblée)."""
        self.arreter_suivi()
        x0, x1, y0, y1 = boite_englobante(self.diorama)
        self.cible = [(x0 + x1) / 2, (y0 + y1) / 2 - (y1 - y0) * 0.04]
        self.distance = max(x1 - x0, (y1 - y0) * 1.3) * 1.2  # tout le plateau, bords compris
        if self.vue is not None:  # le chemin le plus court pour se remettre face au plateau
            self.vue.valeur[0] -= round(self.vue.valeur[0] / 360) * 360
        self.cap = 0.0
        self.inclinaison = 50.0
        if self.vue is not None:
            self.vue.temps = TEMPS_RETOUR
        if self.vue is None:
            self.vue = Ressort([self.cap, self.inclinaison, self.distance, *self.cible], TEMPS_LIBRE)
            self._placer_camera()

    def _zoomer(self, facteur):
        if self.suivie is not None:
            self.distance_suivi = max(SUIVI_MIN, min(SUIVI_MAX, self.distance_suivi * facteur))
            return
        self.distance = max(DISTANCE_MIN, min(DISTANCE_MAX, self.distance * facteur))
        self.vue.temps = TEMPS_LIBRE

    def _lisser_camera(self, duree):
        """La caméra libre glisse vers le cap, l'inclinaison, la distance et la cible voulus."""
        if self.suivie is not None:
            return
        voulue = np.array([self.cap, self.inclinaison, self.distance, *self.cible])
        if self.vue.arrive(voulue) and self.champ.arrive(CHAMP_LIBRE):
            return  # arrivée : rien à refaire
        self.vue.aller(voulue, duree)
        self.champ.aller(CHAMP_LIBRE, duree)
        self._placer_camera()

    def _placer_camera(self):
        cap, inclinaison, distance, cx, cy = self.vue.valeur
        horizontale = distance * math.cos(math.radians(inclinaison))
        hauteur = distance * math.sin(math.radians(inclinaison))
        cap = math.radians(cap)
        x = cx + horizontale * math.sin(cap)
        y = cy - horizontale * math.cos(cap)
        self.base.camera.setPos(x, y, hauteur)
        self.base.camera.lookAt(cx, cy, 0)
        self.base.camLens.setNearFar(max(0.05, distance * 0.01), 3000)
        self.base.camLens.setFov(float(self.champ.valeur))

    def _vue_depuis_camera(self):
        """Le cap, l'inclinaison, la distance et la cible qui donnent la caméra telle qu'elle est.

        Sert quand on arrête de suivre une fourmi : la caméra libre repart de là, sans saut.
        """
        render = self.base.render
        p = self.base.camera.getPos(render)
        devant = self.base.camera.getQuat(render).getForward()
        if devant.z < -0.05:
            sol = p + devant * (-p.z / devant.z)  # là où le regard touche le sol
        else:
            sol = p + devant * 10
        cx, cy = sol.x, sol.y
        distance = max(DISTANCE_MIN * 0.5, min(DISTANCE_MAX, math.dist((p.x, p.y, p.z), (cx, cy, 0))))
        inclinaison = math.degrees(math.asin(max(-1.0, min(1.0, p.z / distance))))
        cap = math.degrees(math.atan2(p.x - cx, -(p.y - cy)))
        return [cap, inclinaison, distance, cx, cy]

    def _commandes(self, duree):
        souris = self.base.mouseWatcherNode
        if souris.hasMouse() and not souris.isOverRegion():  # pas sur un panneau
            position = (souris.getMouseX(), souris.getMouseY())
            gauche = souris.isButtonDown(MouseButton.one())
            droit = souris.isButtonDown(MouseButton.three())
            if self.suivie is not None and droit:
                self._lacher_suivi()  # se déplacer, c'est arrêter de la suivre
            if self.suivie is not None:
                self.souris_avant = None
            elif self.souris_avant is not None and (gauche or droit):
                self.vue.temps = TEMPS_LIBRE
                dx, dy = position[0] - self.souris_avant[0], position[1] - self.souris_avant[1]
                if gauche:
                    self.cap -= dx * 120
                    self.inclinaison = max(6, min(89, self.inclinaison - dy * 70))
                else:
                    self._deplacer(-dx * self.distance * 0.6, -dy * self.distance * 0.6)
            self.souris_avant = position
        else:
            self.souris_avant = None
        pas = self.distance * duree * 0.8
        for touche, (dx, dy) in ((KeyboardButton.left(), (-pas, 0)), (KeyboardButton.right(), (pas, 0)),
                                 (KeyboardButton.up(), (0, pas)), (KeyboardButton.down(), (0, -pas))):
            if souris.isButtonDown(touche):
                self._lacher_suivi()
                self.vue.temps = TEMPS_LIBRE
                self._deplacer(dx, dy)

    def _deplacer(self, droite, avant):
        """Déplace le point visé dans le repère de la caméra (vers la droite, vers l'avant), à plat."""
        cap = math.radians(self.cap)
        self.cible[0] += droite * math.cos(cap) - avant * math.sin(cap)
        self.cible[1] += droite * math.sin(cap) + avant * math.cos(cap)

    # ---------- Suivre une fourmi ----------

    def suivre_equipe(self, equipe):
        """Touche 1 à 5 : la caméra suit une fourmi vivante de cette équipe, prise au hasard."""
        nids = self.app.graph.nids
        if equipe >= len(nids):
            return
        nid = nids[equipe]
        vivantes = [f for f in self.app.graph.fourmis if f.est_vivante and f.nid is nid]
        if self.suivie in vivantes and len(vivantes) > 1:
            vivantes.remove(self.suivie)  # appuyer encore : une autre
        if not vivantes:
            self.texte_suivi.setText(f"{nid.nom_equipe} n'a plus de fourmi en vie.")
            return
        if self.suivie is None:
            self.ancre = None  # on part de là où est la caméra
            self.envol = 1.0
        self.suivie = random.choice(vivantes)
        self.pose_suivie = None
        self._ecrire_suivi()

    def arreter_suivi(self):
        """Arrête de suivre ; la caméra remonte en douceur là où elle était avant."""
        if self.suivie is None:
            return
        self.suivie = None
        self.texte_suivi.setText("")
        vue = self._vue_depuis_camera()
        vue[0] = self.cap + ecart_angle(self.cap, vue[0])  # tourner du plus court côté
        self.vue = Ressort(vue, TEMPS_RETOUR)  # repart de là où elle est, sans saut

    def _lacher_suivi(self):
        """On se déplace : la caméra libre repart d'où elle est, sans bouger d'un coup."""
        if self.suivie is None:
            return
        self.arreter_suivi()
        self.cap, inclinaison, self.distance, *self.cible = (float(v) for v in self.vue.valeur)
        self.inclinaison = max(6, min(89, inclinaison))
        self.vue.temps = TEMPS_LIBRE

    def _changer_vue_suivi(self):
        if self.suivie is not None:
            self.yeux = not self.yeux
            self._ecrire_suivi()

    def _ecrire_suivi(self):
        fourmi = self.suivie
        if fourmi is None:
            return
        nom = NOMS_TYPES.get(type(fourmi).__name__, "une fourmi")
        etats = []
        if fourmi.bloquee:
            etats.append("bloquée !")
        if fourmi.a_nourriture:
            etats.append("porte de la nourriture")
        if fourmi.intoxication >= SEUIL_INTOXICATION:
            etats.append(f"intoxiquée à {fourmi.intoxication * 100:.0f} %")
        etat = f"  ({', '.join(etats)})" if etats else ""
        vue = "derrière elle" if not self.yeux else "à travers ses yeux"
        self.texte_suivi.setText(f"Suivi : {nom} de {fourmi.nid.nom_equipe}{etat}     "
                                 f"vue {vue} (V)     même touche : une autre     Échap : arrêter")

    def _suivre(self, duree):
        """Place la caméra derrière la fourmi suivie (ou dans sa tête), en douceur."""
        fourmi = self.suivie
        if fourmi is None:
            return
        if not fourmi.est_vivante or fourmi not in self.fourmis:
            # Morte ou disparue : une autre de la même équipe prend le relais
            nids = self.app.graph.nids
            if fourmi.nid in nids:
                ancienne = self.suivie
                self.suivie = None
                self.suivre_equipe(nids.index(fourmi.nid))
                if self.suivie is not None:
                    self.texte_suivi.setText(self.texte_suivi.getText() + "     (la précédente est morte)")
                    self.pose_suivie = None
                    return
                self.suivie = ancienne
            self.arreter_suivi()
            self.texte_suivi.setText(f"{fourmi.nid.nom_equipe} n'a plus de fourmi en vie.")
            return
        if self.pose_suivie is None:
            return
        x, y, z, cap = self.pose_suivie
        render = self.base.render
        a = math.radians(cap)
        devant = render.getRelativeVector(self.monde, Vec3(-math.sin(a), math.cos(a), 0))
        cap_scene = math.degrees(math.atan2(devant.y, devant.x))
        p = render.getRelativePoint(self.monde, Point3(x, y, z))
        corps = np.array([p.x, p.y, p.z])
        if self.ancre is None:
            camera = self.base.camera
            regard = camera.getPos(render) + camera.getQuat(render).getForward() * 10
            self.ancre = {
                "point": Ressort(corps, TEMPS_POSITION),
                "cap": Ressort(cap_scene, TEMPS_CAP),
                "recul": Ressort(self.distance_suivi, TEMPS_LIBRE),
                "camera": Ressort([*camera.getPos(render), *regard], TEMPS_ENVOL),
            }
        # Le point suivi rattrape vite la fourmi, le cap la suit lentement (elle tourne
        # souvent, parfois d'un demi-tour) : la caméra passe dans son dos sans à-coups.
        a = self.ancre
        centre = a["point"].aller(corps, duree)
        a["cap"].temps = TEMPS_CAP_YEUX if self.yeux else TEMPS_CAP
        cap_lisse = float(a["cap"].valeur)
        a["cap"].aller(cap_lisse + ecart_angle(cap_lisse, cap_scene), duree)
        d = float(a["recul"].aller(self.distance_suivi, duree))
        h = math.radians(float(a["cap"].valeur))
        devant = np.array([math.cos(h), math.sin(h), 0.0])
        haut = np.array([0.0, 0.0, 1.0])
        taille = TAILLE_FOURMIS * 26  # la longueur d'une fourmi dans la scène
        if self.yeux:
            # Juste au-dessus de sa tête : on voit ses antennes et ce qui l'attend
            position = centre + devant * taille * 0.3 + haut * taille * 0.6
            vise = position + devant * taille * 6 - haut * taille * 1.3
        else:
            position = centre - devant * d * 0.85 + haut * d * 0.5
            vise = centre + devant * d * 0.35 + haut * taille * 0.2
        # Au début, la caméra vole vers la fourmi ; ensuite elle colle à sa place
        self.envol = max(0.0, self.envol - duree)
        a["camera"].temps = 0.04 + TEMPS_ENVOL * self.envol
        camera = a["camera"].aller(np.concatenate([position, vise]), duree)
        self.base.camera.setPos(render, Point3(*camera[:3]))
        self.base.camera.lookAt(render, Point3(*camera[3:]))
        self.champ.aller(CHAMP_YEUX if self.yeux else CHAMP_SUIVI, duree)
        self.base.camLens.setNearFar(0.03 if self.yeux else 0.1, 3000)
        self.base.camLens.setFov(float(self.champ.valeur))

    # ---------- La construction ----------

    def _signature(self):
        """Change dès que la carte change (salle ajoutée, déplacée, galerie retournée...)."""
        graph, positions = self.app.graph, self.app.positions
        somme = sum(x + 3 * y for x, y in positions.values())
        return (len(graph.noeuds), len(graph.aretes), sum(a.double_sens for a in graph.aretes),
                len(graph.nids), len(positions), round(somme, 1))

    def construire(self):
        """Construit toute la scène. Refait quand la carte change (édition dans la fenêtre 2D)."""
        if self.racine is not None:
            self.racine.removeNode()
        self.stats.effacer_chemins()
        self._effacer_etiquettes()
        self.fourmis.clear()
        self.signature = self._signature()
        self.racine = self.base.render.attachNewNode("fourmiliere")
        self.diorama = Diorama(self.app.graph, self.app.positions, self.racine)
        self.monde = self.diorama.monde
        self._placer_soleil()
        self.couche_fourmis = self.monde.attachNewNode("fourmis")
        self.couche_fourmis.setMaterial(self.materiau_fourmi, 1)
        self._preparer_acide()
        self._preparer_pheromones()
        self._preparer_nourriture()
        self._preparer_etiquettes()

    def _preparer_acide(self):
        """Les nuages d'acide possibles, gardés en tableaux : une nappe par salle, une traînée par galerie.
        On n'en montre qu'une partie selon le taux d'acide ; dans une galerie, le nuage avance
        depuis le côté d'où vient l'acide."""
        d, rng = self.diorama, np.random.default_rng(11)
        self.couche_acide = B.couche(self.monde, "acide", 12)
        self.nappes = {}  # {noeud: (centres (n, 3), tailles, phases)}
        for noeud, salle in d.salle_de.items():
            n = int(np.clip(salle.rayon_fond ** 2 * 1800, 30, 200))
            r = salle.rayon_fond * 1.05 * np.sqrt(rng.random(n))
            a = rng.uniform(0, 2 * np.pi, n)
            x, y = salle.x + r * np.cos(a), salle.y + r * np.sin(a)
            z = d.relief.hauteur(x, y) + rng.uniform(0.01, 0.06, n)
            self.nappes[noeud] = (np.column_stack([x, y, z]), rng.uniform(0.06, 0.1, n), rng.random(n) * 10)
        self.trainees_acide = {}  # {arête: (centres, tailles, phases, fraction du trajet depuis arete.depart)}
        for arete, tunnel in d.tunnel_de.items():
            chemin = tunnel.chemin_hors_salles(0.8)
            if chemin is None or len(chemin) < 2:
                continue
            points, s, normales, _ = B.le_long(chemin, 0.022)
            n = len(points)
            if n == 0:
                continue
            xy = points + normales * (rng.uniform(-0.6, 0.6, n) * tunnel.demi_largeur)[:, None]
            z = d.relief.hauteur(xy[:, 0], xy[:, 1]) + rng.uniform(0.008, 0.045, n)
            tailles = tunnel.demi_largeur * rng.uniform(1.0, 1.6, n)
            depuis_depart = s if d.salle_de.get(arete.depart) is tunnel.depart else 1 - s
            self.trainees_acide[arete] = (np.column_stack([xy, z]), tailles, rng.random(n) * 10, depuis_depart)
        self.fronts = {}  # {arête: [d'où vient l'acide, part de la galerie déjà couverte 0..1]}
        self.temps_acide = ACTUALISATION_ACIDE
        self.acide_deja_la = True  # à la construction, l'acide déjà présent s'affiche d'un coup

    def _preparer_pheromones(self):
        """Les traînées possibles, une par chemin et par sorte, gardées en tableaux : elles sont
        redessinées ensemble à chaque actualisation. Un filet lumineux au milieu d'une brume."""
        self.traces = []  # [(galerie, sorte, centres (n, 3), phases (n,), couleur)]
        self.couche_pheromones = B.couche(self.monde, "pheromones", 8, vague=2.4)
        self.couche_filets = B.couche(self.monde, "filets", 9, vague=2.4, lumineuse=True)
        d = self.diorama
        relief = d.relief
        for arete, tunnel in d.tunnel_de.items():
            if tunnel.depart.marecage is not None and tunnel.arrive.marecage is not None:
                continue  # aucune phéromone dans le marécage
            # Tout le chemin, d'un centre de salle à l'autre : les traînées traversent les salles
            # et se rejoignent en leur milieu, d'où elles repartent par les autres galeries
            chemin = tunnel.chemin
            if chemin is None or len(chemin) < 3:
                continue
            points, s, normales, longueur = B.le_long(chemin, 0.007)  # serré : le filet est continu
            if len(points) < 2:
                continue
            # Dans une salle, l'écart sur le côté se resserre jusqu'au centre
            serrage = np.ones(len(points))
            for salle in (tunnel.depart, tunnel.arrive):
                distance = np.hypot(points[:, 0] - salle.x, points[:, 1] - salle.y)
                serrage = np.minimum(serrage, np.clip(distance / salle.rayon, 0.0, 1.0))
            for sorte, (couleur, cote) in TRACES.items():
                xy = points + normales * (cote * tunnel.demi_largeur * serrage)[:, None]
                z = relief.hauteur(xy[:, 0], xy[:, 1]) + self._bosses(xy) + 0.014
                for salle in (tunnel.depart, tunnel.arrive):
                    if salle.marecage is not None:  # au-dessus de l'eau d'une salle du marécage
                        dans = np.hypot(xy[:, 0] - salle.x, xy[:, 1] - salle.y) < salle.rayon
                        z[dans] = np.maximum(z[dans], G.NIVEAU_EAU + 0.012)
                # La phase grandit le long du chemin : une vague de lumière court sur la traînée.
                # "depuis_depart" : la fraction de chaque point, comptée depuis le départ de l'arête
                depuis_depart = s if d.salle_de.get(arete.depart) is tunnel.depart else 1 - s
                self.traces.append((arete, sorte, np.column_stack([xy, z]), s * longueur / 0.05,
                                    np.array(M.lineaire(couleur)), depuis_depart))
        self.couche_halos = B.couche(self.monde, "intoxication", 14)
        self.couche_bulles = B.couche(self.monde, "bulles", 15, montee=0.09, anneau=True)

    def _bosses(self, xy):
        """La hauteur du bourrelet des nids en ces points (0 ailleurs) : les traînées passent dessus."""
        rayons = np.array([0.0, 0.045, 0.058, 0.08, 0.11, 0.15])  # le profil du trou, voir Diorama._nids
        hauteurs = np.array([0.006, 0.006, 0.012, 0.026, 0.018, 0.0]) * 1.3
        bosse = np.zeros(len(xy))
        for nid in self.app.graph.nids:
            salle = self.diorama.salle_de[nid]
            k = max(0.8, salle.rayon_fond / 0.22)
            r = np.hypot(xy[:, 0] - salle.x, xy[:, 1] - salle.y) / k
            bosse = np.maximum(bosse, np.interp(r, rayons, hauteurs, right=0.0))
        return bosse

    def _preparer_nourriture(self):
        self.tas = {}  # {source: [tas 3D, nombre de graines affichées]}
        self.couche_graines = self.monde.attachNewNode("graines")
        self.couche_graines.setMaterial(M.materiau(0.55), 1)
        for noeud in self.app.graph.noeuds:
            if isinstance(noeud, Nourriture):
                self.tas[noeud] = [None, -1]

    def _tas_de_graines(self, noeud, nombre):
        """Un tas de graines crème, d'autant plus haut qu'il en reste."""
        salle = self.diorama.salle_de[noeud]
        rng = np.random.default_rng(abs(hash(str(noeud.id))) % 2 ** 32)
        morceaux = []
        for k in range(nombre):
            a = k * 2.399963
            rayon = salle.rayon_fond * 0.5 * math.sqrt((k + 0.5) / GRAINES_MAX)
            x, y = salle.x + rayon * math.cos(a), salle.y + rayon * math.sin(a)
            z = self.diorama.hauteur(x, y) + 0.008 + 0.03 * (1 - rayon / (salle.rayon_fond * 0.5)) * nombre / GRAINES_MAX
            graine = M.boule((0, 0, 0), (0.014, 0.009, 0.008), GRAINES[k % 3])
            rot = M.rotations([rng.uniform(0, 6.3)], [rng.normal(0, 0.3)])[0]
            morceaux.append((graine[0] @ rot.T + [x, y, z], graine[1], graine[2]))
        tas = M.noeud(M.joindre(*morceaux), "tas") if morceaux else self.couche_graines.attachNewNode("vide")
        tas.reparentTo(self.couche_graines)
        return tas

    def _preparer_etiquettes(self):
        """Les noms et les chiffres, dessinés à plat par-dessus l'image : toujours nets et lisibles."""
        from direct.gui.OnscreenText import OnscreenText

        # [support, texte à l'écran, point 3D dans le monde, fonction qui donne le texte ou None, dernier texte]
        self.etiquettes = []
        graph, d = self.app.graph, self.diorama

        def ajouter(point, couleur, taille, texte="", fonction=None, dessous=0.0):
            # On déplace un support vide plutôt que le texte : bouger un OnscreenText
            # le fait recalculer à chaque image, ce qui coûtait plusieurs millisecondes.
            support = self.base.aspect2d.attachNewNode("etiquette")
            etiquette = OnscreenText(text=texte, pos=(0, 0), scale=taille, fg=couleur, shadow=(0, 0, 0, 0.85),
                                     align=TextNode.ACenter, mayChange=True, parent=support)
            etiquette.setZ(-dessous)  # une deuxième ligne sous la première, quel que soit le zoom
            self.etiquettes.append([support, etiquette, Point3(*point), fonction, texte])

        for nid in graph.nids:
            salle = d.salle_de[nid]
            z = d.hauteur(salle.x, salle.y)
            couleur = (*[c / 255 for c in C.clair(couleur_equipe(graph, nid), 0.35)], 1)
            ajouter((salle.x, salle.y, z + 0.55), couleur, 0.05, nid.nom_equipe)
            ajouter((salle.x, salle.y, z + 0.55), (1, 0.84, 0, 1), 0.04, fonction=lambda n=nid: f"réserve {n.stock}",
                    dessous=0.05)
        for noeud in self.tas:
            salle = d.salle_de[noeud]
            ajouter((salle.x, salle.y, d.hauteur(salle.x, salle.y) + 0.2), (0.85, 1, 0.6, 1), 0.04,
                    fonction=lambda n=noeud: str(n.quantite))
        for zone, mare in d.mare_de.items():
            x0, x1, y0, y1 = mare.limites(0.1)
            ajouter(((x0 + x1) / 2, y1, 0.12), (0.85, 0.93, 1, 1), 0.045,
                    fonction=lambda z=zone: f"{z.nom}  {z.nombre_fourmis()}/{z.capacite_max}")

    # ---------- À chaque image ----------

    def mettre_a_jour(self, duree):
        """Relit la simulation, bouge ce qui doit bouger et dessine une image 3D."""
        if self.fermee:
            return
        self.temps += duree
        if self._signature() != self.signature:
            # La carte a changé dans la fenêtre 2D : on attend qu'elle ne bouge plus, puis on refait tout
            self.attente_construction += duree
            if self.attente_construction >= ATTENTE_RECONSTRUCTION:
                self.attente_construction = 0.0
                self.construire()
        else:
            self.attente_construction = 0.0
        self._commandes(duree)
        self._lisser_camera(duree)
        self._mettre_a_jour_fourmis()
        self._suivre(duree)
        self._mettre_a_jour_acide(duree)
        self.temps_textes += duree
        if self.temps_textes >= ACTUALISATION:
            self.temps_textes = 0.0
            self._mettre_a_jour_pheromones()
            self._mettre_a_jour_textes()
            self._ecrire_suivi()
            self.stats.mettre_a_jour()
        for zone, eau in self.diorama.eaux:
            # Bleue quand le marécage est vide, olive presque plein, brun-rouge plein : comme en 2D
            teinte = C.couleur_eau(zone.taux_remplissage())
            if eau.getPythonTag("teinte") != teinte:  # changer la couleur seulement quand elle change
                eau.setPythonTag("teinte", teinte)
                eau.setColorScale(*(np.array(M.lineaire(teinte)) * 0.8), 1)
        for noeud, tas in self.tas.items():
            nombre = math.ceil(GRAINES_MAX * max(0.0, min(1.0, noeud.quantite / max(1, noeud.quantite_initiale))))
            if nombre != tas[1]:
                if tas[0] is not None:
                    tas[0].removeNode()
                tas[:] = [self._tas_de_graines(noeud, nombre), nombre]
        self._placer_etiquettes()
        self.stats.placer_nom()
        self.base.taskMgr.step()

    def _position(self, fourmi, numero):
        """(x, y, z, cap) d'une fourmi sur le diorama, en mètres."""
        d = self.diorama
        if isinstance(fourmi.position, Arete):
            tunnel = d.tunnel_de.get(fourmi.position)
            origine = d.salle_de.get(fourmi.noeud_origine)
            if tunnel is not None and origine is not None:
                aller = tunnel.depart is origine
                s = fourmi.progression if aller else 1 - fourmi.progression
                px, py, dx, dy = d.point(tunnel, s)
                longueur = math.hypot(dx, dy) or 1
                dx, dy = (dx / longueur, dy / longueur) if aller else (-dx / longueur, -dy / longueur)
                ecart = (numero % 3 - 1) * tunnel.demi_largeur * 0.6  # trois files, comme en 2D
                x, y = px - dy * ecart, py + dx * ecart
                z = d.hauteur(x, y)
                if tunnel.depart.marecage is not None and tunnel.arrive.marecage is not None:
                    z = max(z, G.NIVEAU_EAU - 0.012)  # pas de passerelle en 3D : elles nagent, à moitié dans l'eau
                return x, y, z, cap_vers(dx, dy)
        # Dans une salle : la même place qu'en 2D, ramenée au fond plat de la salle
        noeud = fourmi.position
        salle = d.salle_de.get(noeud)
        if salle is None:
            return 0, 0, 0, 0
        x2, y2, angle = self.app._sur_noeud(numero, fourmi)
        cx, cy = self.app.positions[noeud]
        facteur = 0.01 * salle.rayon_fond / 0.22
        x, y = salle.x + (x2 - cx) * facteur, salle.y - (y2 - cy) * facteur
        z = d.hauteur(x, y)
        if salle.marecage is not None:
            z = max(z, G.NIVEAU_EAU + 0.004)
        return x, y, z, -(math.degrees(angle) + 90)

    def _mettre_a_jour_fourmis(self):
        app = self.app
        en_marche = app.vitesse > 0 and app.etat == GameState.SIMULATION
        presentes = set()
        malades = []  # (x, y, z, intoxication, numéro) des fourmis intoxiquées
        for fourmi in app.graph.fourmis:
            presentes.add(fourmi)
            fourmi3d = self.fourmis.get(fourmi)
            if fourmi3d is None:
                couleur = couleur_equipe(app.graph, fourmi.nid) if fourmi.nid in app.graph.nids else C.COULEURS_EQUIPES[0]
                modele = self.modeles.modele(fourmi.type_fourmi, couleur)  # la carapace est assombrie dans le modèle
                fourmi3d = self.fourmis[fourmi] = Fourmi3D(modele, self.couche_fourmis, fourmi.poid, TAILLE_FOURMIS)
            numero = app.numeros.get(fourmi, 0)
            x, y, z, cap = self._position(fourmi, numero)
            if fourmi is self.suivie:
                self.pose_suivie = (x, y, z, cap)
            vivante = fourmi.est_vivante
            roulis = 0.0
            if vivante and fourmi.intoxication >= SEUIL_INTOXICATION and not app._estompee(fourmi):
                malades.append((x, y, z, fourmi.intoxication, numero))
                roulis = math.sin(self.temps * 9 + numero) * 22 * fourmi.intoxication  # elle titube
            fourmi3d.placer(
                x, y, cap, app.compteur_images * VITESSE_PATTES + numero, vivante and fourmi.attente <= 0 and en_marche,
                morte=not vivante, intoxication=fourmi.intoxication, charge=fourmi.a_nourriture,
                acide=getattr(fourmi, "a_acide", True), abandon=fourmi.abandon, estompee=app._estompee(fourmi),
                roulis=roulis, bloquee=fourmi.bloquee,
            )
            fourmi3d.noeud.setZ(fourmi3d.noeud.getZ() + z)
        for fourmi in [f for f in self.fourmis if f not in presentes]:
            self.fourmis.pop(fourmi).retirer()
        self._mettre_a_jour_intoxication(malades)

    def _mettre_a_jour_acide(self, duree):
        """Les nuages d'acide : plus nombreux, plus grands et plus opaques quand le taux monte.
        Dans une galerie, le nuage avance depuis le côté d'où vient l'acide et la remplit
        quand l'acide devient assez fort pour gagner la salle d'en face."""
        self.temps_acide += duree
        if self.temps_acide < ACTUALISATION_ACIDE:
            return
        pas, self.temps_acide = self.temps_acide, 0.0
        centres, tailles, couleurs, phases = [], [], [], []

        def ajouter(c, t, taux, phase, part=None):
            force = min(1.0, taux)
            couleur = ACIDE_FAIBLE * (1 - force) + ACIDE_FORT * force
            alpha = (0.2 + 0.5 * force) * (np.ones(len(c)) if part is None else part)
            centres.append(c)
            tailles.append(t * (0.75 + 0.55 * force))
            phases.append(phase)
            couleurs.append(np.column_stack([np.tile(couleur, (len(c), 1)), alpha]))

        for noeud, (c, t, phase) in self.nappes.items():
            if noeud.taux_acide > 0:
                k = max(4, int(len(c) * (0.3 + 0.7 * min(1.0, noeud.taux_acide))))
                ajouter(c[:k], t[:k], noeud.taux_acide, phase[:k])
        for arete in [a for a in self.fronts if a.taux_acide <= 0]:
            del self.fronts[arete]
        avance = pas * 0.7 * max(0.5, self.app.vitesse)
        for arete, (c, t, phase, s) in self.trainees_acide.items():
            taux = arete.taux_acide
            if taux <= 0:
                continue
            voulu = min(1.0, max(0.15, taux / SEUIL_CONTAGION))
            front = self.fronts.get(arete)
            if front is None:
                depart, arrive = arete.depart.taux_acide > 0, arete.arrive.taux_acide > 0
                source = "deux" if depart and arrive else "depart" if depart else "arrive" if arrive else "milieu"
                front = self.fronts[arete] = [source, voulu if self.acide_deja_la else 0.0]
            front[1] = min(voulu, front[1] + avance) if front[1] < voulu else voulu
            source, couvert = front
            # Jusqu'où le nuage doit être arrivé pour couvrir chaque petit nuage
            besoin = {"depart": s, "arrive": 1 - s, "deux": 2 * np.minimum(s, 1 - s),
                      "milieu": 2 * np.abs(s - 0.5)}[source]
            part = np.clip((couvert * 1.1 - besoin) / 0.1, 0.0, 1.0)  # le bout du nuage s'estompe
            garder = part > 0
            if garder.any():
                ajouter(c[garder], t[garder], taux, phase[garder], part[garder])
        self.acide_deja_la = False
        objet = None
        if centres:
            objet = B.nuages(np.vstack(centres), np.concatenate(tailles), np.vstack(couleurs),
                             np.concatenate(phases), "acide")
        B.remplacer(self.couche_acide, objet)

    def _mettre_a_jour_pheromones(self):
        en_avant = self.app.en_avant
        halos, filets = [[], [], [], []], [[], [], [], []]
        parcourue = self.app.effets.traces
        for arete, sorte, centres, phases, couleur, depuis_depart in self.traces:
            nettes = estompees = 0.0
            for (nid, type_pheromone), pheromone in arete.pheromones.items():
                if type_pheromone is sorte:
                    if en_avant and nid not in en_avant:
                        estompees += pheromone.quantite
                    else:
                        nettes += pheromone.quantite
            if nettes > 0:  # plus il y a de phéromone, plus la brume est large et dense
                q = min(nettes, 30) / 30
                taille, alpha = 0.03 + 0.035 * q, 0.3 + 0.35 * q
            elif estompees > 0:  # seulement des équipes qui ne sont pas mises en avant
                q, taille, alpha = 0.0, 0.02, 0.1
            else:
                continue
            # Seulement la partie que la fourmi a déjà parcourue (depuis un bout, ou les deux)
            p_depart, p_arrivee = parcourue.parts(arete, sorte)
            if p_depart + p_arrivee < 1:
                garder = (depuis_depart <= p_depart) | (depuis_depart >= 1 - p_arrivee)
                if not garder.any():
                    continue
                centres, phases = centres[garder], phases[garder]
            n = len(centres)
            m = len(centres[::3])  # la brume autour : moins de nuages, plus grands
            for liste, valeurs in zip(halos, (centres[::3], np.full(m, taille), np.tile((*couleur, alpha), (m, 1)),
                                              phases[::3])):
                liste.append(valeurs)
            if nettes > 0:  # le filet : un fil fin et lumineux au coeur de la brume
                for liste, valeurs in zip(filets, (centres + (0, 0, 0.002), np.full(n, 0.007 + 0.004 * q),
                                                   np.tile((*(couleur * 1.3), 0.45 + 0.4 * q), (n, 1)), phases)):
                    liste.append(valeurs)
        for calque, (c, t, coul, ph) in ((self.couche_pheromones, halos), (self.couche_filets, filets)):
            objet = None
            if c:
                objet = B.nuages(np.vstack(c), np.concatenate(t), np.vstack(coul), np.concatenate(ph), "traces")
            B.remplacer(calque, objet)

    def _mettre_a_jour_intoxication(self, malades):
        """Un halo vert et des bulles qui montent au-dessus des fourmis intoxiquées, comme en 2D."""
        if not malades:
            B.remplacer(self.couche_halos, None)
            B.remplacer(self.couche_bulles, None)
            return
        m = np.array(malades)  # (x, y, z, intoxication, numéro)
        x, y, z, dose, numero = m.T
        halo = np.column_stack([np.tile(ACIDE_FORT, (len(m), 1)), 0.18 + 0.4 * dose])
        B.remplacer(self.couche_halos, B.nuages(np.column_stack([x, y, z + 0.022]), 0.03 + 0.03 * dose, halo,
                                                numero * 0.37, "halos"))
        bulles = np.repeat(np.column_stack([x, y, z + 0.035]), 2, axis=0) + np.tile([(-0.006, 0, 0), (0.006, 0, 0)],
                                                                                 (len(m), 1))
        phases = np.repeat(numero * 0.37, 2) + np.tile([0.0, 0.5], len(m))
        B.remplacer(self.couche_bulles, B.nuages(bulles, 0.0065, (*BULLE, 0.9), phases, "bulles"))

    def _placer_etiquettes(self):
        """Projette chaque point 3D sur l'écran ; les textes derrière la caméra sont cachés."""
        lentille = self.base.camLens
        camera = self.base.cam
        ratio = self.base.getAspectRatio()
        for support, _, point, _, _ in self.etiquettes:
            p = camera.getRelativePoint(self.monde, point)
            ecran = Point2()
            if p.y > 0 and lentille.project(p, ecran):
                support.setPos(ecran.x * ratio, 0, ecran.y)
                support.show()
            else:
                support.hide()

    def _effacer_etiquettes(self):
        for support, etiquette, _, _, _ in self.etiquettes:
            etiquette.destroy()
            support.removeNode()
        self.etiquettes = []

    def _mettre_a_jour_textes(self):
        for ligne in self.etiquettes:
            if ligne[3] is not None:
                texte = ligne[3]()
                if texte != ligne[4]:  # refaire un texte coûte cher : seulement s'il a changé
                    ligne[1].setText(texte)
                    ligne[4] = texte
        app = self.app
        if app.etat == GameState.SIMULATION and app.moteur is not None:
            from simulation.bilan import duree_lisible

            vivantes = sum(1 for f in app.graph.fourmis if f.est_vivante)
            from ui_pygame.application import texte_vitesse
            vitesse = texte_vitesse(app.vitesse)
            self.etat.setText(f"Temps {duree_lisible(app.moteur.temps)}     Vitesse {vitesse}     "
                              f"{vivantes} fourmis en vie     {app.message}")
        else:
            self.etat.setText(app.message)
