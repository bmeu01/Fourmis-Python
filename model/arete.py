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

        # À CORRIGER : ne refuse que si les DEUX noeuds manquent
        if depart is None and arrive is None:
            raise ValueError(
                "Les noeuds de départ et d'arrivée ne peuvent pas être None."
            )

        self.largeur = largeur
        self.longueur = longueur
        # Une trace de chaque type, vide au départ
        self.pheromones = {type_: Pheromone(type_) for type_ in TypePheromone}
        self.depart = depart
        self.arrive = arrive
        # False : on ne peut aller que du départ vers l'arrivée
        self.double_sens = double_sens

    def ajouter_pheromone(self, type_pheromone, quantite=1.0):
        self.pheromones[type_pheromone].ajouter(quantite)

    def quantite_pheromone(self, type_pheromone):
        return self.pheromones[type_pheromone].quantite

    # Renvoie le noeud à l'autre bout de l'arête
    def get_autre_noeud(self, noeud):
        if noeud is self.depart:
            return self.arrive
        if noeud is self.arrive:
            return self.depart
        raise ValueError("Ce noeud n'appartient pas à cette arête.")
