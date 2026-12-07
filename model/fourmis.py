"""Ce que toutes les fourmis savent faire : marcher, manger, respirer et mourir.

Les quatre types de fourmis héritent de la classe Fourmis. Ils sont décrits dans
exploratrice.py, pompier.py, guerriere.py et voleuse.py.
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

# Une équipe sans exploratrice est perdue : ses fourmis errent sans manger et
# perdent en plus cette énergie chaque seconde. Elles meurent en moins de 30 s.
FATIGUE_PAR_SECONDE = ENERGIE_MAX / 30

# Chemin le moins encombré : un tunnel plein compte pour 1 + POIDS_ENCOMBREMENT
# fois sa longueur. Avec 3, un tunnel plein "vaut" quatre tunnels vides.
POIDS_ENCOMBREMENT = 3


def cout_longueur(arete, voisin):
    """Chemin le plus court : le coût est la longueur du tunnel."""
    return arete.longueur


def cout_encombrement(arete, voisin):
    """Chemin le moins encombré : longueur x (1 + 3 x occupation du tunnel et de la salle)."""
    occupation = arete.taux_occupation + voisin.taux_occupation
    return arete.longueur * (1 + POIDS_ENCOMBREMENT * occupation)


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
    poid = 1  # place prise dans une salle ; la fourmi est dessinée plus grosse
    entre_zone_fleurie = True  # False : la fourmi évite les zones fleuries
    abandon = False  # True quand son équipe a perdu toutes ses exploratrices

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
        self.bloquee = False  # True quand elle voudrait avancer mais ne peut pas (point d'exclamation)

        nid.ajouterFourmisDansRacine(self)  # elle naît dans son nid

    def allerA(self, lieu):
        """Change de position et met à jour la liste des fourmis des deux lieux.

        Toute la fourmi passe par ici pour bouger : un Noeud comme une Arete
        sont des Racine, donc la même liste sert partout.
        """
        self.position.retirerFourmisDansRacine(self)
        self.position = lieu
        lieu.ajouterFourmisDansRacine(self)
        self.bloquee = False

    # ---------- La santé ----------

    def kill(self, cause="tuée"):
        """Tue la fourmi. Le moteur la retire ensuite du graphe.

        "cause" vaut "acide", "faim" ou "tuée". Le bilan de fin la compte.
        """
        if not self.est_vivante:
            return
        self.est_vivante = False
        stats = self.nid.stats
        stats.mortes[self.type_fourmi] += 1
        stats.causes[cause] += 1
        # Elle quitte la liste des vivantes, mais son corps reste là DUREE_AGONIE secondes :
        # dans une salle il prend encore sa place, dans un tunnel il bloque le passage
        self.position.retirerFourmisDansRacine(self)
        self.position.cadavres.append(self)
        self.position.mettreAJourOccupation()
        self.bloquee = False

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
            self.kill("acide")

    def passerLeTemps(self, duree):
        """Appelée à chaque pas du moteur. Un type de fourmi peut s'en servir."""

    def abandonner(self):
        """Son équipe a perdu : la fourmi lâche tout et erre jusqu'à mourir."""
        self.abandon = True
        self.a_nourriture = False

    def sEpuiser(self, duree):
        """Une fourmi qui a abandonné perd de l'énergie même immobile."""
        self.energie -= FATIGUE_PAR_SECONDE * duree
        if self.energie <= 0:
            self.kill("faim")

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

        if not self.abandon:
            # Une fourmi qui a abandonné ne travaille plus et ne mange plus
            self.agirSurNoeud(graph)
            self.seNourrir()
        if self.energie <= 0:
            self.kill("faim")
            return

        if self.abandon:
            self.patrouiller()  # elle erre au hasard
        elif self.position.zone is not None:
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
        else:
            self.bloquee = True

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

    def patrouiller(self):
        """Marche au hasard sans faire demi-tour, sauf dans un cul-de-sac."""
        aretes = self.aretesPraticables()
        sans_demi_tour = [
            a for a in aretes if a.get_autre_noeud(self.position) is not self.noeud_origine
        ]
        choix = sans_demi_tour or aretes
        if choix:
            self.sEngager(random.choice(choix))
        else:
            self.attente = 1.0  # coincée : elle regarde de nouveau dans une seconde
            self.bloquee = True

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
            self.bloquee = False
        else:
            self.bloquee = True  # sens unique : elle attend sur l'arête que le noeud se libère

    def deplacementDijkstra(self, objectifs, cout=cout_longueur):
        """Prend la première arête du meilleur chemin vers un des objectifs.

        La méthode de Dijkstra visite les noeuds du plus proche au plus lointain.
        "cout" donne le prix d'un tunnel : cout_longueur (le plus court) ou
        cout_encombrement (le moins encombré). Les lieux interdits à cette fourmi
        (trop pleins, trop acides, fleuris pour une guerrière) sont sautés.
        Complexité : O((N + A) log N) avec N noeuds et A arêtes.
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
                        distance + cout(arete, voisin),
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
            self.bloquee = self.position is not self.nid  # arrivée, elle se repose ; sinon, coincée
