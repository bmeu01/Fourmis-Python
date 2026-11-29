from model.enums import TypeSalle
from model.noeud import Noeud


class Nourriture(Noeud):
    def __init__(self, quantite):
        super().__init__(type_salle=TypeSalle.NOURRITURE)
        self.quantite = quantite
