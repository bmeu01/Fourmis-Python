"""Les couleurs de l'affichage et deux petites fonctions pour les mélanger."""

# Une couleur par équipe, dans l'ordre des nids. Le vert reste réservé à l'acide.
COULEURS_EQUIPES = (
    (214, 110, 40),  # orange brûlé
    (205, 52, 70),  # rouge
    (232, 196, 40),  # jaune
    (240, 110, 180),  # rose
    (225, 225, 225),  # blanc
)

NOIR = (20, 14, 10)
BLANC = (255, 255, 255)
OR = (255, 215, 0)

# La terre et les galeries
SOL = (86, 58, 38)
SOL_TACHES = ((80, 54, 35), (92, 63, 42), (78, 52, 34), (97, 68, 46))
BORD_GALERIE = (44, 29, 19)
FOND_GALERIE = (166, 126, 86)
USURE = (186, 148, 104)
FOND_SALLE_BORD = (124, 90, 60)
FOND_SALLE_CENTRE = (178, 138, 96)
MOUSSE = (98, 136, 66)
RACINE = (106, 76, 50)
CAILLOU = (120, 108, 96)

# Les fleurs des zones fleuries
PETALES = ((244, 143, 177), (250, 244, 236), (196, 160, 232), (255, 182, 120))
COEUR_FLEUR = (255, 224, 102)
FEUILLE = (88, 160, 70)

# Le marécage : l'eau change de couleur quand il se remplit de fourmis.
# Chaque palier : (taux de remplissage, couleur de l'eau)
COULEURS_EAU = ((0.0, (43, 108, 176)), (0.75, (122, 143, 46)), (1.0, (150, 60, 30)))
BOIS = (139, 94, 56)
BOIS_FONCE = (70, 46, 26)
BOUE = (96, 74, 48)
NENUPHAR = (74, 150, 74)

# Les phéromones : (couleur, côté de la galerie)
TURQUOISE = (0, 206, 209)
VIOLET = (186, 85, 211)

# L'acide et la nourriture
VERT_ACIDE = (173, 255, 47)
VERT_NUAGE = (120, 200, 40)
GRAINE = (196, 214, 84)
GRAINE_FONCE = (92, 120, 30)

# Le panneau de commande
PANNEAU = (33, 24, 17)
PANNEAU_CLAIR = (52, 38, 27)
BOUTON = (88, 63, 42)
BOUTON_SURVOL = (112, 81, 54)
BOUTON_ACTIF = (201, 140, 58)
BOUTON_INACTIF = (58, 46, 36)
TEXTE = (246, 234, 214)
TEXTE_DOUX = (178, 160, 136)
TEXTE_INACTIF = (120, 106, 90)


def melanger(couleur_a, couleur_b, part):
    """Renvoie une couleur entre les deux. "part" vaut 0 pour a et 1 pour b."""
    return tuple(round(a + (b - a) * part) for a, b in zip(couleur_a[:3], couleur_b[:3]))


def sombre(couleur, part=0.45):
    return melanger(couleur, (0, 0, 0), part)


def clair(couleur, part=0.4):
    return melanger(couleur, (255, 255, 255), part)


def couleur_eau(taux):
    """Mélange les couleurs de COULEURS_EAU selon le taux de remplissage (0 à 1)."""
    taux = max(0.0, min(1.0, taux))
    for (taux_a, couleur_a), (taux_b, couleur_b) in zip(COULEURS_EAU, COULEURS_EAU[1:]):
        if taux <= taux_b:
            return melanger(couleur_a, couleur_b, (taux - taux_a) / (taux_b - taux_a))
    return COULEURS_EAU[-1][1]
