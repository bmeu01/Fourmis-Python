"""Ouvre la fenêtre pygame et enchaîne l'accueil et les cartes.

accueil (choix de la carte) -> simulation -> bouton "Cartes" -> accueil ...
La fenêtre 3D (Panda3D), si elle est demandée, suit la carte ouverte.
"""

import os
import sys

import pygame

from model.chargement import charger_json, infos_carte
from ui_pygame.accueil import Accueil
from ui_pygame.application import Application, creer_polices, creer_terre


def lancer(chemin=None, avec_3d=False):
    """Sans "chemin", commence par l'écran de choix de la carte.
    "avec_3d" ouvre aussi la fenêtre 3D (Panda3D) ; l'accueil permet de changer d'avis."""
    if sys.platform.startswith("linux"):
        # Sans ce réglage, pygame dessine sa fenêtre avec OpenGL et la fenêtre 3D
        # (Panda3D), dans le même programme, plante à l'ouverture
        os.environ.setdefault("SDL_FRAMEBUFFER_ACCELERATION", "0")
    pygame.init()
    largeur_bureau, hauteur_bureau = pygame.display.get_desktop_sizes()[0]
    taille = (min(1600, largeur_bureau - 60), min(960, hauteur_bureau - 90))
    ecran = pygame.display.set_mode(taille, pygame.RESIZABLE)
    polices = creer_polices()
    terre = creer_terre()

    infos = infos_carte(chemin) if chemin is not None else None
    while True:
        if infos is None:
            accueil = Accueil(ecran, polices, terre, avec_3d)
            infos = accueil.choisir()
            avec_3d = accueil.avec_3d  # le choix est gardé pour la carte suivante
            if infos is None:
                break  # fenêtre fermée depuis l'accueil
        graph, positions = charger_json(infos["chemin"])
        application = Application(ecran, graph, positions, infos, polices, terre, avec_3d)
        suite = application.executer()
        avec_3d = application.avec_3d  # la touche D a pu l'ouvrir ou la fermer
        if suite != "cartes":
            break
        infos = None
    pygame.quit()
