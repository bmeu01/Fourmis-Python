"""Les phéromones sont les odeurs que les fourmis laissent sur les arêtes."""

from model.enums import TypePheromone

# Pour chaque type : nombre de secondes après lequel il reste la moitié de l'odeur
DEMI_VIE = {
    TypePheromone.DEPLACEMENT: 10,
    TypePheromone.NOURRITURE: 10,
}
# Une quantité plus petite que ce seuil devient zéro. Sans lui, une très vieille
# odeur continuerait à attirer les fourmis.
SEUIL_DISPARITION = 0.05


class Pheromone:
    """La quantité d'un seul type de phéromone sur une arête."""

    def __init__(self, type_pheromone, quantite=0.0):
        self.type_pheromone = type_pheromone
        self.quantite = quantite

    def ajouter(self, quantite=1.0):
        # max() empêche la quantité de passer sous zéro
        self.quantite = max(0.0, self.quantite + quantite)

    def evaporer(self, duree):
        """Réduit la quantité comme après "duree" secondes."""
        self.quantite *= 0.5 ** (duree / DEMI_VIE[self.type_pheromone])
        if self.quantite < SEUIL_DISPARITION:
            self.vider()

    def vider(self):
        self.quantite = 0.0
