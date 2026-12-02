"""Le graphe contient toute la fourmilière : noeuds, arêtes et fourmis."""

import random

# À partir de ce taux, un noeud ou une arête contamine ses voisins
SEUIL_CONTAGION = 0.6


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

    def retirerFourmi(self, fourmi):
        if fourmi in self.fourmis and not fourmi.est_vivante:
            self.fourmis.remove(fourmi)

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

    def aretes_reliees(self, noeud):
        """Renvoie toutes les arêtes qui touchent le noeud, quel que soit le sens."""
        return [a for a in self.aretes if noeud in (a.depart, a.arrive)]

    def voisins(self, noeud):
        return [a.get_autre_noeud(noeud) for a in self.aretes_reliees(noeud)]

    # ---------- L'acide ----------

    def poser_acide(self, noeud):
        noeud.taux_acide = max(noeud.taux_acide, self.coef_acide)

    def eteindre(self, noeud):
        """Retire l'acide d'un noeud et des arêtes qui le touchent."""
        noeud.taux_acide = 0.0
        for arete in self.aretes_reliees(noeud):
            arete.taux_acide = 0.0

    def noeuds_a_eteindre(self):
        """Renvoie les noeuds acides et ceux qui touchent une arête acide."""
        noeuds = {n for n in self.noeuds if n.taux_acide > 0}
        for arete in self.aretes:
            if arete.taux_acide > 0:
                noeuds.update((arete.depart, arete.arrive))
        return noeuds

    def _monter(self, taux):
        """Renvoie le taux à l'étape suivante. Il s'arrête vers 0.8."""
        if taux < 1 - self.coef_acide:
            return taux + self.coef_acide
        return taux

    def propagationAcideNoeud(self):
        """Fait monter les noeuds acides. Les plus forts gagnent leurs arêtes."""
        for noeud in self.noeuds:
            if noeud.taux_acide > 0:
                noeud.taux_acide = self._monter(noeud.taux_acide)
                if noeud.taux_acide >= SEUIL_CONTAGION:
                    for arete in self.aretes_reliees(noeud):
                        if arete.taux_acide == 0:
                            arete.taux_acide = self.coef_acide

    def propagationAcideArete(self, aretes_acides):
        """Fait monter les arêtes acides. Les plus fortes gagnent leurs noeuds.

        "aretes_acides" liste les arêtes déjà acides avant cette étape. Une arête
        touchée pendant l'étape ne monte donc pas une deuxième fois.
        """
        for arete in aretes_acides:
            arete.taux_acide = self._monter(arete.taux_acide)
            if arete.taux_acide >= SEUIL_CONTAGION:
                for noeud in (arete.depart, arete.arrive):
                    if noeud.taux_acide == 0:
                        noeud.taux_acide = self.coef_acide
