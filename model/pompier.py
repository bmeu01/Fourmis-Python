"""Le pompier cherche l'acide et l'éteint.

Ses priorités, de la plus forte à la plus faible :
1. alerte : de l'acide sur son nid. Tous les pompiers de l'équipe y courent ;
2. faim : il rentre manger au nid ;
3. il éteint l'acide le plus proche, s'il est à moins de RAYON_DEFENSE noeuds
   de son nid. Il éteint tout, même l'acide posé par une équipière ;
4. sans acide à éteindre, il patrouille au hasard.

Si les pompiers sont les seuls survivants de leur équipe, ils abandonnent : ils
n'éteignent plus rien, ne mangent plus et perdent leur protection contre l'acide.
Ils errent jusqu'à mourir de faim ou d'acide.

Il ne meurt jamais de l'acide (sa protection le rend insensible), mais il peut
mourir de faim comme les autres.
"""

from model.enums import TypeFourmi
from model.fourmis import SEUIL_FAIM, Fourmis

# Les pompiers défendent les noeuds à moins de RAYON_DEFENSE arêtes de leur nid
RAYON_DEFENSE = 4


class Pompier(Fourmis):
    type_fourmi = TypeFourmi.POMPIER
    resistance_acide = 1.0  # il entre partout
    sensibilite_acide = 0.0  # sa protection empêche toute intoxication
    poid = 3
    abandon = False  # True quand l'équipe n'a plus que des pompiers

    def equipe_perdue(self, graph):
        """True si toutes les fourmis non pompiers de l'équipe sont mortes."""
        if self.nid.non_pompiers_au_depart == 0:
            return False  # une équipe lancée sans autre fourmi n'abandonne pas
        return not any(
            f.est_vivante and f.nid is self.nid and f.type_fourmi != TypeFourmi.POMPIER
            for f in graph.fourmis
        )

    def abandonner(self):
        self.abandon = True
        self.sensibilite_acide = 1.0  # sa protection ne sert plus : l'acide l'intoxique

    def seNourrir(self):
        if not self.abandon:
            super().seNourrir()

    def nid_en_alerte(self):
        return self.nid.taux_acide > 0

    def a_eteindre(self, graph):
        return graph.noeuds_a_eteindre(self.nid, RAYON_DEFENSE)

    def agirSurNoeud(self, graph):
        """Éteint l'acide du noeud et des arêtes autour, s'il est dans sa zone."""
        if not self.abandon and self.equipe_perdue(graph):
            self.abandonner()
        if self.abandon:
            return
        if self.position in self.a_eteindre(graph):
            graph.eteindre(self.position)

    def prendreArete(self, graph):
        if self.abandon:
            self.patrouiller()  # il erre sans but
        elif self.nid_en_alerte():
            if self.position is self.nid:
                self.attente = 1.0  # reste au nid et continue d'éteindre
            else:
                self.rentrerAuNid()
        elif self.energie < SEUIL_FAIM:
            self.rentrerAuNid()
        elif self.position in self.a_eteindre(graph):
            self.attente = 1.0  # reste sur place et continue d'éteindre
        elif not self.deplacementDijkstra(self.a_eteindre(graph)):
            self.patrouiller()
