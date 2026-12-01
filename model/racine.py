from uuid import uuid4
from model.enums import TypeFourmi


class Racine:
    """Caractéristiques communes aux noeuds et aux arêtes.

    On ne crée jamais une Racine directement : on crée un Noeud ou une Arete.
    """

    def __init__(
        self,
        taux_acide,
        accessibilite,
        capacite_max,
        taux_occupation,
        statut,
        identifiant=None,
    ):
        # Un nouvel identifiant unique est créé si on n'en donne pas
        self.id = identifiant if identifiant is not None else uuid4()
        self.taux_acide = taux_acide
        self.accessibilite = accessibilite
        self.capacite_max = capacite_max
        self.taux_occupation = taux_occupation
        self.statut = statut

    def estAccessible(self, fourmi):
        """
        if not self.accessibilite :
            return False
        """  # trouver ce qui défini l'accessibilité
        if self.taux_acide > 0.8 and fourmi.type_fourmi == "GUERRIERE":
            return False
        elif self.taux_acide > 0.6 and fourmi.type_fourmi == "EXPLORATRICE":
            return False
        elif self.taux_occupation >= 1:
            return False
        elif (
            fourmi.type_fourmi == TypeFourmi.GUERRIERE and 1 == 0
        ):  # tester chemin si type chemin accessible a fourmis guerriere
            return False
        elif (
            fourmi.type_fourmi == TypeFourmi.EXPLORATRICE and 1 == 0
        ):  # tester chemin si type chemin accessible a fourmis exploratrice
            return False
        else:
            return True
