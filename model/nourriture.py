from model.enums import TypeSalle
from model.noeud import Noeud


class Nourriture(Noeud):
    def __init__(self, quantite, **options):
        super().__init__(type_salle=TypeSalle.NOURRITURE, **options)
        self.quantite = quantite
