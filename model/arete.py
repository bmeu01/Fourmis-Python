from model.enums import Statut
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
        nb_pheromones=0,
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
        self.nb_pheromones = nb_pheromones
        self.depart = depart
        self.arrive = arrive
        # False : on ne peut aller que du départ vers l'arrivée
        self.double_sens = double_sens

    # @property : s'utilise comme un attribut (arete.nb_pheromones),
    # mais passe par ces deux méthodes
    @property
    def nb_pheromones(self):
        return self._nb_pheromones

    @nb_pheromones.setter
    def nb_pheromones(self, valeur):
        # Le nombre de phéromones n'est jamais négatif
        self._nb_pheromones = max(0, valeur)

    def ajouter_pheromones(self, quantite):
        self.nb_pheromones += quantite

    # Renvoie le noeud à l'autre bout de l'arête
    def get_autre_noeud(self, noeud):
        if noeud is self.depart:
            return self.arrive
        if noeud is self.arrive:
            return self.depart
        raise ValueError("Ce noeud n'appartient pas à cette arête.")
