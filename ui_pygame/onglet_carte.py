"""L'onglet "Cette carte" des statistiques : les valeurs médianes de la carte ouverte.

On choisit le nid et la destination, comme dans l'onglet "Comparaison". Un tableau
et des barres donnent ensuite les opérations de Dijkstra et des fourmis (voir
simulation/etude_carte.py).
"""

import pygame

from simulation.duel import nom_salle
from simulation.etude_carte import ESSAIS
from ui_pygame import couleurs as C
from ui_pygame.accueil import couper_lignes
from ui_pygame.onglet_duel import COULEURS, HAUTEUR_LIGNE, entier

COLONNES = ("Dijkstra", "Fourmis : 1re arrivée", "Fourmis : essai entier", "Rapport", "Chemin en plus", "Arrivées")
# Les barres : (clé de la mesure, nom, couleur)
BARRES = (("dijkstra", "Dijkstra", COULEURS[1]), ("premiere", "Fourmis, 1re arrivée", C.clair(C.OR, 0.55)),
          ("entier", "Fourmis, essai entier", COULEURS[0]))


def _ou_tiret(valeur, ecrire):
    return "—" if valeur is None else ecrire(valeur)


def cellules(etude):
    """Les textes du tableau, dans l'ordre de COLONNES."""
    if not etude.essais:
        return ["..."] * len(COLONNES)
    return [
        entier(round(etude.valeur("dijkstra"))),
        _ou_tiret(etude.valeur("premiere"), lambda v: entier(round(v))),
        entier(round(etude.valeur("entier"))),
        f"{etude.rapport:.0f} fois",
        _ou_tiret(etude.valeur("detour"), lambda v: f"+ {v:.0f} %"),
        f"{etude.valeur('arrivees'):.0f}",
    ]


def dessiner(stats, ecran, zone):
    """"stats" est l'écran de statistiques, "zone" la place libre sous les onglets."""
    app = stats.app
    etude = app.etude_courante()
    stats.duel.choix = []
    if etude is None:
        stats._texte(ecran, "Il faut un nid et au moins une autre salle reliée.", "bouton", C.TEXTE,
                     topleft=zone.topleft)
        return
    # Les mêmes boutons de départ et de destination que dans la comparaison
    y = stats.duel._dessiner_choix(ecran, app.comparateur.duel, zone, mini_carte=False)
    nom = app.infos.get("nom", "carte")
    stats._texte(ecran, f"{nom} : {len(app.graph.noeuds)} salles, {len(app.graph.aretes)} tunnels. "
                 f"Opérations du nid {etude.nid.nom_equipe} à {nom_salle(app.graph, etude.cible)}, "
                 f"valeurs médianes de {ESSAIS} essais.", "bouton", C.TEXTE, topleft=(zone.x, y + 4))
    y += 30
    barre = pygame.Rect(zone.x, y, 260, 8)
    pygame.draw.rect(ecran, C.PANNEAU_CLAIR, barre, border_radius=4)
    pygame.draw.rect(ecran, COULEURS[0], (barre.x, barre.y, barre.w * etude.progression, barre.h), border_radius=4)
    etat = "calcul terminé" if etude.fini else f"calcul en cours... {etude.progression * 100:.0f} %"
    stats._texte(ecran, etat, "aide", C.TEXTE_DOUX, midleft=(barre.right + 10, barre.centery))
    y += 20

    largeur = zone.w // len(COLONNES)
    pygame.draw.rect(ecran, C.melanger(C.PANNEAU, (0, 0, 0), 0.25), (zone.x, y + 20, zone.w, HAUTEUR_LIGNE),
                     border_radius=7)
    for i, (titre, texte) in enumerate(zip(COLONNES, cellules(etude))):
        x = zone.x + i * largeur + 10
        stats._texte(ecran, titre, "section", C.TEXTE_DOUX, topleft=(x, y))
        stats._texte(ecran, texte, "gras", C.TEXTE, midleft=(x, y + 20 + HAUTEUR_LIGNE // 2))
    y += 20 + HAUTEUR_LIGNE + 20

    maximum = (etude.valeur("entier") if etude.essais else 1) or 1
    for cle, nom_barre, couleur in BARRES:
        valeur = etude.valeur(cle)
        if y + 22 > zone.bottom:
            return
        stats._texte(ecran, nom_barre, "bouton", C.TEXTE_DOUX, midleft=(zone.x, y + 9))
        if valeur is not None:
            longueur = max(3, (zone.w - 270) * valeur / maximum)
            pygame.draw.rect(ecran, couleur, (zone.x + 180, y + 2, longueur, 14), border_radius=7)
            stats._texte(ecran, entier(round(valeur)), "gras", C.TEXTE, midleft=(zone.x + 188 + longueur, y + 9))
        y += 22
    y += 12

    explications = (
        "Les fourmis ne savent pas quand s'arrêter : chaque essai est coupé à 150 arrivées ou 600 secondes "
        "simulées. Leur nombre d'opérations dépend de cette règle.",
        "Dijkstra : (N + A) × log2 N. Fourmis : T × d. La complexité donne un ordre de grandeur, pas un compte exact.",
    )
    for phrase in explications:
        for ligne in couper_lignes(phrase, app.polices["bouton"], zone.w):
            if y + 17 > zone.bottom:
                return
            stats._texte(ecran, ligne, "bouton", C.TEXTE, topleft=(zone.x, y))
            y += 19
