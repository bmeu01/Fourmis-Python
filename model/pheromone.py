"""Les phéromones que les fourmis laissent sur les arêtes."""

from model.enums import TypePheromone

# Temps en secondes pour que la moitié d'une phéromone s'évapore, par type
DEMI_VIE = {
    TypePheromone.DEPLACEMENT: 10,
    TypePheromone.NOURRITURE: 10,
}
SEUIL_DISPARITION = 0.05  # en dessous, la trace est effacée


class Pheromone:
    """La quantité d'un type de phéromone posée sur une arête."""

    def __init__(self, type_pheromone, quantite=0.0):
        self.type_pheromone = type_pheromone
        self.quantite = quantite

    def ajouter(self, quantite=1.0):
        # La quantité n'est jamais négative
        self.quantite = max(0.0, self.quantite + quantite)

    def evaporer(self, duree):
        """Fait disparaître une partie de la trace après "duree" secondes."""
        self.quantite *= 0.5 ** (duree / DEMI_VIE[self.type_pheromone])
        if self.quantite < SEUIL_DISPARITION:
            self.vider()

    def vider(self):
        self.quantite = 0.0
