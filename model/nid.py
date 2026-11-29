from model.enums import TypeSalle
from model.noeud import Noeud


class Nid(Noeud):
    def __init__(self, nom_equipe, **options):
        super().__init__(type_salle=TypeSalle.NID, **options)
        self.nom_equipe = nom_equipe
