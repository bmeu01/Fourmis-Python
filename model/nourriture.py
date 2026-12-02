"""Une source de nourriture est un noeud où les fourmis se servent."""

from model.enums import TypeSalle
from model.noeud import Noeud


class Nourriture(Noeud):
    def __init__(self, quantite, **options):
        # "options" transmet les autres caractéristiques à la classe Noeud
        super().__init__(type_salle=TypeSalle.NOURRITURE, **options)
        self.quantite = quantite  # nombre d'unités qui restent
        self.quantite_initiale = quantite  # sert à dessiner la jauge
