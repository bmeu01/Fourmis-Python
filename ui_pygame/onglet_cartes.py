"""L'onglet "Toutes les cartes" des statistiques : le travail selon la taille.

Un tableau et des barres comparent, carte par carte, les opérations de Dijkstra
et celles des fourmis (voir simulation/etude_cartes.py).
"""

import pygame

from simulation.etude_cartes import ESSAIS, EtudeCartes
from ui_pygame import couleurs as C
from ui_pygame.accueil import couper_lignes, lister_cartes
from ui_pygame.onglet_duel import COULEURS, HAUTEUR_LIGNE, entier

COLONNES = (("Carte", 0.19), ("Salles / tunnels", 0.12), ("Dijkstra", 0.09), ("Fourmis : 1re arrivée", 0.16),
            ("Fourmis : essai entier", 0.16), ("Rapport", 0.09), ("Chemin en plus", 0.12), ("Arrivées", 0.07))
# Les barres : (clé de la mesure, nom, couleur)
BARRES = (("dijkstra", "Dijkstra", COULEURS[1]), ("premiere", "Fourmis, 1re arrivée", C.clair(C.OR, 0.55)),
          ("entier", "Fourmis, essai entier", COULEURS[0]))

_etude = None  # gardée d'une carte à l'autre : les calculs ne sont faits qu'une fois


def etude():
    global _etude
    if _etude is None:
        _etude = EtudeCartes(lister_cartes())
    return _etude


def _ou_tiret(valeur, ecrire):
    return "—" if valeur is None else ecrire(valeur)


def cellules(ligne):
    """Les textes d'une ligne du tableau, dans l'ordre de COLONNES."""
    if not ligne.essais:
        return [ligne.nom, f"{ligne.salles} / {ligne.tunnels}"] + ["..."] * (len(COLONNES) - 2)
    return [
        ligne.nom,
        f"{ligne.salles} / {ligne.tunnels}",
        entier(round(ligne.valeur("dijkstra"))),
        _ou_tiret(ligne.valeur("premiere"), lambda v: entier(round(v))),
        entier(round(ligne.valeur("entier"))),
        f"{ligne.rapport:.0f} fois",
        _ou_tiret(ligne.valeur("detour"), lambda v: f"+ {v:.0f} %"),
        f"{ligne.valeur('arrivees'):.0f}",
    ]


def dessiner(stats, ecran, zone):
    """"stats" est l'écran de statistiques, "zone" la place libre sous les onglets."""
    mesures = etude()
    polices = stats.app.polices
    y = zone.y
    stats._texte(ecran, f"Opérations pour aller du premier nid à sa nourriture la plus éloignée. "
                 f"Valeurs médianes de {ESSAIS} essais par carte.", "bouton", C.TEXTE, topleft=(zone.x, y))
    y += 26
    barre = pygame.Rect(zone.x, y, 260, 8)
    pygame.draw.rect(ecran, C.PANNEAU_CLAIR, barre, border_radius=4)
    pygame.draw.rect(ecran, COULEURS[0], (barre.x, barre.y, barre.w * mesures.progression, barre.h), border_radius=4)
    etat = "calcul terminé" if mesures.fini else f"calcul en cours... {mesures.progression * 100:.0f} %"
    stats._texte(ecran, etat, "aide", C.TEXTE_DOUX, midleft=(barre.right + 10, barre.centery))
    y += 20

    positions, x = [], zone.x
    for titre, part in COLONNES:
        positions.append(x + 8)
        stats._texte(ecran, titre, "section", C.TEXTE_DOUX, topleft=(x + 8, y))
        x += int(zone.w * part)
    y += 22
    for rang, ligne in enumerate(mesures.lignes):
        if rang % 2 == 0:
            pygame.draw.rect(ecran, C.melanger(C.PANNEAU, (0, 0, 0), 0.25), (zone.x, y, zone.w, HAUTEUR_LIGNE),
                             border_radius=7)
        for x, texte in zip(positions, cellules(ligne)):
            stats._texte(ecran, texte, "gras", C.TEXTE, midleft=(x, y + HAUTEUR_LIGNE // 2))
        y += HAUTEUR_LIGNE
    y += 14

    # Les barres, à la même échelle pour toutes les cartes
    mesurees = [ligne for ligne in mesures.lignes if ligne.essais]
    maximum = max((ligne.valeur("entier") for ligne in mesurees), default=1) or 1
    hauteur_groupe = 20 + 17 * len(BARRES) + 8
    explications = (
        "Le rapport qui baisse ne prouve pas que les fourmis passent mieux à l'échelle. Les fourmis ne savent "
        "pas quand s'arrêter : l'essai est coupé à 150 arrivées ou 600 secondes simulées. Sur une grande carte, "
        "la limite de temps tombe avec peu d'arrivées.",
        "Dijkstra : (N + A) × log2 N. Fourmis : T × d. La complexité donne un ordre de grandeur, pas un compte exact.",
    )
    lignes_texte = [morceau for phrase in explications for morceau in couper_lignes(phrase, polices["bouton"], zone.w)]
    limite = zone.bottom - 19 * len(lignes_texte) - 6
    for ligne in mesurees:
        if y + hauteur_groupe > limite:
            break
        stats._texte(ecran, ligne.nom, "gras", C.TEXTE_DOUX, topleft=(zone.x, y))
        y += 20
        for cle, nom, couleur in BARRES:
            valeur = ligne.valeur(cle)
            stats._texte(ecran, nom, "aide", C.TEXTE_DOUX, midleft=(zone.x + 8, y + 8))
            if valeur is not None:
                longueur = max(3, (zone.w - 270) * valeur / maximum)
                pygame.draw.rect(ecran, couleur, (zone.x + 170, y + 2, longueur, 12), border_radius=6)
                stats._texte(ecran, entier(round(valeur)), "aide", C.TEXTE, midleft=(zone.x + 178 + longueur, y + 8))
            y += 17
        y += 8
    y = max(y, limite) if y + 19 * len(lignes_texte) > zone.bottom else y + 4
    for morceau in lignes_texte:
        if y + 17 > zone.bottom:
            break
        stats._texte(ecran, morceau, "bouton", C.TEXTE, topleft=(zone.x, y))
        y += 19
