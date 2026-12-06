"""La fenêtre pygame : panneau de commande, carte, souris, clavier et animation.

Le moteur de simulation et le modèle ne changent pas : cette fenêtre lit le
graphe à chaque image et le dessine, exactement comme la version tkinter.
"""

import itertools
import math
import random

import pygame

from model.arete import Arete
from model.enums import GameState, TypeFourmi
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture
from simulation.moteur_simulation import MoteurSimulation
from ui_pygame import couleurs as C
from ui_pygame import widgets as W
from ui_pygame.decor import Terrain, bornes, couleur_equipe
from ui_pygame.dessin import texte_ombre
from ui_pygame.effets import Effets
from ui_pygame.sprites import NIVEAUX_INTOXICATION, Etat, MemoireSprites, echelle_de

IMAGES_PAR_SECONDE = 60
DUREE_IMAGE_MAX = 0.1  # en secondes : évite un grand saut si la fenêtre se fige
PAS_MANUEL = 0.5  # secondes simulées par appui sur "Un pas"
VITESSE_MAX = 20
LARGEUR_PANNEAU = 272
ZOOM_MIN, ZOOM_MAX = 0.35, 2.2
CRAN_ZOOM = 1.15  # un cran de molette multiplie le zoom par cette valeur

ECART_FOURMIS = 5.5  # unités de côté pour que les fourmis ne se cachent pas
RAYON_ATTENTE = 22  # distance entre le centre du nid et une fourmi en attente
VITESSE_PATTES = 0.28  # avance du mouvement des pattes à chaque image
SEUIL_BULLES = 0.15  # intoxication à partir de laquelle des bulles montent

DISTANCE_MIN_NOEUDS = 40
RAYON_CLIC = 24
PIXELS_PAR_LONGUEUR = 25  # convertit une distance sur la carte en longueur d'arête
QUANTITE_NOURRITURE = 100

# Les fourmis réglables : (type, nom, nombre proposé, poids pour l'icône)
TYPES = (
    (TypeFourmi.EXPLORATRICE, "Exploratrices", 10, 1),
    (TypeFourmi.POMPIER, "Pompiers", 2, 3),
    (TypeFourmi.GUERRIERE, "Guerrières", 1, 2),
    (TypeFourmi.VOLEUSE, "Voleuses", 1, 1.5),
)
MODES = (("Salle", "salle"), ("Nid", "nid"), ("Nourriture", "nourriture"), ("Arête", "arete"))
AIDES = {
    "salle": "Cliquez dans le vide pour ajouter une salle",
    "nid": "Cliquez dans le vide pour ajouter un nid",
    "nourriture": "Cliquez dans le vide pour ajouter de la nourriture",
    "arete": "Cliquez sur la salle de départ puis sur celle d'arrivée",
}
RACCOURCIS = (
    "Clic droit + glisser : déplacer la carte",
    "Molette : zoom    F : tout voir",
    "Espace : pause    N : un pas",
    "Entrée : lancer / arrêter    A : acide",
)


class Camera:
    """Passe des coordonnées du monde (celles du JSON) à celles de l'écran."""

    def __init__(self):
        self.zoom = 1.0
        self.x = self.y = 0.0  # point du monde affiché en haut à gauche de la vue
        self.vue = pygame.Rect(0, 0, 1, 1)

    def ecran(self, p):
        return (self.vue.x + (p[0] - self.x) * self.zoom, self.vue.y + (p[1] - self.y) * self.zoom)

    def monde(self, p):
        return ((p[0] - self.vue.x) / self.zoom + self.x, (p[1] - self.vue.y) / self.zoom + self.y)

    def cadrer(self, rect_monde):
        """Choisit le zoom et la position pour voir tout le rectangle."""
        x0, y0, x1, y1 = rect_monde
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, min(self.vue.w / (x1 - x0), self.vue.h / (y1 - y0))))
        self.x = (x0 + x1) / 2 - self.vue.w / 2 / self.zoom
        self.y = (y0 + y1) / 2 - self.vue.h / 2 / self.zoom

    def zoomer(self, facteur, autour):
        """Change le zoom en gardant immobile le point du monde sous la souris."""
        avant = self.monde(autour)
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, self.zoom * facteur))
        self.x = avant[0] - (autour[0] - self.vue.x) / self.zoom
        self.y = avant[1] - (autour[1] - self.vue.y) / self.zoom


