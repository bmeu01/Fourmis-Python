"""Ce que toutes les fourmis savent faire : marcher, manger, respirer et mourir.

Les trois types de fourmis héritent de la classe Fourmis. Ils sont décrits dans
exploratrice.py, pompier.py et guerriere.py.
"""

import heapq
import random
from itertools import count

from model.noeud import Noeud
from model.nourriture import Nourriture

# L'énergie se compte en longueur d'arête : une fourmi pleine peut marcher 300
ENERGIE_MAX = 300
SEUIL_FAIM = 90  # sous cette énergie, la fourmi a faim

# L'intoxication va de 0 (en bonne santé) à 1 (la fourmi meurt).
# Chaque valeur ci-dessous est multipliée par le taux d'acide du lieu.
DOSE_PAR_NOEUD = 0.5  # reçue en entrant dans un noeud
EXPOSITION_PAR_SECONDE = 0.25  # reçue tant que la fourmi reste dans l'acide
RECUPERATION_PAR_SECONDE = 0.02  # perdue chaque seconde loin de l'acide


class Fourmis:
    """Une fourmi est toujours sur un noeud ou sur une arête.

    Sur un noeud, elle agit, elle mange puis elle choisit une arête. Au bout de
    cette arête, elle entre dans le noeud suivant. Le moteur de simulation
    décide du moment.
    """

    # Chaque type de fourmi remplace ces valeurs
    type_fourmi = None
    resistance_acide = 0.7  # la fourmi n'entre pas là où le taux est plus fort
    sensibilite_acide = 1.0  # 0 : l'acide ne l'intoxique jamais
    poid = 1

    def __init__(self, id_fourmis, nid):
        self.id_fourmis = id_fourmis
        self.nid = nid  # le nid de son équipe
        self.position = nid  # le Noeud ou l'Arete où se trouve la fourmi
        self.noeud_origine = None  # le dernier noeud quitté
        self.progression = 0.0  # part de l'arête déjà parcourue, de 0 à 1
        self.attente = 0.0  # secondes qui restent avant de se remettre en route

        self.est_vivante = True
        self.temps_mort = 0.0  # secondes depuis la mort, pour la garder à l'écran
        self.intoxication = 0.0  # de 0 à 1
        self.energie = ENERGIE_MAX  # à zéro, la fourmi meurt de faim
        self.a_nourriture = False

        nid.ajouterFourmisDansRacine(self)  # elle naît dans son nid

    def allerA(self, lieu):
        """Change de position et met à jour la liste des fourmis des deux lieux.

        Toute la fourmi passe par ici pour bouger : un Noeud comme une Arete
        sont des Racine, donc la même liste sert partout.
        """
        self.position.retirerFourmisDansRacine(self)
        self.position = lieu
        lieu.ajouterFourmisDansRacine(self)

    # ---------- La santé ----------

    def kill(self):
        """Tue la fourmi. Le moteur la retire ensuite du graphe."""
        self.est_vivante = False
        # Une fourmi morte ne prend plus de place dans le noeud ou l'arête
        self.position.retirerFourmisDansRacine(self)

    def subirAcide(self, duree):
        """Intoxique la fourmi selon le lieu où elle passe "duree" secondes."""
        taux = self.position.taux_acide
        if taux > 0:
            self.intoxiquer(taux * EXPOSITION_PAR_SECONDE * duree)
        else:
            perte = RECUPERATION_PAR_SECONDE * duree
            self.intoxication = max(0.0, self.intoxication - perte)

    def intoxiquer(self, dose):
        dose *= self.sensibilite_acide
        self.intoxication = min(1.0, self.intoxication + dose)
        if self.intoxication >= 1.0:
            # Le lieu retient que l'acide a tué une fourmi de cette équipe
            self.position.equipes_touchees.add(self.nid)
            self.kill()

    def passerLeTemps(self, duree):
        """Appelée à chaque pas du moteur. Un type de fourmi peut s'en servir."""

    def manger(self):
        self.energie = ENERGIE_MAX

    def seNourrir(self):
        """Mange au nid. Ailleurs, la fourmi mange seulement si elle a faim."""
        if self.position is self.nid:
            self.manger()
            return
        if self.energie >= SEUIL_FAIM:
            return

        noeud = self.position
        if isinstance(noeud, Nourriture) and noeud.quantite > 0:
            noeud.quantite -= 1  # elle se sert à la source
            self.manger()
        elif self.a_nourriture:
            self.a_nourriture = False  # elle mange ce qu'elle transportait
            self.manger()

    # ---------- Le déplacement ----------

    def changerPosition(self, graph):
        """Fait passer la fourmi d'un noeud à une arête ou l'inverse."""
        if not self.est_vivante:
            return

        if not isinstance(self.position, Noeud):
            self.entrerDansNoeud()
            return

        self.agirSurNoeud(graph)
        self.seNourrir()
        if self.energie <= 0:
            self.kill()  # morte de faim
            return

        if self.position.zone is not None:
            self.marcherAuHasard()  # perdue dans le marécage
        else:
            self.prendreArete(graph)

    def agirSurNoeud(self, graph):
        """Le travail propre au type de fourmi, fait en arrivant sur un noeud."""

    def prendreArete(self, graph):
        """Choisit la prochaine arête. Chaque type de fourmi écrit sa version."""
        raise NotImplementedError

    def marcherAuHasard(self):
        """Prend une arête au hasard, sans poser de phéromone."""
        aretes = self.aretesPraticables()
        if aretes:
            self.sEngager(random.choice(aretes))

    def aretesPraticables(self):
        """Renvoie les arêtes qui partent d'ici vers un lieu supportable.

        La fourmi sent aussi le noeud au bout du tunnel : s'il est trop acide,
        elle ne s'engage pas vers lui.
        """
        return [
            a
            for a in self.position.aretes
            if a.estAccessible(self)
            and a.get_autre_noeud(self.position).estAccessible(self)
        ]

    def sEngager(self, arete):
        self.energie -= arete.longueur  # marcher coûte de l'énergie
        self.noeud_origine = self.position
        self.allerA(arete)

    def entrerDansNoeud(self):
        """Entre dans le noeud au bout de l'arête, si ce noeud l'accepte."""
        destination = self.position.get_autre_noeud(self.noeud_origine)

        if destination.estAccessible(self):
            self.allerA(destination)
            self.intoxiquer(destination.taux_acide * DOSE_PAR_NOEUD)
        elif self.position in destination.aretes:
            # L'arête est à double sens : la fourmi fait demi-tour et repart à pied
            self.noeud_origine = destination
            self.progression = 0.0
        # Dans le dernier cas, la fourmi attend sur l'arête

    def deplacementDijkstra(self, objectifs):
        """Prend la première arête du chemin le plus court vers un des objectifs.

        La méthode de Dijkstra visite les noeuds du plus proche au plus lointain.
        Renvoie False si la fourmi est déjà arrivée ou si aucun chemin existe.
        """
        if self.position in objectifs:
            return False

        ordre = count()  # départage deux chemins de même longueur
        a_visiter = [(0.0, next(ordre), self.position, None)]
        visites = set()
        while a_visiter:
            distance, _, noeud, premiere = heapq.heappop(a_visiter)
            if noeud in visites:
                continue
            visites.add(noeud)
            if noeud in objectifs:
                self.sEngager(premiere)
                return True

            for arete in noeud.aretes:
                voisin = arete.get_autre_noeud(noeud)
                if arete.estAccessible(self) and voisin.estAccessible(self):
                    suite = (
                        distance + arete.longueur,
                        next(ordre),
                        voisin,
                        premiere or arete,
                    )
                    heapq.heappush(a_visiter, suite)
        return False

    def rentrerAuNid(self):
        """Avance vers le nid. Une fois arrivée, ou bloquée, la fourmi patiente."""
        if not self.deplacementDijkstra({self.nid}):
            self.attente = 1.0  # elle regarde de nouveau dans une seconde
