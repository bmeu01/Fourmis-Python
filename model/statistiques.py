"""Les chiffres d'une équipe pendant une partie. Ils servent au bilan de fin."""

from collections import Counter

TRAJETS_GARDES = 400  # par source de nourriture : les plus anciens sont oubliés


class Trajet:
    """Un aller d'exploratrice, du nid jusqu'à la nourriture.

    "distance_marchee" compte tous ses pas, détours compris. "noeuds" est son
    chemin sans les boucles, celui qu'elle reprendra pour rentrer.
    """

    def __init__(self, distance_marchee, duree, noeuds, longueur, etapes=None):
        self.distance_marchee = distance_marchee
        # Étapes : les tunnels traversés, détours compris (un tunnel = une étape)
        self.etapes = len(noeuds) - 1 if etapes is None else etapes
        self.etapes_chemin = len(noeuds) - 1  # celles du chemin sans boucle
        self.duree = duree  # secondes depuis la sortie du nid
        self.noeuds = noeuds
        self.longueur = longueur  # longueur du chemin sans boucle


class StatsEquipe:
    """Chaque nid en garde une. Le moteur la remet à zéro à chaque lancement."""

    def __init__(self):
        self.nees = Counter()  # {TypeFourmi: fourmis nées}
        self.mortes = Counter()  # {TypeFourmi: fourmis mortes}
        self.causes = Counter()  # {"acide" ou "faim" ou "tuée": fourmis mortes}
        self.nourriture_rapportee = 0  # par les exploratrices
        self.nourriture_volee = 0  # prise aux autres équipes par ses voleuses
        self.nourriture_perdue = 0  # prise dans son nid par les voleuses ennemies
        self.attaques = 0  # acide versé par ses guerrières
        self.extinctions = 0  # salles éteintes par ses pompiers
        self.temps_defaite = None  # secondes : sa dernière exploratrice vient de mourir
        self.temps_elimination = None  # secondes : sa dernière fourmi vient de mourir
        self.trajets = {}  # {nourriture: [Trajet, ...]} dans l'ordre d'arrivée

    def noter_trajet(self, nourriture, trajet):
        liste = self.trajets.setdefault(nourriture, [])
        liste.append(trajet)
        if len(liste) > TRAJETS_GARDES:
            del liste[0]

    @property
    def perdue(self):
        return self.temps_defaite is not None
