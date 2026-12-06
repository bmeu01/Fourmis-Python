"""Le pompier cherche l'acide et l'éteint.

Ses priorités, de la plus forte à la plus faible :
1. alerte : de l'acide sur son nid. Tous les pompiers de l'équipe y courent ;
2. faim : il rentre manger au nid ;
3. il éteint l'acide le plus proche, n'importe où dans le graphe. Il éteint
   tout, même l'acide posé par une équipière ;
4. sans acide à éteindre, il patrouille au hasard.

Il ne meurt jamais de l'acide (sa protection le rend insensible), mais il peut
mourir de faim comme les autres.

Quand son équipe a perdu toutes ses exploratrices, il abandonne comme les
autres (voir Fourmis.abandonner) : il n'éteint plus rien et perd en plus sa
protection contre l'acide.
"""

from model.enums import TypeFourmi
from model.fourmis import SEUIL_FAIM, Fourmis


class Pompier(Fourmis):
    type_fourmi = TypeFourmi.POMPIER
    resistance_acide = 1.0  # il entre partout
    sensibilite_acide = 0.0  # sa protection empêche toute intoxication
    poid = 3

    def abandonner(self):
        super().abandonner()
        self.sensibilite_acide = 1.0  # sa protection ne sert plus : l'acide l'intoxique

    def nid_en_alerte(self):
        return self.nid.taux_acide > 0

    def agirSurNoeud(self, graph):
        """Éteint l'acide du noeud et des arêtes qui le touchent."""
        if self.position in graph.noeuds_a_eteindre():
            graph.eteindre(self.position)
            self.nid.stats.extinctions += 1

    def prendreArete(self, graph):
        a_eteindre = graph.noeuds_a_eteindre()
        if self.nid_en_alerte():
            if self.position is self.nid:
                self.attente = 1.0  # reste au nid et continue d'éteindre
            else:
                self.rentrerAuNid()
        elif self.energie < SEUIL_FAIM:
            self.rentrerAuNid()
        elif self.position in a_eteindre:
            self.attente = 1.0  # reste sur place et continue d'éteindre
        elif not self.deplacementDijkstra(a_eteindre):
            self.patrouiller()
