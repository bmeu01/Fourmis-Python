"""La classe de base des noeuds et des arêtes."""

from uuid import uuid4


class Racine:
    """Les caractéristiques communes aux noeuds et aux arêtes.

    Le programme ne crée jamais une Racine seule. Il crée un Noeud ou une Arete,
    qui héritent de ces caractéristiques.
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
        # Sans identifiant fourni, le programme en crée un nouveau et unique
        self.id = identifiant if identifiant is not None else uuid4()
        self.taux_acide = taux_acide  # de 0 (aucun acide) à 1
        self.accessibilite = accessibilite  # pas encore utilisé
        self.capacite_max = capacite_max  # pas encore utilisé
        self.taux_occupation = taux_occupation  # de 0 (vide) à 1 (plein)
        self.statut = statut  # pas encore utilisé

    def estAccessible(self, fourmi):
        """Renvoie True si la fourmi peut entrer ici.

        Pour le moment, seul le taux d'occupation compte.
        """
        # TODO : refuser aussi l'acide, au-delà de 0.8 pour une guerrière et de 0.6
        # pour une exploratrice. Tenir compte de "accessibilite" et du type de chemin.
        return self.taux_occupation < 1
