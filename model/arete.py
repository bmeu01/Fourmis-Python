"""Une arête est un tunnel entre deux noeuds."""

from model.enums import Statut, TypePheromone
from model.pheromone import Pheromone
from model.racine import Racine


class Arete(Racine):
    def __init__(
        self,
        depart,
        arrive,
        taux_acide=0.0,
        accessibilite="O",
        capacite_max=20,
        taux_occupation=0.0,
        statut=Statut.LIBRE,
        largeur=1.0,
        longueur=10.0,
        identifiant=None,
        double_sens=True,
    ):
        super().__init__(
            taux_acide,
            accessibilite,
            capacite_max,
            taux_occupation,
            statut,
            identifiant,
        )

        # TODO : cette condition refuse seulement deux noeuds absents.
        # Il faut refuser l'arête dès qu'un seul noeud manque.
        if depart is None and arrive is None:
            raise ValueError(
                "Les noeuds de départ et d'arrivée ne peuvent pas être None."
            )

        self.depart = depart
        self.arrive = arrive
        # False : les fourmis vont seulement du départ vers l'arrivée
        self.double_sens = double_sens
        self.largeur = largeur  # pas encore utilisé
        self.longueur = longueur  # plus elle est grande, plus la traversée est longue

        # L'arête garde une quantité pour chaque type de phéromone, vide au début
        self.pheromones = {type_: Pheromone(type_) for type_ in TypePheromone}

    def get_autre_noeud(self, noeud):
        """Renvoie le noeud qui est à l'autre bout de l'arête."""
        if noeud is self.depart:
            return self.arrive
        if noeud is self.arrive:
            return self.depart
        raise ValueError("Ce noeud n'appartient pas à cette arête.")

    # ---------- Phéromones ----------

    def ajouter_pheromone(self, type_pheromone, quantite=1.0):
        self.pheromones[type_pheromone].ajouter(quantite)

    def quantite_pheromone(self, type_pheromone):
        return self.pheromones[type_pheromone].quantite

    def evaporer_pheromones(self, duree):
        for pheromone in self.pheromones.values():
            pheromone.evaporer(duree)

    def vider_pheromones(self):
        for pheromone in self.pheromones.values():
            pheromone.vider()
