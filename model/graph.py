import random


class Graph:
    def __init__(self):
        self.noeuds = []
        self.aretes = []
        self.nids = []
        self.fourmis = []

    # Ajoute un noeud dans la liste du graphe
    def ajouter_noeud(self, noeud):
        if noeud is not None and noeud not in self.noeuds:
            self.noeuds.append(noeud)

    # Ajoute un nid dans la liste des nids
    def ajouter_nid(self, nid):
        if nid is not None and nid not in self.nids:
            self.nids.append(nid)

    # Ajoute une arête dans la liste du graphe
    def ajouter_arete(self, arete):
        if arete is not None and arete not in self.aretes:
            self.aretes.append(arete)
            # Un noeud ne connaît que les arêtes par lesquelles on peut le quitter
            arete.depart.aretes.append(arete)
            if arete.double_sens:
                arete.arrive.aretes.append(arete)

    # Renvoie l'arête qui relie les deux noeuds, quel que soit son sens, ou None
    def arete_entre(self, noeud_a, noeud_b):
        for arete in self.aretes:
            if {arete.depart, arete.arrive} == {noeud_a, noeud_b}:
                return arete
        return None

    def rendre_double_sens(self, arete):
        if not arete.double_sens:
            arete.double_sens = True
            arete.arrive.aretes.append(arete)

    def ajouter_fourmi(self, fourmi):
        if fourmi is not None and fourmi not in self.fourmis:
            self.fourmis.append(fourmi)

    def supprimerFourmis(self, nb):
        fourmis_a_supprimer = random.sample(self.fourmis, nb)
        for fourmi in fourmis_a_supprimer:
            fourmi.est_vivante = False
