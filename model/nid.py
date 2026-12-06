"""Le nid est le noeud de départ des fourmis."""

from model.enums import TypeSalle
from model.noeud import Noeud


class Nid(Noeud):
    def __init__(self, nom_equipe, **options):
        # "options" transmet les autres caractéristiques à la classe Noeud
        super().__init__(type_salle=TypeSalle.NID, **options)
        self.nom_equipe = nom_equipe
        self.non_pompiers_au_depart = 0  # rempli par le moteur au lancement
        self.stock = 0  # nourriture rapportée au nid (les voleuses ennemies la prennent)
