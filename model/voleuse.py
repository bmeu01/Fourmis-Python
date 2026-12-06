"""La voleuse prend la nourriture rapportée dans les nids ennemis.

Comment elle vit :
1. elle cherche un nid ennemi dont la réserve n'est pas vide ;
2. elle y va par le chemin le moins encombré, pour passer inaperçue ;
3. elle prend une unité de nourriture et la rapporte à son nid, toujours par
   le chemin le moins encombré ;
4. sans réserve ennemie à voler, elle patrouille au hasard.
"""

from model.enums import TypeFourmi
from model.fourmis import SEUIL_FAIM, Fourmis, cout_encombrement
from model.nid import Nid


class Voleuse(Fourmis):
    type_fourmi = TypeFourmi.VOLEUSE
    poid = 1.5  # plus légère qu'une guerrière, un peu plus grosse qu'une exploratrice

    def agirSurNoeud(self, graph):
        noeud = self.position
        if noeud is self.nid and self.a_nourriture:
            self.a_nourriture = False
            noeud.stock += 1  # le butin rejoint la réserve de son équipe
            self.nid.stats.nourriture_volee += 1
        elif self.peut_voler(noeud):
            noeud.stock -= 1
            noeud.stats.nourriture_perdue += 1
            self.a_nourriture = True

    def peut_voler(self, noeud):
        return (
            isinstance(noeud, Nid)
            and noeud is not self.nid
            and noeud.stock > 0
            and not self.a_nourriture
        )

    def prendreArete(self, graph):
        if self.a_nourriture or self.energie < SEUIL_FAIM:
            # Elle rentre avec le butin, ou pour manger
            if not self.deplacementDijkstra({self.nid}, cout_encombrement):
                self.attente = 1.0
            return

        cibles = {n for n in graph.nids if self.peut_voler(n)}
        if cibles and self.deplacementDijkstra(cibles, cout_encombrement):
            return
        self.patrouiller()