def police(taille, gras=False):
    return pygame.font.SysFont("segoeui", taille, bold=gras)


def creer_terre():
    """Un motif de terre de 256 pixels, répété sur tout le fond."""
    taille = 256
    motif = pygame.Surface((taille, taille))
    motif.fill(C.SOL)
    hasard = random.Random(3)
    for _ in range(700):
        x, y, r = hasard.uniform(0, taille), hasard.uniform(0, taille), hasard.uniform(1.5, 7)
        couleur = hasard.choice(C.SOL_TACHES)
        # Dessinée aussi de l'autre côté du bord : le motif se raccorde sans couture
        for dx in (-taille, 0, taille):
            for dy in (-taille, 0, taille):
                pygame.draw.circle(motif, couleur, (x + dx, y + dy), r)
    for _ in range(1400):
        x, y = hasard.randrange(taille), hasard.randrange(taille)
        motif.set_at((x, y), C.clair(C.SOL, hasard.uniform(0.05, 0.25)))
    return motif


class Application:
    def __init__(self, graph, positions):
        pygame.init()
        pygame.display.set_caption("Fourmilière")
        largeur_bureau, hauteur_bureau = pygame.display.get_desktop_sizes()[0]
        taille = (min(1600, largeur_bureau - 60), min(960, hauteur_bureau - 90))
        self.ecran = pygame.display.set_mode(taille, pygame.RESIZABLE)
        self.horloge = pygame.time.Clock()

        self.graph = graph
        self.positions = positions
        self.etat = GameState.CONSTRUCTION
        self.moteur = None
        self.en_marche = True

        self.mode = "arete"
        self.double_sens = True
        self.mode_acide = False
        self.vitesse = 1
        self.vitesse_avant_pause = 1
        self.noeud_depart = None
        self.message = ""
        self.deplacement = None  # dernier point de la souris pendant un glisser
        self.temps = 0.0  # secondes affichées, pour les reflets, nuages et pattes
        self.compteur_images = 0

        self.polices = {
            "titre": police(26, True),
            "section": police(13, True),
            "bouton": police(15),
            "gras": police(16, True),
            "aide": police(12),
            "message": police(15, True),
        }
        self.terre = creer_terre()
        self.sprites = MemoireSprites()
        self.terrain = Terrain(graph, positions)
        self.effets = Effets(graph, positions)
        self.couche = None  # (image du décor, coin du monde, zoom) ou None à refaire
        self.numeros = {}  # {fourmi: numéro fixe, pour sa file et son rythme}
        self.angles = {}  # {fourmi: direction dans laquelle elle regarde}
        self.prochain_numero = itertools.count()

        self.camera = Camera()
        self._creer_widgets()
        self._placer(self.ecran.get_size())
        self.camera.cadrer(bornes(positions))
        pygame.display.set_icon(self._icone(TypeFourmi.EXPLORATRICE, C.COULEURS_EQUIPES[0], 1.0))
        self._actualiser_message()

    # ---------- Le panneau ----------

    def _icone(self, type_fourmi, couleur, echelle, angle=0.0):
        return self.sprites.image(Etat(type_fourmi, couleur, 1, 0), echelle, angle)

    def _creer_widgets(self):
        en_construction = lambda: self.etat != GameState.SIMULATION
        en_simulation = lambda: self.etat == GameState.SIMULATION

        self.btn_lancer = W.Bouton(
            lambda: "Arrêter" if en_simulation() else "Lancer la simulation",
            self._basculer_simulation,
            icone=lambda e, r, c: (W.picto_arret if en_simulation() else W.picto_lecture)(e, r, c),
        )
        self.btn_lancer.actif = lambda: en_simulation() or self._pret()
        self.curseur = W.Curseur(lambda: self.vitesse, self._regler_vitesse, 0, VITESSE_MAX)
        self.btn_pause = W.Bouton(
            lambda: "Reprendre" if self.vitesse == 0 else "Pause",
            self._basculer_pause,
            icone=lambda e, r, c: (W.picto_lecture if self.vitesse == 0 else W.picto_pause)(e, r, c),
        )
        self.btn_pas = W.Bouton("Un pas", self._un_pas, icone=W.picto_pas)
        self.btn_pas.actif = en_simulation
        self.btn_acide = W.Bouton("Poser de l'acide", self._basculer_acide, enfonce=lambda: self.mode_acide, icone=W.picto_goutte)

        self.compteurs = {}
        for type_fourmi, nom, valeur, poid in TYPES:
            icone = self._icone(type_fourmi, C.COULEURS_EQUIPES[0], echelle_de(poid, 0.92))
            compteur = W.Compteur(nom, icone, valeur)
            compteur.actif = en_construction
            self.compteurs[type_fourmi] = compteur

        self.btn_modes = []
        for texte, mode in MODES:
            bouton = W.Bouton(texte, lambda m=mode: self._choisir_mode(m), enfonce=lambda m=mode: self.mode == m)
            bouton.actif = en_construction
            self.btn_modes.append(bouton)
        self.case_sens = W.Case("Double sens", self._basculer_sens, enfonce=lambda: self.double_sens)
        self.case_sens.actif = en_construction

        self.widgets = [self.btn_lancer, self.curseur, self.btn_pause, self.btn_pas, self.btn_acide,
                        *self.compteurs.values(), *self.btn_modes, self.case_sens]

    def _placer(self, taille):
        largeur, hauteur = taille
        self.camera.vue = pygame.Rect(LARGEUR_PANNEAU, 0, max(1, largeur - LARGEUR_PANNEAU), hauteur)
        x, l = 16, LARGEUR_PANNEAU - 32
        self.y_sections = {}
        self.btn_lancer.placer(x, 84, l, 42)
        self.curseur.placer(x, 156, l, 26)
        moitie = (l - 8) // 2
        self.btn_pause.placer(x, 192, moitie, 34)
        self.btn_pas.placer(x + moitie + 8, 192, moitie, 34)
        self.btn_acide.placer(x, 234, l, 34)
        self.y_sections["SIMULATION"] = 62
        self.y_sections["FOURMIS PAR NID"] = 286
        for i, compteur in enumerate(self.compteurs.values()):
            compteur.placer(x, 308 + i * 40, l, 36)
        self.y_sections["CONSTRUIRE"] = 476
        for i, bouton in enumerate(self.btn_modes):
            bouton.placer(x + (i % 2) * (moitie + 8), 498 + (i // 2) * 40, moitie, 34)
        self.case_sens.placer(x, 580, l, 26)
        self.y_sections["ÉQUIPES"] = 620

    # ---------- Les actions ----------

    def _pret(self):
        a_un_nid = len(self.graph.nids) > 0
        a_de_la_nourriture = any(isinstance(n, Nourriture) for n in self.graph.noeuds)
        return a_un_nid and a_de_la_nourriture

    def _actualiser_message(self):
        if self.etat == GameState.SIMULATION:
            self.message = "Simulation en cours"
        elif self.mode_acide:
            self.message = "Cliquez sur une salle pour y poser de l'acide"
        elif not self._pret():
            self.message = "Ajoutez au moins un nid et de la nourriture"
        else:
            self.message = AIDES[self.mode]

    def _regler_vitesse(self, valeur):
        self.vitesse = valeur
        if valeur > 0:
            self.vitesse_avant_pause = valeur

    def _basculer_pause(self):
        if self.vitesse > 0:
            self.vitesse = 0
        else:
            self.vitesse = self.vitesse_avant_pause or 1

    def _un_pas(self):
        if self.etat != GameState.SIMULATION:
            return
        self.vitesse = 0
        self.moteur.avancer(PAS_MANUEL)
        self.compteur_images += 1
        self.temps += PAS_MANUEL
        self.message = f"En pause : chaque pas avance de {PAS_MANUEL} s"

    def _basculer_acide(self):
        self.mode_acide = not self.mode_acide
        self.noeud_depart = None
        self._actualiser_message()

    def _basculer_sens(self):
        self.double_sens = not self.double_sens

    def _choisir_mode(self, mode):
        self.mode = mode
        self.mode_acide = False
        self.noeud_depart = None
        self._actualiser_message()

    def _basculer_simulation(self):
        if self.etat == GameState.SIMULATION:
            self._arreter()
        else:
            self._lancer()

    def _lancer(self):
        effectifs = [self.compteurs[t].valeur for t, *_ in TYPES]
        if sum(effectifs) == 0:
            self.message = "Choisissez au moins une fourmi"
            return
        exploratrices, pompiers, guerrieres, voleuses = effectifs
        self.noeud_depart = None
        self.etat = GameState.SIMULATION
        self.moteur = MoteurSimulation(self.graph, self.etat, exploratrices, pompiers, guerrieres, voleuses)
        self.moteur.start_sim()
        if self.vitesse == 0:
            self.vitesse = self.vitesse_avant_pause or 1
        self._actualiser_message()

    def _arreter(self):
        self.moteur.stop_sim()
        self.etat = GameState.CONSTRUCTION
        self.numeros.clear()
        self.angles.clear()
        self._actualiser_message()

    # ---------- La carte : clics et édition ----------

    def _noeud_proche(self, p, distance_max):
        plus_proche = min(self.graph.noeuds, key=lambda n: math.dist(p, self.positions[n]), default=None)
        if plus_proche is None or math.dist(p, self.positions[plus_proche]) > distance_max:
            return None
        return plus_proche

    def _clic_carte(self, pos):
        p = self.camera.monde(pos)
        if self.mode_acide:
            noeud = self._noeud_proche(p, RAYON_CLIC)
            if noeud is not None:
                self.graph.poser_acide(noeud)
            return
        if self.etat == GameState.SIMULATION:
            return  # le graphe ne change pas pendant la simulation
        if self.mode == "arete":
            self._clic_arete(self._noeud_proche(p, RAYON_CLIC))
        else:
            self._ajouter_noeud(p)

    def _ajouter_noeud(self, p):
        if self._noeud_proche(p, DISTANCE_MIN_NOEUDS) is not None:
            self.message = "Trop près d'une autre salle"
            return
        if self.mode == "nid":
            noeud = Nid(f"Equipe {len(self.graph.nids) + 1}")
            self.graph.ajouter_nid(noeud)
        elif self.mode == "nourriture":
            noeud = Nourriture(QUANTITE_NOURRITURE)
        else:
            noeud = Noeud()
        self.graph.ajouter_noeud(noeud)
        self.positions[noeud] = p
        self.couche = None
        self._actualiser_message()

    def _clic_arete(self, noeud):
        if noeud is None or noeud is self.noeud_depart:
            self.noeud_depart = None
            self._actualiser_message()
            return
        if self.noeud_depart is None:
            self.noeud_depart = noeud
            self.message = "Cliquez maintenant sur la salle d'arrivée"
            return
        depart, self.noeud_depart = self.noeud_depart, None
        self.message = self._relier(depart, noeud)
        self.couche = None

    def _relier(self, depart, arrive):
        arete = self.graph.arete_entre(depart, arrive)
        if arete is None:
            distance = math.dist(self.positions[depart], self.positions[arrive])
            arete = Arete(depart, arrive, longueur=distance / PIXELS_PAR_LONGUEUR, double_sens=self.double_sens)
            self.graph.ajouter_arete(arete)
            return "Galerie ajoutée"
        sens_inverse = arete.depart is not depart
        if not arete.double_sens and (self.double_sens or sens_inverse):
            self.graph.rendre_double_sens(arete)
            return "Galerie passée à double sens"
        return "Cette galerie existe déjà"

    # ---------- Les événements ----------

    def _evenement(self, ev):
        if ev.type == pygame.QUIT:
            self.en_marche = False
        elif ev.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED):
            self._placer(self.ecran.get_size())
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 2, 3):
            if ev.button == 1 and ev.pos[0] < LARGEUR_PANNEAU:
                for widget in self.widgets:
                    if widget.clic(ev.pos):
                        break
            elif ev.button == 1:
                self._clic_carte(ev.pos)
            else:
                self.deplacement = ev.pos
        elif ev.type == pygame.MOUSEBUTTONUP:
            self.curseur.lacher()
            self.deplacement = None
        elif ev.type == pygame.MOUSEMOTION:
            self.curseur.bouger(ev.pos)
            if self.deplacement is not None:
                dx, dy = ev.pos[0] - self.deplacement[0], ev.pos[1] - self.deplacement[1]
                self.camera.x -= dx / self.camera.zoom
                self.camera.y -= dy / self.camera.zoom
                self.deplacement = ev.pos
        elif ev.type == pygame.MOUSEWHEEL:
            pos = pygame.mouse.get_pos()
            if pos[0] < LARGEUR_PANNEAU:
                for widget in self.widgets:
                    if widget.molette(pos, ev.y):
                        break
            elif ev.y:
                self.camera.zoomer(CRAN_ZOOM ** ev.y, pos)
        elif ev.type == pygame.KEYDOWN:
            self._touche(ev.key)

    def _touche(self, touche):
        if touche == pygame.K_SPACE:
            self._basculer_pause()
        elif touche == pygame.K_n:
            self._un_pas()
        elif touche in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.btn_lancer.actif():
                self._basculer_simulation()
        elif touche == pygame.K_a:
            self._basculer_acide()
        elif touche in (pygame.K_f, pygame.K_HOME):
            self.camera.cadrer(bornes(self.positions))
        elif touche == pygame.K_ESCAPE:
            self.noeud_depart = None
            self.mode_acide = False
            self._actualiser_message()
        elif touche in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
            self._regler_vitesse(min(VITESSE_MAX, self.vitesse + 1))
        elif touche in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self._regler_vitesse(max(0, self.vitesse - 1))
        else:
            fleches = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
            if touche in fleches:
                dx, dy = fleches[touche]
                self.camera.x += dx * 80 / self.camera.zoom
                self.camera.y += dy * 80 / self.camera.zoom

    # ---------- La boucle ----------

    def executer(self):
        while self.en_marche:
            duree = min(self.horloge.tick(IMAGES_PAR_SECONDE) / 1000, DUREE_IMAGE_MAX)
            for ev in pygame.event.get():
                self._evenement(ev)
            if self.etat == GameState.SIMULATION:
                self.moteur.vitesse = self.vitesse
                self.moteur.tick(duree)
                if self.vitesse > 0:
                    self.compteur_images += 1
                    self.temps += duree
                if not self.graph.fourmis:
                    self.message = "Simulation terminée : plus de fourmis vivantes"
            else:
                self.temps += duree
            self._dessiner()
            pygame.display.flip()
        pygame.quit()

    # ---------- Le dessin ----------

    def _dessiner(self):
        ecran = self.ecran
        vue = self.camera.vue
        ecran.set_clip(vue)
        self._dessiner_terre(ecran)
        self.effets.dessiner_eau(ecran, self.camera, self.temps)
        image, coin = self._couche_decor()
        ecran.blit(image, self.camera.ecran(coin))
        self.effets.dessiner_pheromones(ecran, self.camera)
        self.effets.dessiner_acide(ecran, self.camera, self.temps)
        self.effets.dessiner_salles(ecran, self.camera, self._polices_carte(), self.temps, self.noeud_depart)
        self._dessiner_fourmis(ecran)
        self._dessiner_message(ecran)
        ecran.set_clip(None)
        self._dessiner_panneau(ecran)

    def _dessiner_terre(self, ecran):
        vue, z = self.camera.vue, self.camera.zoom
        taille = self.terre.get_width()
        debut_x = vue.x - (self.camera.x * z) % taille
        debut_y = vue.y - (self.camera.y * z) % taille
        for x in range(int(debut_x), vue.right, taille):
            for y in range(int(debut_y), vue.bottom, taille):
                ecran.blit(self.terre, (x, y))

    def _couche_decor(self):
        z = round(self.camera.zoom, 4)
        if self.couche is None or self.couche[2] != z:
            police_nom = police(max(9, round(13 * z)), True)
            image, coin = self.terrain.construire(z, police_nom)
            self.couche = (image, coin, z)
            self.sprites.vider()  # les fourmis changent de taille avec le zoom
            self.polices_carte = None
        return self.couche[0], self.couche[1]

    def _polices_carte(self):
        if getattr(self, "polices_carte", None) is None:
            z = self.camera.zoom
            self.polices_carte = {"petite": police(max(9, round(12 * z)), True), "moyenne": police(max(10, round(15 * z)), True)}
        return self.polices_carte

    # ---------- Les fourmis ----------

    def _dessiner_fourmis(self, ecran):
        z = self.camera.zoom
        vue = self.camera.vue.inflate(80, 80)
        # Les mortes d'abord : les vivantes marchent par-dessus
        for fourmi in sorted(self.graph.fourmis, key=lambda f: f.est_vivante):
            if fourmi not in self.numeros:
                self.numeros[fourmi] = next(self.prochain_numero)
            numero = self.numeros[fourmi]
            if isinstance(fourmi.position, Arete):
                x, y, angle = self._sur_arete(numero, fourmi)
            else:
                x, y, angle = self._sur_noeud(numero, fourmi)
            self.angles[fourmi] = angle
            sx, sy = self.camera.ecran((x, y))
            if not vue.collidepoint(sx, sy):
                continue

            vivante = fourmi.est_vivante
            image = 0
            if vivante and fourmi.attente <= 0:
                image = int(self.compteur_images * VITESSE_PATTES + numero) % 4
            etat = Etat(
                fourmi.type_fourmi,
                couleur_equipe(self.graph, fourmi.nid) if fourmi.nid in self.graph.nids else C.COULEURS_EQUIPES[0],
                image,
                min(NIVEAUX_INTOXICATION, round(fourmi.intoxication * NIVEAUX_INTOXICATION)) if vivante else 0,
                morte=not vivante,
                empoisonnee=fourmi.intoxication >= 1.0,
                charge=fourmi.a_nourriture,
                acide=getattr(fourmi, "a_acide", True),
                abandon=getattr(fourmi, "abandon", False),
            )
            sprite = self.sprites.image(etat, echelle_de(fourmi.poid, z), angle)
            ecran.blit(sprite, sprite.get_rect(center=(sx, sy)))

            if vivante and fourmi.intoxication >= SEUIL_BULLES:
                for i in range(2):
                    montee = (self.temps * 14 + numero * 7 + i * 7) % 14
                    pygame.draw.circle(ecran, C.clair(C.VERT_ACIDE, 0.5), (sx + (i * 6 - 3) * z, sy - (6 + montee) * z), max(1, 2 * z), 1)

        if len(self.numeros) > len(self.graph.fourmis) + 200:
            presentes = set(self.graph.fourmis)
            self.numeros = {f: n for f, n in self.numeros.items() if f in presentes}
            self.angles = {f: a for f, a in self.angles.items() if f in presentes}

    def _sur_arete(self, numero, fourmi):
        origine = fourmi.noeud_origine
        x1, y1 = self.positions[origine]
        x2, y2 = self.positions[fourmi.position.get_autre_noeud(origine)]
        angle = math.atan2(y2 - y1, x2 - x1)
        x = x1 + (x2 - x1) * fourmi.progression
        y = y1 + (y2 - y1) * fourmi.progression
        # Les fourmis marchent sur trois files : -1, 0 ou 1 fois l'écart
        ecart = (numero % 3 - 1) * ECART_FOURMIS
        return x - ecart * math.sin(angle), y + ecart * math.cos(angle), angle

    def _sur_noeud(self, numero, fourmi):
        x, y = self.positions[fourmi.position]
        if fourmi.attente > 0:
            # Les fourmis en attente font le tour de la salle, tête vers l'extérieur
            angle = numero * 2.4
            return x + RAYON_ATTENTE * math.cos(angle), y + RAYON_ATTENTE * math.sin(angle), angle
        return x, y, self.angles.get(fourmi, 0.0)

    # ---------- Le panneau et les messages ----------

    def _dessiner_message(self, ecran):
        if not self.message:
            return
        image = self.polices["message"].render(self.message, True, C.TEXTE)
        vue = self.camera.vue
        rect = image.get_rect(midbottom=(vue.centerx, vue.bottom - 14)).inflate(28, 12)
        fond = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(fond, (20, 14, 10, 190), fond.get_rect(), border_radius=14)
        ecran.blit(fond, rect)
        ecran.blit(image, image.get_rect(center=rect.center))

    def _dessiner_panneau(self, ecran):
        hauteur = ecran.get_height()
        panneau = pygame.Rect(0, 0, LARGEUR_PANNEAU, hauteur)
        pygame.draw.rect(ecran, C.PANNEAU, panneau)
        pygame.draw.rect(ecran, C.PANNEAU_CLAIR, (LARGEUR_PANNEAU - 4, 0, 4, hauteur))

        titre = self.polices["titre"].render("Fourmilière", True, C.OR)
        ecran.blit(titre, (58, 14))
        icone = self._icone(TypeFourmi.GUERRIERE, C.COULEURS_EQUIPES[1], 1.0, -math.pi / 4)
        ecran.blit(icone, icone.get_rect(center=(32, 32)))

        for texte, y in self.y_sections.items():
            image = self.polices["section"].render(texte, True, C.TEXTE_DOUX)
            ecran.blit(image, (16, y))
            pygame.draw.line(ecran, C.PANNEAU_CLAIR, (16 + image.get_width() + 8, y + 9), (LARGEUR_PANNEAU - 16, y + 9), 1)

        vitesse = self.polices["bouton"].render(
            "Vitesse : pause" if self.vitesse == 0 else f"Vitesse : x{self.vitesse}", True, C.TEXTE
        )
        ecran.blit(vitesse, (16, 134))

        souris = pygame.mouse.get_pos()
        for widget in self.widgets:
            widget.dessiner(ecran, self.polices, souris)

        self._dessiner_equipes(ecran, self.y_sections["ÉQUIPES"] + 26)

        y = hauteur - 14 - len(RACCOURCIS) * 17
        for ligne in RACCOURCIS:
            image = self.polices["aide"].render(ligne, True, C.TEXTE_INACTIF)
            ecran.blit(image, (16, y))
            y += 17

    def _dessiner_equipes(self, ecran, y):
        compte = {}
        for fourmi in self.graph.fourmis:
            if fourmi.est_vivante:
                cle = (fourmi.nid, fourmi.type_fourmi)
                compte[cle] = compte.get(cle, 0) + 1
        for nid in self.graph.nids:
            couleur = couleur_equipe(self.graph, nid)
            pygame.draw.circle(ecran, couleur, (24, y + 10), 7)
            nom = self.polices["gras"].render(nid.nom_equipe, True, C.clair(couleur, 0.25))
            ecran.blit(nom, (38, y))
            reserve = self.polices["bouton"].render(f"réserve {nid.stock}", True, C.OR)
            ecran.blit(reserve, reserve.get_rect(topright=(LARGEUR_PANNEAU - 16, y + 1)))
            x = 18
            for type_fourmi, _, _, _ in TYPES:
                icone = self._icone(type_fourmi, couleur, 0.62)
                ecran.blit(icone, icone.get_rect(midleft=(x, y + 38)))
                nombre = self.polices["gras"].render(str(compte.get((nid, type_fourmi), 0)), True, C.TEXTE)
                ecran.blit(nombre, nombre.get_rect(midleft=(x + 26, y + 38)))
                x += 60
            y += 62
            if y > ecran.get_height() - 110:
                break
