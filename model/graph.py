"""Le graphe contient toute la fourmilière : noeuds, arêtes et fourmis."""

import random


class Graph:
    def __init__(self):
        self.noeuds = []
        self.aretes = []
        self.nids = []  # les nids sont aussi dans "noeuds"
        self.fourmis = []
        self.coef_acide = 0.2

    # Les méthodes "ajouter" ignorent None et les éléments déjà présents

    def ajouter_noeud(self, noeud):
        if noeud is not None and noeud not in self.noeuds:
            self.noeuds.append(noeud)

    def ajouter_nid(self, nid):
        if nid is not None and nid not in self.nids:
            self.nids.append(nid)

    def ajouter_fourmi(self, fourmi):
        if fourmi is not None and fourmi not in self.fourmis:
            self.fourmis.append(fourmi)

    def ajouter_arete(self, arete):
        if arete is None or arete in self.aretes:
            return

        self.aretes.append(arete)
        # Un noeud connaît seulement les arêtes qui permettent de le quitter
        arete.depart.aretes.append(arete)
        if arete.double_sens:
            arete.arrive.aretes.append(arete)

    def arete_entre(self, noeud_a, noeud_b):
        """Renvoie l'arête qui relie les deux noeuds, dans un sens ou l'autre.

        Renvoie None si aucune arête ne les relie.
        """
        for arete in self.aretes:
            if {arete.depart, arete.arrive} == {noeud_a, noeud_b}:
                return arete
        return None

    def rendre_double_sens(self, arete):
        if not arete.double_sens:
            arete.double_sens = True
            # Le noeud d'arrivée permet maintenant de prendre cette arête
            arete.arrive.aretes.append(arete)

    def supprimerFourmis(self, nb):
        """Tue "nb" fourmis choisies au hasard. Elles restent dans la liste."""
        for fourmi in random.sample(self.fourmis, nb):
            fourmi.est_vivante = False

    def propagationAcideNoeud(self) :
        for noeud in self.noeuds : 
            if noeud.taux_acide > 0 :
                if noeud.taux_acide < 1 - self.coef_acide : 
                    noeud.taux_acide += self.coef_acide
                if noeud.taux_acide >= 0.6 :
                    for arete in noeud.aretes : 
                        if arete.taux_acide == 0 : 
                            arete.taux_acide = self.coef_acide

    def propagationAcideArete(self) :
        pass  # TODO : à écrire (une fonction ne peut pas rester vide)
