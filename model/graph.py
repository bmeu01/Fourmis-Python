"""Le graphe contient toute la fourmilière : noeuds, arêtes et fourmis."""

import random

from model.racine import COEF_ACIDE

# Portée d'attaque des guerrières si la carte n'en donne pas : une cible est
# à au plus 2 arêtes d'un nid ennemi
PORTEE_ATTAQUE = 2


class Graph:
    def __init__(self):
        self.noeuds = []
        self.aretes = []
        self.nids = []  # les nids sont aussi dans "noeuds"
        self.fourmis = []
        self.zones = []  # les zones spéciales, par exemple le marécage
        self.coef_acide = COEF_ACIDE
        self.portee_attaque = PORTEE_ATTAQUE  # lue dans le JSON ("portee_attaque")

    # Les méthodes "ajouter" ignorent None et les éléments déjà présents
    def ajouter_noeud(self, noeud):
        if noeud is not None and noeud not in self.noeuds:
            self.noeuds.append(noeud)

    def ajouter_nid(self, nid):
        if nid is not None and nid not in self.nids:
            self.nids.append(nid)

    def ajouter_zone(self, zone):
        if zone is not None and zone not in self.zones:
            self.zones.append(zone)

    def ajouter_fourmi(self, fourmi):
        if fourmi is not None and fourmi not in self.fourmis:
            self.fourmis.append(fourmi)

    def retirerFourmi(self, fourmi):
        if fourmi in self.fourmis and not fourmi.est_vivante:
            self.fourmis.remove(fourmi)
            if fourmi in fourmi.position.cadavres:
                fourmi.position.cadavres.remove(fourmi)  # le tunnel est de nouveau libre
                fourmi.position.mettreAJourOccupation()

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
            fourmi.kill()  # kill() la retire aussi de la liste de son noeud ou arête

    def aretes_reliees(self, noeud):
        """Renvoie toutes les arêtes qui touchent le noeud, quel que soit le sens."""
        return [a for a in self.aretes if noeud in (a.depart, a.arrive)]

    def voisins(self, noeud):
        return [a.get_autre_noeud(noeud) for a in self.aretes_reliees(noeud)]

    # ---------- L'acide ----------

    # Pour fourmis guerrières
    def poser_acide(self, noeud, equipe=None):
        noeud.poser_acide(self.coef_acide, equipe)

    def eteindre(self, noeud):
        """Retire l'acide d'un noeud et des arêtes qui le touchent."""
        # diminuer_taux_acide() ne descend jamais sous 0 (avant : jusqu'à -0.7)
        noeud.diminuer_taux_acide(self.coef_acide * 0.5)
        for arete in self.aretes_reliees(noeud):
            arete.taux_acide = 0.0
            arete.oublier_acide()

    def noeuds_a_eteindre(self):
        """Renvoie les noeuds à éteindre, dans tout le graphe.

        Un noeud est à éteindre s'il est acide ou s'il touche une arête acide.
        L'équipe qui a lancé l'acide ne compte pas : les pompiers éteignent
        tout, même l'acide d'une équipière.
        """
        noeuds = {n for n in self.noeuds if n.taux_acide > 0}
        for arete in self.aretes:
            if arete.taux_acide > 0:
                noeuds.update((arete.depart, arete.arrive))
        return noeuds

    def distances_en_aretes(self, depart):
        """Renvoie {noeud: nombre d'arêtes depuis "depart"} (parcours en largeur)."""
        distances = {depart: 0}
        file = [depart]
        for noeud in file:  # la liste grandit pendant la boucle
            for voisin in self.voisins(noeud):
                if voisin not in distances:
                    distances[voisin] = distances[noeud] + 1
                    file.append(voisin)
        return distances

    def propagationAcideNoeud(self):
        """Fait monter les noeuds acides. Les plus forts gagnent leurs arêtes."""
        for noeud in self.noeuds:
            if noeud.taux_acide > 0:
                noeud.augmenter_taux_acide(self.coef_acide)
                if noeud.est_contagieux():
                    for arete in self.aretes_reliees(noeud):
                        arete.contaminer(self.coef_acide, noeud.equipe_acide)

    def propagationAcideArete(self, aretes_acides):
        """Fait monter les arêtes acides. Les plus fortes gagnent leurs noeuds.

        "aretes_acides" liste les arêtes déjà acides avant cette étape. Une arête
        touchée pendant l'étape ne monte donc pas une deuxième fois.
        """
        for arete in aretes_acides:
            arete.augmenter_taux_acide(self.coef_acide)
            if arete.est_contagieux():
                for noeud in (arete.depart, arete.arrive):
                    noeud.contaminer(self.coef_acide, arete.equipe_acide)
