"""Ouvre la fenêtre pygame et enchaîne l'accueil et les cartes.

accueil (choix de la carte) -> simulation -> bouton "Cartes" -> accueil ...
"""

import pygame

from model.chargement import charger_json, infos_carte
from ui_pygame.accueil import Accueil
from ui_pygame.application import Application, creer_polices, creer_terre


def lancer(chemin=None):
    """Sans "chemin", commence par l'écran de choix de la carte."""
    pygame.init()
    largeur_bureau, hauteur_bureau = pygame.display.get_desktop_sizes()[0]
    taille = (min(1600, largeur_bureau - 60), min(960, hauteur_bureau - 90))
    ecran = pygame.display.set_mode(taille, pygame.RESIZABLE)
    polices = creer_polices()
    terre = creer_terre()

    infos = infos_carte(chemin) if chemin is not None else None
    while True:
        if infos is None:
            infos = Accueil(ecran, polices, terre).choisir()
            if infos is None:
                break  # fenêtre fermée depuis l'accueil
        graph, positions = charger_json(infos["chemin"])
        suite = Application(ecran, graph, positions, infos, polices, terre).executer()
        if suite != "cartes":
            break
        infos = None
    pygame.quit()
