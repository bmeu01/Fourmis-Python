"""La guerrière se balade, puis attaque à l'acide un point proche d'un nid ennemi.

Comment elle vit :
1. elle patrouille au hasard dans le graphe (sans poser de phéromone) ;
2. après un temps tiré au hasard, elle prépare une attaque : elle choisit un
   noeud du côté ennemi, assez proche d'un nid ennemi, que personne d'autre
   n'a déjà choisi ;
3. elle y va par le plus court chemin et y verse son acide ;
4. elle recommence à patrouiller, et un nouveau temps au hasard démarre.

Si elle ne peut pas attaquer (aucune cible qu'elle puisse atteindre, ou le
chemin se bouche en route), elle n'insiste pas : elle patrouille et retente
au prochain temps d'attente.

Elle n'entre jamais dans une zone fleurie : ses pattes piétineraient les fleurs.

Les guerrières n'attaquent donc pas toutes en même temps, ni au même endroit.
"""

import random

from model.enums import TypeFourmi
from model.fourmis import SEUIL_FAIM, Fourmis

# Secondes de promenade avant une attaque, tirées au hasard entre ces deux valeurs
ATTENTE_MIN = 5
ATTENTE_MAX = 20
# Une cible est à au plus PORTEE arêtes d'un nid ennemi
PORTEE = 2


class Guerriere(Fourmis):
    type_fourmi = TypeFourmi.GUERRIERE
    resistance_acide = 0.9
    sensibilite_acide = 0.3  # l'acide l'intoxique beaucoup moins vite
    poid = 2
    entre_zone_fleurie = False

    def __init__(self, id_fourmis, nid):
        super().__init__(id_fourmis, nid)
        self.a_acide = False  # True quand elle part attaquer avec sa charge
        self.cible = None  # le noeud qu'elle va attaquer
        self.avant_attaque = random.uniform(ATTENTE_MIN, ATTENTE_MAX)

    # ---------- Le temps ----------

    def passerLeTemps(self, duree):
        """Le compte à rebours avant la prochaine attaque."""
        if not self.a_acide and not self.abandon:
            self.avant_attaque -= duree
            if self.avant_attaque <= 0:
                self.a_acide = True  # prête : elle choisit sa cible au prochain noeud

    # ---------- Le choix de la cible ----------

    def cibles_possibles(self, graph):
        """Les noeuds proches d'un nid ennemi, et plus près de lui que de son propre nid."""
        chez_moi = graph.distances_en_aretes(self.nid)
        cibles = []
        for nid in graph.nids:
            if nid is self.nid:
                continue
            chez_eux = graph.distances_en_aretes(nid)
            for noeud, distance in chez_eux.items():
                proche = distance <= PORTEE
                cote_ennemi = distance < chez_moi.get(noeud, float("inf"))
                # Pas les nids, ni le marécage (on s'y perd), ni les zones fleuries
                interdit = noeud in graph.nids or noeud.zone is not None or noeud.est_fleuri()
                if proche and cote_ennemi and not interdit:
                    cibles.append(noeud)
        return cibles

    def cibles_prises(self, graph):
        """Les cibles déjà choisies par les autres guerrières vivantes."""
        return {
            f.cible
            for f in graph.fourmis
            if isinstance(f, Guerriere) and f is not self and f.est_vivante and f.cible
        }

    def atteignables(self):
        """Les noeuds qu'elle peut atteindre d'ici en ce moment (parcours en largeur)."""
        vus = {self.position}
        file = [self.position]
        for noeud in file:  # la liste grandit pendant la boucle
            for arete in noeud.aretes:
                voisin = arete.get_autre_noeud(noeud)
                if voisin not in vus and arete.estAccessible(self) and voisin.estAccessible(self):
                    vus.add(voisin)
                    file.append(voisin)
        return vus

    def choisirCible(self, graph):
        """Tire au hasard une cible libre et atteignable. Si toutes sont prises, une
        cible atteignable quelconque ; s'il n'y en a aucune, pas de cible."""
        atteignables = self.atteignables()
        possibles = [n for n in self.cibles_possibles(graph) if n in atteignables]
        prises = self.cibles_prises(graph)
        libres = [n for n in possibles if n not in prises]
        choix = libres or possibles  # "or" prend "possibles" si "libres" est vide
        self.cible = random.choice(choix) if choix else None

    def finirAttaque(self):
        """Elle repart se promener. Un nouveau temps au hasard démarre."""
        self.cible = None
        self.a_acide = False
        self.avant_attaque = random.uniform(ATTENTE_MIN, ATTENTE_MAX)

    def abandonner(self):
        super().abandonner()
        self.cible = None
        self.a_acide = False  # elle n'attaquera plus

    # ---------- Les actions ----------

    def agirSurNoeud(self, graph):
        """Verse son acide en arrivant sur sa cible."""
        if self.a_acide and self.position is self.cible:
            # L'acide retient son équipe : ses pompiers le laisseront en place
            graph.poser_acide(self.position, self.nid)
            self.nid.stats.attaques += 1
            self.finirAttaque()

    def prendreArete(self, graph):
        """Mange au nid si elle a faim, attaque si elle est prête, sinon patrouille."""
        if self.energie < SEUIL_FAIM:
            self.rentrerAuNid()
            return

        if self.a_acide:
            if self.cible is None:
                self.choisirCible(graph)
            if self.cible is not None and self.deplacementDijkstra({self.cible}):
                return
            # Aucune cible atteignable, ou le chemin s'est bouché en route : pas d'attaque
            # cette fois, elle patrouille et retentera au prochain temps d'attente
            self.finirAttaque()

        self.patrouiller()
