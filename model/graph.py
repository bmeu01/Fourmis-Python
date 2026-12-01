import random


class Graph:
    def __init__(self):
        self.noeuds = []
        self.aretes = []
        self.nids = []
        self.inventaire_fourmis = []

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
            # Graphe orienté : seul le noeud de départ connaît l'arête
            arete.depart.aretes.append(arete)

    def ajouter_fourmi(self, fourmi):
        if fourmi is not None and fourmi not in self.inventaire_fourmis:
            self.inventaire_fourmis.append(fourmi)

    def supprimerFourmis(self, nb) : 
        fourmis_a_supprimer = random.sample(self.inventaire_fourmis, nb)
        for fourmi in fourmis_a_supprimer : 
            fourmi.est_vivante = False 

