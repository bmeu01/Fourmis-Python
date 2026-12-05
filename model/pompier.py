"""Le pompier cherche l'acide et l'éteint."""

from model.enums import TypeFourmi
from model.fourmis import SEUIL_FAIM, Fourmis


class Pompier(Fourmis):
    type_fourmi = TypeFourmi.POMPIER
    resistance_acide = 1.0  # il entre partout
    sensibilite_acide = 0.0  # sa protection empêche toute intoxication
    poid = 3

    def agirSurNoeud(self, graph):
        """Éteint l'acide du noeud et des arêtes autour.

        L'acide lancé par sa propre équipe reste, sauf s'il tue des fourmis de l'équipe.
        """
        if self.position in graph.noeuds_a_eteindre(self.nid):
            graph.eteindre(self.position)

    def prendreArete(self, graph):
        """Va vers l'acide le plus proche. Sans acide, retourne au nid."""
        if self.energie < SEUIL_FAIM:
            self.rentrerAuNid()
        elif self.position in graph.noeuds_a_eteindre(self.nid):
            self.attente = 1.0  # reste sur place et continue d'éteindre
        elif not self.deplacementDijkstra(graph.noeuds_a_eteindre(self.nid)):
            self.rentrerAuNid()
