"""Le comportement d'une fourmi : ce qu'elle fait et où elle va."""

import random

from model.enums import TypeFourmi, TypePheromone
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture

EXPLORATION = 0.1  # chance d'ignorer les phéromones : 0.1 veut dire 1 fois sur 10

# Pour chaque type de fourmi : (taux d'acide maximal qu'elle supporte, taille)
CARACTERISTIQUES = {
    TypeFourmi.EXPLORATRICE: (0.7, 1),
    TypeFourmi.GUERRIERE: (0.9, 2),
    TypeFourmi.POMPIER: (1.0, 3),
}


class Fourmis:
    """Une fourmi est toujours sur un noeud ou sur une arête.

    Sur un noeud, elle choisit une arête. Au bout de cette arête, elle entre
    dans le noeud suivant. Le moteur de simulation décide du moment.

    Idées de départ, pas encore codées en entier :
    - le graphe n'a pas de sens unique qui mène à un noeud sans sortie
    - devant un noeud plein, la fourmi attend puis elle entre
    - devant de l'acide, elle attend sur son arête
    - elle meurt si le taux d'acide dépasse 60 %
    """

    def __init__(self, type_fourmi, id_fourmis, position):
        self.type_fourmi = type_fourmi
        self.id_fourmis = id_fourmis
        self.resistance_acide, self.taille = CARACTERISTIQUES[type_fourmi]
        self.est_vivante = True
        self.a_nourriture = False

        self.position = position  # le Noeud ou l'Arete où se trouve la fourmi
        self.noeud_origine = None  # le dernier noeud quitté
        self.progression = 0.0  # part de l'arête déjà parcourue, de 0 à 1
        self.attente = 0.0  # secondes qui restent avant de quitter le nid
        self.chemin = []  # liste de (noeud quitté, arête prise) depuis le nid
        self.memoire_dijkstra = []  # prévu pour le chemin le plus court

    def changerPosition(self):
        """Fait passer la fourmi d'un noeud à une arête ou l'inverse."""
        if not self.est_vivante or not self.VerifierRespirabilite(self.position):
            return

        if isinstance(self.position, Noeud):
            self.agirSurNoeud()
            self.prendreArete()
        else:
            self.entrerDansNoeud()

    # ---------- Sur un noeud ----------

    def agirSurNoeud(self):
        """Dépose la nourriture au nid ou en prend une unité à la source.

        Après l'une de ces deux actions, la fourmi oublie le noeud d'où elle
        vient. Elle peut ainsi faire demi-tour.
        """
        noeud = self.position

        if isinstance(noeud, Nid):
            if self.a_nourriture:
                self.a_nourriture = False
                self.noeud_origine = None
            self.chemin.clear()  # un nouveau trajet commence ici

        elif isinstance(noeud, Nourriture):
            if noeud.quantite > 0 and not self.a_nourriture:
                noeud.quantite -= 1
                self.a_nourriture = True
                self.noeud_origine = None

        self.oublierBoucle()

    def oublierBoucle(self):
        """Efface du chemin le détour qui ramène à un noeud déjà visité.

        Le retour au nid ne repasse donc pas par les boucles inutiles.
        """
        for i, (noeud, _) in enumerate(self.chemin):
            if noeud is self.position:
                del self.chemin[i:]
                return

    def prendreArete(self):
        """Choisit une arête, y pose une phéromone puis s'y engage."""
        aretes = [a for a in self.position.aretes if a.estAccessible(self)]
        if not aretes:
            return  # aucune sortie : la fourmi attend sur le noeud

        if self.a_nourriture and self.chemin and self.chemin[-1][1] in aretes:
            # Retour au nid : la fourmi remonte son propre chemin
            _, destination = self.chemin.pop()
        else:
            destination = self.choisirArete(aretes)
            if not self.a_nourriture:
                self.chemin.append((self.position, destination))

        # Le type de phéromone indique aux autres ce que faisait la fourmi
        if self.a_nourriture:
            destination.ajouter_pheromone(TypePheromone.NOURRITURE)
        else:
            destination.ajouter_pheromone(TypePheromone.DEPLACEMENT)

        self.noeud_origine = self.position
        self.position = destination

    def choisirArete(self, aretes):
        """Renvoie une des arêtes, choisie d'après les phéromones et le hasard."""
        # La fourmi évite le demi-tour, sauf dans un cul-de-sac
        sans_demi_tour = [
            a
            for a in aretes
            if a.get_autre_noeud(self.position) is not self.noeud_origine
        ]
        choix = sans_demi_tour or aretes  # "or" prend "aretes" si la liste est vide

        if random.random() >= EXPLORATION:
            # Une fourmi chargée cherche le nid : elle suit les fourmis qui en viennent.
            # Une fourmi vide suit celles qui rapportent de la nourriture.
            if self.a_nourriture:
                suivie = TypePheromone.DEPLACEMENT
            else:
                suivie = TypePheromone.NOURRITURE

            # Elle garde seulement les arêtes où cette phéromone est la plus forte
            maximum = max(a.quantite_pheromone(suivie) for a in choix)
            choix = [a for a in choix if a.quantite_pheromone(suivie) == maximum]

        # S'il reste plusieurs arêtes, le hasard décide
        return random.choice(choix)

    # ---------- Au bout d'une arête ----------

    def entrerDansNoeud(self):
        """Entre dans le noeud au bout de l'arête, si ce noeud l'accepte."""
        destination = self.position.get_autre_noeud(self.noeud_origine)

        if destination.estAccessible(self) and self.VerifierRespirabilite(destination) :
            self.position = destination
        elif self.position in destination.aretes:
            # L'arête est à double sens : la fourmi retourne d'où elle vient
            self.position = self.noeud_origine
        # Dans le dernier cas, la fourmi attend sur l'arête

    # ---------- Divers ----------

    def deplacementDijkstra(self, objectif):
        """À écrire : suivre le chemin le plus court vers "objectif".

        Les fourmis pompiers utiliseront cette méthode pour éteindre l'acide.
        """
        raise NotImplementedError

    def VerifierRespirabilite(self, lieu):
        """Renvoie True si la fourmi survit à l'acide de ce lieu.

        Dans le cas contraire, la fourmi meurt.
        """
        if lieu.taux_acide > self.resistance_acide:
            self.est_vivante = False
            return False
        return True
