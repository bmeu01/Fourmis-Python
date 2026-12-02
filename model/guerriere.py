"""La guerrière pose de l'acide près des nids des autres équipes."""

from model.enums import TypeFourmi
from model.fourmis import SEUIL_FAIM, Fourmis

SECONDES_DE_RECHARGE = 40  # temps passé au nid avant de repartir avec de l'acide


class Guerriere(Fourmis):
    type_fourmi = TypeFourmi.GUERRIERE
    resistance_acide = 0.9
    sensibilite_acide = 0.3  # l'acide l'intoxique beaucoup moins vite
    taille = 2

    def __init__(self, id_fourmis, nid):
        super().__init__(id_fourmis, nid)
        self.a_acide = True  # elle porte une seule charge à la fois

    def cibles(self, graph):
        """Renvoie les nids ennemis et leurs voisins, loin de son propre nid."""
        cibles = set()
        for nid in graph.nids:
            if nid is not self.nid:
                cibles.add(nid)
                cibles.update(graph.voisins(nid))
        return cibles - {self.nid, *graph.voisins(self.nid)}

    def agirSurNoeud(self, graph):
        """Se recharge à son nid ou verse son acide sur une cible."""
        if self.position is self.nid:
            if not self.a_acide:
                self.a_acide = True
                self.attente = SECONDES_DE_RECHARGE
        elif self.a_acide and self.position in self.cibles(graph):
            graph.poser_acide(self.position)
            self.a_acide = False

    def prendreArete(self, graph):
        """Part attaquer avec sa charge. Sinon, retourne au nid."""
        if self.attente > 0:
            return  # elle se recharge
        if not self.a_acide or self.energie < SEUIL_FAIM:
            self.rentrerAuNid()
        elif not self.deplacementDijkstra(self.cibles(graph)):
            self.rentrerAuNid()  # aucun ennemi ou aucun chemin
