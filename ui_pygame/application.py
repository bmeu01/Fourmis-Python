"""La fenêtre pygame : panneau de commande, carte, souris, clavier et animation.

Le moteur de simulation et le modèle ne changent pas : cette fenêtre lit le
graphe à chaque image et le dessine.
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
from simulation.bilan import Bilan
from simulation.duel import Comparateur, nom_salle
from simulation.etude_carte import EtudeCarte
from simulation.moteur_simulation import MoteurSimulation
from ui_pygame import couleurs as C
from ui_pygame import widgets as W
from ui_pygame.decor import Terrain, bornes, couleur_equipe
from ui_pygame.dessin import texte_ombre
from simulation.analyse_chemins import Analyse, Chemin
from ui_pygame.ecran_stats import (COULEUR_COURT, COULEUR_ENCOMBRE, COULEUR_ETAPES, COULEUR_FOURMIS,
                                   COULEUR_KRUSKAL, COULEUR_PISTE, EcranStatistiques, dessiner_chemins, dessiner_legende)
from ui_pygame.effets import Effets
from ui_pygame.fenetre_bilan import FenetreBilan
from ui_pygame.legende import Legende
from ui_pygame.onglet_duel import COULEURS as COULEURS_DUEL, dessiner_trois_chemins
from ui_pygame.sprites import NIVEAUX_INTOXICATION, Etat, MemoireSprites, echelle_de

IMAGES_PAR_SECONDE = 60
DUREE_IMAGE_MAX = 0.1  # en secondes : évite un grand saut si la fenêtre se fige
PAS_MANUEL = 0.5  # secondes simulées par appui sur "Un pas"
VITESSE_MAX = 20
# Les crans de la glissière : le ralenti (x0,25 à x0,75), puis de x1 à x20
VITESSES = (0, 0.25, 0.5, 0.75) + tuple(range(1, VITESSE_MAX + 1))


def cran_vitesse(vitesse):
    """Le numéro du cran le plus proche de cette vitesse."""
    return min(range(len(VITESSES)), key=lambda i: abs(VITESSES[i] - vitesse))


def texte_vitesse(vitesse):
    """« pause », « x0,25 », « x4 »..."""
    return "pause" if vitesse == 0 else "x" + f"{vitesse:g}".replace(".", ",")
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

# Les fourmis réglables : (type, nom, clé du preset dans le JSON, poids pour l'icône)
TYPES = (
    (TypeFourmi.EXPLORATRICE, "Exploratrices", "exploratrices", 1),
    (TypeFourmi.POMPIER, "Pompiers", "pompiers", 3),
    (TypeFourmi.GUERRIERE, "Guerrières", "guerrieres", 2),
    (TypeFourmi.VOLEUSE, "Voleuses", "voleuses", 1.5),
)
FOURMIS_MAX = 200  # par type et par nid
ALPHA_ESTOMPE = 40  # opacité (sur 255) des équipes qui ne sont pas mises en avant
ACTUALISATION_ANALYSE = 0.5  # secondes entre deux calculs des statistiques
HAUTEUR_EQUIPE = 56
MODES = (("Salle", "salle"), ("Nid", "nid"), ("Nourriture", "nourriture"), ("Arête", "arete"))
AIDES = {
    "salle": "Cliquez dans le vide pour ajouter une salle",
    "nid": "Cliquez dans le vide pour ajouter un nid",
    "nourriture": "Cliquez dans le vide pour ajouter de la nourriture",
    "arete": "Cliquez sur la salle de départ puis sur celle d'arrivée",
}
RACCOURCIS = (
    "Clic droit + glisser : déplacer la carte",
    "Molette : zoom    F : tout voir    D : vue 3D",
    "Espace : pause    N : un pas    A : acide",
    "Entrée : lancer / arrêter    B : bilan    C : continuer",
    "S : statistiques    V : cacher les chemins",
    "L : légende des couleurs",
    "1 à 5 : mettre en avant    0 : tout montrer",
)
GRIS_ABANDON = (128, 122, 116)  # les fourmis d'une équipe perdue pâlissent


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


def creer_polices():
    return {
        "grand": police(54, True),
        "titre": police(26, True),
        "section": police(13, True),
        "bouton": police(15),
        "gras": police(16, True),
        "aide": police(12),
        "message": police(15, True),
    }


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
    """La fenêtre d'une carte. executer() renvoie "cartes" pour revenir à l'accueil."""

    def __init__(self, ecran, graph, positions, infos=None, polices=None, terre=None, avec_3d=False, vue3d=None):
        self.ecran = ecran
        self.horloge = pygame.time.Clock()
        self.infos = infos or {}
        pygame.display.set_caption(f"Fourmilière : {self.infos.get('nom', 'carte')}")
        self.suite = "quitter"  # ce que fait le lanceur après la fermeture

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
        self.fenetre_bilan = None  # la fenêtre de fin, quand elle est ouverte
        self.dernier_bilan = None  # pour la rouvrir avec la touche B
        self.exclamations = {}  # {taille: image du point d'exclamation des fourmis bloquées}
        self.en_avant = set()  # les nids des équipes mises en avant (vide : toutes)
        self.rects_equipes = []  # [(rectangle cliquable, nid)] du panneau
        self.estompees = {}  # {image de fourmi: la même, transparente}
        self.analyse = None  # les statistiques des chemins, pendant la simulation
        self.temps_analyse = 0.0
        self.ecran_stats = None  # l'écran de statistiques, quand il est ouvert
        self.chemins_affiches = None  # (nid, nourriture) dont les chemins sont dessinés
        self.comparateur = Comparateur(graph)  # fourmis contre Dijkstra, aussi montré en 3D
        self.onglet_stats = "comparaison"
        self.duel_affiche = False  # les trois chemins de la comparaison sont dessinés
        self.etude = None  # les valeurs médianes de l'onglet "Cette carte"
        self.vue3d = None  # la fenêtre 3D (Panda3D), quand elle est ouverte

        self.polices = polices or creer_polices()
        self.legende = Legende(self.polices, self._exclamation)  # L : ce que veulent dire les couleurs
        self.terre = terre or creer_terre()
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
        if vue3d is not None:
            self._reprendre_3d(vue3d)
        elif avec_3d:
            self._ouvrir_3d()

    # ---------- La fenêtre 3D ----------

    @property
    def avec_3d(self):
        return self.vue3d is not None

    def _ouvrir_3d(self):
        """Ouvre la fenêtre 3D à côté. Elle relit la même simulation à chaque image."""
        try:
            from ui_3d.vue import Vue3D  # Panda3D n'est chargé que si on le demande
        except ImportError:
            self.message = "Vue 3D impossible : installez Panda3D avec  pip install panda3d"
            return
        self.message = "Ouverture de la vue 3D..."  # la construire prend une ou deux secondes
        self._dessiner()
        pygame.display.flip()
        try:
            self.vue3d = Vue3D(self)
        except Exception as erreur:  # pas de carte graphique compatible, par exemple
            print(f"Vue 3D impossible : {erreur!r}")
            self.message = "La fenêtre 3D n'a pas pu s'ouvrir (voir la console)"
            self.vue3d = None
            return
        pygame.display.set_caption(f"Fourmilière : {self.infos.get('nom', 'carte')}  (+ vue 3D)")
        self._actualiser_message()

    def _reprendre_3d(self, vue3d):
        """La fenêtre 3D de la carte précédente est déjà ouverte : elle change de décor."""
        self.vue3d = vue3d
        self._dessiner()
        pygame.display.flip()
        vue3d.changer_de_carte(self)
        pygame.display.set_caption(f"Fourmilière : {self.infos.get('nom', 'carte')}  (+ vue 3D)")

    def _fermer_3d(self):
        if self.vue3d is not None:
            self.vue3d.fermer()
            self.vue3d = None
        pygame.display.set_caption(f"Fourmilière : {self.infos.get('nom', 'carte')}")

    def _basculer_3d(self):
        if self.vue3d is None:
            self._ouvrir_3d()
        else:
            self._fermer_3d()

    def _mettre_a_jour_3d(self, duree):
        if self.vue3d is None:
            return
        if self.vue3d.fermee:  # fermée avec sa croix
            self._fermer_3d()
            return
        self.vue3d.mettre_a_jour(duree)

    # ---------- Le panneau ----------

    def _icone(self, type_fourmi, couleur, echelle, angle=0.0):
        return self.sprites.image(Etat(type_fourmi, couleur, 1, 0), echelle, angle)

    def _creer_widgets(self):
        en_construction = lambda: self.etat != GameState.SIMULATION
        en_simulation = lambda: self.etat == GameState.SIMULATION

        def texte_lancer():
            if self._terminee():
                return "Nouvelle partie"
            return "Arrêter" if en_simulation() else "Lancer la simulation"

        self.btn_lancer = W.Bouton(
            texte_lancer,
            self._basculer_simulation,
            icone=lambda e, r, c: (W.picto_arret if en_simulation() else W.picto_lecture)(e, r, c),
        )
        self.btn_lancer.actif = lambda: en_simulation() or self._pret()
        # La glissière règle le numéro du cran, pas directement la vitesse
        self.curseur = W.Curseur(lambda: cran_vitesse(self.vitesse),
                                 lambda cran: self._regler_vitesse(VITESSES[cran]), 0, len(VITESSES) - 1)
        def texte_pause():
            if self._peut_continuer():
                return "Continuer"
            return "Reprendre" if self.vitesse == 0 else "Pause"

        self.btn_pause = W.Bouton(
            texte_pause,
            self._basculer_pause,
            icone=lambda e, r, c: (W.picto_lecture if self.vitesse == 0 or self._peut_continuer()
                                   else W.picto_pause)(e, r, c),
        )
        self.btn_pas = W.Bouton("Un pas", self._un_pas, icone=W.picto_pas)
        self.btn_pas.actif = lambda: en_simulation() and not self._terminee()
        self.btn_acide = W.Bouton("Acide", self._basculer_acide, enfonce=lambda: self.mode_acide, icone=W.picto_goutte)
        self.btn_stats = W.Bouton("Statistiques", self._basculer_stats, enfonce=lambda: self.ecran_stats is not None,
                                  icone=W.picto_graphique)
        self.btn_stats.actif = lambda: bool(self.graph.nids)
        self.btn_cartes = W.Bouton("Cartes", self._changer_de_carte, icone=W.picto_cartes)

        preset = self.infos.get("preset", {})
        self.compteurs = {}
        for type_fourmi, nom, cle, poid in TYPES:
            icone = self._icone(type_fourmi, C.COULEURS_EQUIPES[0], echelle_de(poid, 0.92))
            compteur = W.Compteur(nom, icone, preset.get(cle, 1), maximum=FOURMIS_MAX)
            compteur.actif = en_construction
            self.compteurs[type_fourmi] = compteur

        self.btn_modes = []
        for texte, mode in MODES:
            bouton = W.Bouton(texte, lambda m=mode: self._choisir_mode(m), enfonce=lambda m=mode: self.mode == m)
            bouton.actif = en_construction
            self.btn_modes.append(bouton)
        self.case_sens = W.Case("Double sens", self._basculer_sens, enfonce=lambda: self.double_sens)
        self.case_sens.actif = en_construction

        self.widgets = [self.btn_lancer, self.curseur, self.btn_pause, self.btn_pas, self.btn_acide, self.btn_stats,
                        *self.compteurs.values(), *self.btn_modes, self.case_sens, self.btn_cartes]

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
        self.btn_acide.placer(x, 234, moitie, 34)
        self.btn_stats.placer(x + moitie + 8, 234, moitie, 34)
        self.y_sections["SIMULATION"] = 62
        self.y_sections["FOURMIS PAR NID"] = 286
        for i, compteur in enumerate(self.compteurs.values()):
            compteur.placer(x, 308 + i * 40, l, 36)
        self.y_sections["CONSTRUIRE"] = 476
        for i, bouton in enumerate(self.btn_modes):
            bouton.placer(x + (i % 2) * (moitie + 8), 498 + (i // 2) * 40, moitie, 34)
        self.case_sens.placer(x, 580, moitie, 26)
        self.btn_cartes.placer(x + moitie + 8, 576, moitie, 34)
        self.y_sections["ÉQUIPES"] = 624
        if self.ecran_stats is not None:
            self.ecran_stats.placer(self.camera.vue)

    # ---------- Les actions ----------

    def _pret(self):
        a_un_nid = len(self.graph.nids) > 0
        a_de_la_nourriture = any(isinstance(n, Nourriture) for n in self.graph.noeuds)
        return a_un_nid and a_de_la_nourriture

    def _terminee(self):
        return self.etat == GameState.SIMULATION and self.moteur.terminee

    def _peut_continuer(self):
        """La partie s'est arrêtée parce qu'il ne reste qu'une équipe : elle peut continuer seule."""
        return self._terminee() and self.moteur.peut_prolonger()

    def _continuer(self):
        """La dernière équipe reprend seule, jusqu'à sa mort."""
        if not self._peut_continuer():
            return
        self.fenetre_bilan = None
        self.dernier_bilan = None  # sa mort ouvrira un nouveau bilan
        self.moteur.prolonger()
        if self.vitesse == 0:
            self.vitesse = self.vitesse_avant_pause or 1
        self._actualiser_message()

    def _actualiser_message(self):
        if self._peut_continuer():
            nom = self.moteur.survivante.nom_equipe
            self.message = f"Il ne reste que {nom} : C ou Continuer pour la laisser jouer seule"
        elif self._terminee():
            self.message = "Partie terminée : toutes les équipes sont éliminées"
        elif self.etat == GameState.SIMULATION and self.moteur.prolongation:
            self.message = f"{self.moteur.survivante.nom_equipe} continue seule, jusqu'à sa dernière fourmi"
        elif self.etat == GameState.SIMULATION:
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
        if self._peut_continuer():
            self._continuer()
        elif self.vitesse > 0:
            self.vitesse = 0
        else:
            self.vitesse = self.vitesse_avant_pause or 1

    def _un_pas(self):
        if not self.btn_pas.actif():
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
        if self._terminee():
            self._arreter()  # le bilan a déjà été montré
        elif self.etat == GameState.SIMULATION:
            # Arrêt à la main : le bilan est fait avant que le graphe soit remis à zéro
            bilan = Bilan(self.moteur, arretee_a_la_main=True)
            self._arreter()
            self._ouvrir_bilan(bilan)
        else:
            self._lancer()

    def _changer_de_carte(self):
        if self.etat == GameState.SIMULATION:
            self.moteur.stop_sim()
        self.suite = "cartes"
        self.en_marche = False

    # ---------- Les statistiques et la mise en avant ----------

    def _basculer_stats(self):
        if self.ecran_stats is not None:
            self.ecran_stats = None
        elif self.graph.nids:
            if self.analyse is not None:
                self.analyse.actualiser()
            self.ecran_stats = EcranStatistiques(self)
            if self.chemins_affiches is not None:
                self.ecran_stats.nid, self.ecran_stats.nourriture = self.chemins_affiches
            self.ecran_stats.placer(self.camera.vue)
        else:
            self.message = "Ajoutez un nid pour voir les statistiques"

    def _actualiser_analyse(self, duree):
        if self.analyse is None or (self.ecran_stats is None and self.chemins_affiches is None):
            return
        self.temps_analyse += duree
        if self.temps_analyse >= ACTUALISATION_ANALYSE:
            self.temps_analyse = 0.0
            self.analyse.actualiser()

    def _actualiser_duel(self, duree):
        """Fait avancer la comparaison seulement quand quelqu'un la regarde."""
        en_2d = self.ecran_stats is not None and self.onglet_stats == "comparaison"
        en_3d = self.vue3d is not None and self.vue3d.stats_ouvertes
        if en_2d or en_3d or self.duel_affiche:
            self.comparateur.avancer(duree)
        if self.ecran_stats is not None and self.onglet_stats == "carte":
            etude = self.etude_courante()
            if etude is not None:
                etude.avancer()

    def etude_courante(self):
        """L'étude de cette carte, pour le départ et la destination choisis. None sans destination."""
        duel = self.comparateur.preparer()
        if duel is None:
            return None
        if self.etude is None or not self.etude.correspond(duel):
            self.etude = EtudeCarte(self.graph, duel.nid, duel.cible)
        return self.etude

    def _basculer_en_avant(self, nid):
        """Met une équipe en avant, ou l'enlève. Sans équipe en avant, toutes sont nettes."""
        if nid in self.en_avant:
            self.en_avant.discard(nid)
        else:
            self.en_avant.add(nid)

    def _estompee(self, fourmi):
        return bool(self.en_avant) and fourmi.nid not in self.en_avant

    def _image_estompee(self, sprite):
        image = self.estompees.get(sprite)
        if image is None:
            if len(self.estompees) > 4000:
                self.estompees.clear()
            image = sprite.copy()
            image.set_alpha(ALPHA_ESTOMPE)
            self.estompees[sprite] = image
        return image

    # ---------- Le bilan ----------

    def _ouvrir_bilan(self, bilan):
        self.dernier_bilan = bilan
        # Après un arrêt à la main, la carte est déjà remise à zéro : un seul bouton
        nouvelle_partie = None if bilan.arretee_a_la_main else self._nouvelle_partie
        self.fenetre_bilan = FenetreBilan(
            bilan,
            self.polices,
            lambda t, couleur, echelle: self._icone(t, couleur, echelle),
            lambda nid: couleur_equipe(self.graph, nid),
            self._fermer_bilan,
            nouvelle_partie,
            self._continuer if bilan.peut_continuer and self._peut_continuer() else None,
        )
        self.fenetre_bilan.placer(self.ecran.get_size())

    def _fermer_bilan(self):
        self.fenetre_bilan = None

    def _nouvelle_partie(self):
        self.fenetre_bilan = None
        if self.etat == GameState.SIMULATION:
            self._arreter()

    def _lancer(self):
        effectifs = [self.compteurs[t].valeur for t, *_ in TYPES]
        if sum(effectifs) == 0:
            self.message = "Choisissez au moins une fourmi"
            return
        exploratrices, pompiers, guerrieres, voleuses = effectifs
        self.noeud_depart = None
        self.dernier_bilan = None
        self.etat = GameState.SIMULATION
        self.moteur = MoteurSimulation(self.graph, self.etat, exploratrices, pompiers, guerrieres, voleuses)
        self.moteur.start_sim()
        self.analyse = Analyse(self.graph, self.moteur.stocks)
        if self.vitesse == 0:
            self.vitesse = self.vitesse_avant_pause or 1
        self._actualiser_message()

    def _arreter(self):
        self.moteur.stop_sim()
        self.etat = GameState.CONSTRUCTION
        self.analyse = None
        self.ecran_stats = None
        self.chemins_affiches = None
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
            if self.fenetre_bilan is not None:
                self.fenetre_bilan.placer(self.ecran.get_size())
        elif self.fenetre_bilan is not None:
            self.fenetre_bilan.evenement(ev)  # la fenêtre de bilan garde la main
        elif self.ecran_stats is not None and self._pour_les_stats(ev):
            self.ecran_stats.evenement(ev)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 2, 3):
            # Un clic ailleurs valide le nombre en cours d'écriture
            for compteur in self.compteurs.values():
                if not compteur.rect.collidepoint(ev.pos):
                    compteur.valider()
            if ev.button == 1 and ev.pos[0] < LARGEUR_PANNEAU:
                for widget in self.widgets:
                    if widget.clic(ev.pos):
                        break
                else:
                    self._clic_equipes(ev.pos)
            elif ev.button == 1:
                if self.ecran_stats is None and self.legende.clic(ev.pos):
                    return
                self._clic_carte(ev.pos)
            else:
                self.deplacement = ev.pos
        elif ev.type == pygame.MOUSEBUTTONUP:
            self.curseur.lacher()
            for compteur in self.compteurs.values():
                compteur.lacher()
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
            # Pendant l'écriture d'un nombre, les touches vont au compteur
            if not any(c.touche(ev) for c in self.compteurs.values()):
                self._touche(ev.key)

    def _pour_les_stats(self, ev):
        """L'écran de statistiques reçoit les touches S et Échap et la souris sur la carte."""
        if ev.type == pygame.KEYDOWN:
            return ev.key in (pygame.K_ESCAPE, pygame.K_s, pygame.K_UP, pygame.K_DOWN)
        if ev.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL):
            return pygame.mouse.get_pos()[0] >= LARGEUR_PANNEAU
        return False

    def _clic_equipes(self, pos):
        for rect, nid in self.rects_equipes:
            if rect.collidepoint(pos):
                self._basculer_en_avant(nid)
                return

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
        elif touche == pygame.K_c and self._peut_continuer():
            self._continuer()
        elif touche == pygame.K_b and self.dernier_bilan is not None:
            self._ouvrir_bilan(self.dernier_bilan)
        elif touche == pygame.K_s:
            self._basculer_stats()
        elif touche == pygame.K_v:
            self.chemins_affiches = None
            self.duel_affiche = False
        elif touche == pygame.K_d:
            self._basculer_3d()
        elif touche == pygame.K_l:
            self.legende.basculer()
        elif pygame.K_1 <= touche <= pygame.K_5:
            numero = touche - pygame.K_1
            if numero < len(self.graph.nids):
                self._basculer_en_avant(self.graph.nids[numero])
        elif touche == pygame.K_0:
            self.en_avant.clear()
        elif touche in (pygame.K_f, pygame.K_HOME):
            self.camera.cadrer(bornes(self.positions))
        elif touche == pygame.K_ESCAPE:
            self.noeud_depart = None
            self.mode_acide = False
            self._actualiser_message()
        elif touche in (pygame.K_PLUS, pygame.K_KP_PLUS, pygame.K_EQUALS):
            self._regler_vitesse(VITESSES[min(len(VITESSES) - 1, cran_vitesse(self.vitesse) + 1)])
        elif touche in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self._regler_vitesse(VITESSES[max(0, cran_vitesse(self.vitesse) - 1)])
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
            for compteur in self.compteurs.values():
                compteur.mettre_a_jour()
            self._actualiser_analyse(duree)
            self._actualiser_duel(duree)
            if self.etat == GameState.SIMULATION:
                self.moteur.vitesse = self.vitesse
                self.moteur.tick(duree)
                self.effets.traces.actualiser()
                if self.vitesse > 0:
                    self.compteur_images += 1
                    self.temps += duree
                if self.moteur.terminee and self.dernier_bilan is None:
                    self._actualiser_message()
                    self._ouvrir_bilan(Bilan(self.moteur))
            else:
                self.temps += duree
            self._dessiner()
            pygame.display.flip()
            self._mettre_a_jour_3d(duree)
        return self.suite  # le lanceur garde la fenêtre 3D pour la carte suivante

    # ---------- Le dessin ----------

    def _dessiner(self):
        ecran = self.ecran
        vue = self.camera.vue
        ecran.set_clip(vue)
        self._dessiner_terre(ecran)
        self.effets.dessiner_eau(ecran, self.camera, self.temps)
        image, coin = self._couche_decor()
        ecran.blit(image, self.camera.ecran(coin))
        self.effets.dessiner_pheromones(ecran, self.camera, self.en_avant)
        self.effets.dessiner_acide(ecran, self.camera, self.temps)
        self.effets.dessiner_salles(ecran, self.camera, self._polices_carte(), self.temps, self.noeud_depart)
        self._dessiner_chemins(ecran)
        self._dessiner_fourmis(ecran)
        if self.chemins_affiches is not None and self.ecran_stats is None:
            nid, nourriture = self.chemins_affiches
            titre = f"{nid.nom_equipe} → {nom_salle(self.graph, nourriture)}"
            dessiner_legende(ecran, self.polices, vue, titre)
        duel = self.comparateur.duel
        if self.duel_affiche and duel is not None and self.ecran_stats is None:
            titre = f"{duel.nid.nom_equipe} → {nom_salle(self.graph, duel.cible)}"
            dessiner_legende(ecran, self.polices, vue, titre,
                             [(r.nom, c) for r, c in zip(duel.resultats, COULEURS_DUEL)])
        if self.ecran_stats is None:
            self.legende.dessiner(ecran, vue)
        self._dessiner_message(ecran)
        if self.ecran_stats is not None:
            self.ecran_stats.dessiner(ecran)
        ecran.set_clip(None)
        self._dessiner_panneau(ecran)
        if self.fenetre_bilan is not None:
            self.fenetre_bilan.dessiner(ecran)

    def _dessiner_chemins(self, ecran):
        """Les chemins vers une salle, choisis dans les statistiques."""
        duel = self.comparateur.duel
        if self.duel_affiche and duel is not None:
            dessiner_trois_chemins(ecran, self.camera, self.positions, duel)
            x, y = self.camera.ecran(self.positions[duel.cible])
            texte_ombre(ecran, self.polices["gras"], nom_salle(self.graph, duel.cible), C.OR,
                        (x, y - 44 * self.camera.zoom))
        if self.chemins_affiches is None or self.analyse is None:
            return
        nid, nourriture = self.chemins_affiches
        comparaison = next((c for c in self.analyse.comparaisons.get(nid, []) if c.nourriture is nourriture), None)
        if comparaison is None:
            return
        dernier = Chemin(comparaison.trajets[-1].noeuds, []) if comparaison.trajets else None
        dessiner_chemins(ecran, self.camera, self.positions, [
            (comparaison.moins_etapes, COULEUR_ETAPES),
            (comparaison.plus_court, COULEUR_COURT),
            (comparaison.kruskal, COULEUR_KRUSKAL),
            (comparaison.moins_encombre, COULEUR_ENCOMBRE),
            (comparaison.piste, COULEUR_PISTE),
            (dernier, COULEUR_FOURMIS),
        ])
        # Le nom de la nourriture, au-dessus d'elle
        x, y = self.camera.ecran(self.positions[nourriture])
        texte_ombre(ecran, self.polices["gras"], nom_salle(self.graph, nourriture), C.OR, (x, y - 44 * self.camera.zoom))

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
            self.estompees.clear()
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
            couleur = couleur_equipe(self.graph, fourmi.nid) if fourmi.nid in self.graph.nids else C.COULEURS_EQUIPES[0]
            if fourmi.abandon:
                couleur = C.melanger(couleur, GRIS_ABANDON, 0.6)
            etat = Etat(
                fourmi.type_fourmi,
                couleur,
                image,
                min(NIVEAUX_INTOXICATION, round(fourmi.intoxication * NIVEAUX_INTOXICATION)) if vivante else 0,
                morte=not vivante,
                empoisonnee=fourmi.intoxication >= 1.0,
                charge=fourmi.a_nourriture,
                acide=getattr(fourmi, "a_acide", True),
                abandon=fourmi.abandon,
            )
            sprite = self.sprites.image(etat, echelle_de(fourmi.poid, z), angle)
            if self._estompee(fourmi):
                sprite = self._image_estompee(sprite)
            ecran.blit(sprite, sprite.get_rect(center=(sx, sy)))

            if vivante and fourmi.intoxication >= SEUIL_BULLES and not self._estompee(fourmi):
                for i in range(2):
                    montee = (self.temps * 14 + numero * 7 + i * 7) % 14
                    pygame.draw.circle(ecran, C.clair(C.VERT_ACIDE, 0.5), (sx + (i * 6 - 3) * z, sy - (6 + montee) * z), max(1, 2 * z), 1)
            if vivante and fourmi.bloquee and not self._estompee(fourmi):
                saut = abs(math.sin(self.temps * 5 + numero)) * 3 * z  # il sautille pour se voir
                self._exclamation(ecran, sx, sy - 15 * z - saut, z)

        if len(self.numeros) > len(self.graph.fourmis) + 200:
            presentes = set(self.graph.fourmis)
            self.numeros = {f: n for f, n in self.numeros.items() if f in presentes}
            self.angles = {f: a for f, a in self.angles.items() if f in presentes}

    def _exclamation(self, ecran, x, y, z):
        """Un point d'exclamation dans une bulle jaune : la fourmi est bloquée."""
        taille = max(8, round(13 * z))
        image = self.exclamations.get(taille)
        if image is None:
            image = pygame.Surface((taille * 2 + 4, taille * 2 + 4), pygame.SRCALPHA)
            centre = (taille + 2, taille + 2)
            pygame.draw.circle(image, (40, 20, 0), (centre[0], centre[1] + 1), taille)
            pygame.draw.circle(image, (255, 204, 40), centre, taille - 1)
            pygame.draw.circle(image, (120, 60, 0), centre, taille - 1, max(1, taille // 7))
            # La barre et le point bien séparés, pour qu'on lise un "!" même tout petit
            barre = pygame.Rect(0, 0, max(2, round(taille * 0.26)), round(taille * 0.78))
            barre.midtop = (centre[0], centre[1] - taille * 0.62)
            pygame.draw.rect(image, (60, 25, 0), barre, border_radius=barre.w // 2)
            point = max(1.5, taille * 0.15)
            pygame.draw.circle(image, (60, 25, 0), (centre[0], barre.bottom + point + max(1, taille * 0.1)), point)
            self.exclamations[taille] = image
        ecran.blit(image, image.get_rect(center=(round(x), round(y))))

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
            f"Vitesse : {texte_vitesse(self.vitesse)}", True, C.TEXTE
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
        aide = "Clic : mettre en avant" if not self.en_avant else "Clic à nouveau : enlever"
        image = self.polices["aide"].render(aide, True, C.TEXTE_INACTIF)
        rect = image.get_rect(topright=(LARGEUR_PANNEAU - 16, y - 25))
        pygame.draw.rect(ecran, C.PANNEAU, rect.inflate(10, 0))  # cache la ligne de la section
        ecran.blit(image, rect)
        limite = ecran.get_height() - 22 - len(RACCOURCIS) * 17
        souris = pygame.mouse.get_pos()
        self.rects_equipes = []
        for nid in self.graph.nids:
            if y + HAUTEUR_EQUIPE > limite:
                break
            couleur = couleur_equipe(self.graph, nid)
            rect = pygame.Rect(8, y - 4, LARGEUR_PANNEAU - 20, HAUTEUR_EQUIPE - 4)
            self.rects_equipes.append((rect, nid))
            en_avant = nid in self.en_avant
            estompee = bool(self.en_avant) and not en_avant
            if en_avant:
                pygame.draw.rect(ecran, C.sombre(couleur, 0.6), rect, border_radius=10)
                pygame.draw.rect(ecran, couleur, rect, 2, border_radius=10)
            elif rect.collidepoint(souris):
                pygame.draw.rect(ecran, C.PANNEAU_CLAIR, rect, border_radius=10)

            # La case à cocher, aux couleurs de l'équipe
            boite = pygame.Rect(16, y + 2, 16, 16)
            pygame.draw.rect(ecran, C.sombre(couleur, 0.3), boite, border_radius=4)
            pygame.draw.rect(ecran, couleur, boite, 2, border_radius=4)
            if en_avant:
                pygame.draw.lines(ecran, C.TEXTE, False, [(boite.x + 3, boite.y + 8), (boite.x + 7, boite.y + 12), (boite.x + 13, boite.y + 3)], 3)

            perdue = self.etat == GameState.SIMULATION and nid.stats.perdue
            couleur_nom = C.TEXTE_INACTIF if perdue or estompee else C.clair(couleur, 0.25)
            nom = self.polices["gras"].render(nid.nom_equipe, True, couleur_nom)
            ecran.blit(nom, (40, y))
            if perdue:
                pygame.draw.line(ecran, C.TEXTE_INACTIF, (40, y + 11), (40 + nom.get_width(), y + 11), 2)
            reserve = self.polices["bouton"].render(f"réserve {nid.stock}", True, C.TEXTE_INACTIF if estompee else C.OR)
            ecran.blit(reserve, reserve.get_rect(topright=(LARGEUR_PANNEAU - 18, y + 1)))
            x = 18
            for type_fourmi, _, _, _ in TYPES:
                icone = self._icone(type_fourmi, couleur, 0.62)
                if estompee:
                    icone = self._image_estompee(icone)
                ecran.blit(icone, icone.get_rect(midleft=(x, y + 34)))
                nombre = self.polices["gras"].render(str(compte.get((nid, type_fourmi), 0)), True,
                                                     C.TEXTE_INACTIF if estompee else C.TEXTE)
                ecran.blit(nombre, nombre.get_rect(midleft=(x + 26, y + 34)))
                x += 60
            y += HAUTEUR_EQUIPE
