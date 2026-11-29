from uuid import uuid4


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
