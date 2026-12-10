"""L'exploratrice cherche la nourriture et la rapporte à son nid."""

import random

from model.enums import TypeFourmi, TypePheromone
from model.fourmis import Fourmis
from model.nourriture import Nourriture
from model.statistiques import Trajet

EXPLORATION = 0.1  # chance d'ignorer les phéromones : 0.1 veut dire 1 fois sur 10


class Exploratrice(Fourmis):
    type_fourmi = TypeFourmi.EXPLORATRICE

    def __init__(self, id_fourmis, nid):
        super().__init__(id_fourmis, nid)
        self.chemin = []  # liste de (noeud quitté, arête prise) depuis le nid
        # Mesures de l'aller en cours, pour comparer avec les algorithmes
        self.distance_marchee = 0.0
        self.etapes = 0  # tunnels traversés depuis le nid, détours compris
        self.duree_trajet = 0.0

    def passerLeTemps(self, duree):
        self.duree_trajet += duree

    def sEngager(self, arete):
        super().sEngager(arete)
        self.distance_marchee += arete.longueur
        self.etapes += 1

    def agirSurNoeud(self, graph):
        """Dépose la nourriture à son nid ou en prend une unité à la source.

        Après l'une de ces deux actions, la fourmi oublie le noeud d'où elle
        vient. Elle peut ainsi faire demi-tour.
        """
        noeud = self.position

        if noeud is self.nid:
            if self.a_nourriture:
                self.a_nourriture = False
                noeud.stock += 1  # la nourriture rejoint la réserve du nid
                noeud.stats.nourriture_rapportee += 1
                self.noeud_origine = None
            self.chemin.clear()  # un nouveau trajet commence ici
            self.distance_marchee = 0.0
            self.etapes = 0
            self.duree_trajet = 0.0

        elif isinstance(noeud, Nourriture):
            if noeud.quantite > 0 and not self.a_nourriture:
                noeud.quantite -= 1
                self.a_nourriture = True
                self.noeud_origine = None
                self.noterTrajet(noeud)

        self.oublierBoucle()

    def noterTrajet(self, nourriture):
        """Garde les mesures de cet aller dans les statistiques de l'équipe."""
        if not self.chemin or self.chemin[0][0] is not self.nid:
            return  # le trajet n'est pas parti du nid (elle a mangé sa charge en route)
        noeuds = [n for n, _ in self.chemin] + [nourriture]
        longueur = sum(a.longueur for _, a in self.chemin)
        trajet = Trajet(self.distance_marchee, self.duree_trajet, noeuds, longueur, self.etapes)
        self.nid.stats.noter_trajet(nourriture, trajet)

    def oublierBoucle(self):
        """Efface du chemin le détour qui ramène à un noeud déjà visité.

        Le retour au nid ne repasse donc pas par les boucles inutiles.
        """
        for i, (noeud, _) in enumerate(self.chemin):
            if noeud is self.position:
                del self.chemin[i:]
                return

    def prendreArete(self, graph):
        """Choisit une arête, y pose une phéromone puis s'y engage."""
        aretes = self.aretesPraticables()
        if not aretes or (self.a_nourriture and self.enfermee(aretes)):
            self.bloquee = True
            return  # aucune sortie : la fourmi attend sur le noeud

        if self.a_nourriture and self.chemin and self.chemin[-1][1] in aretes:
            # Retour au nid : la fourmi remonte son propre chemin
            _, destination = self.chemin.pop()
        else:
            destination = self.choisirArete(aretes)
            if not self.a_nourriture:
                self.chemin.append((self.position, destination))

        # Le type de phéromone indique à son équipe ce que faisait la fourmi
        if self.a_nourriture:
            destination.ajouter_pheromone(self.nid, TypePheromone.NOURRITURE)
        else:
            destination.ajouter_pheromone(self.nid, TypePheromone.DEPLACEMENT)

        self.sEngager(destination)

    def enfermee(self, aretes):
        """Dit si la fourmi est enfermée entre deux salles.

        C'est le cas quand un seul tunnel est praticable et que la salle au bout
        n'a pas d'autre sortie. Chargée, la fourmi attend alors qu'un passage
        s'ouvre, au lieu de faire des allers-retours et de manger sa charge.
        """
        if len(aretes) != 1:
            return False
        autre = aretes[0].get_autre_noeud(self.position)
        if autre is self.nid or autre.zone is not None:
            return False
        return not any(
            a is not aretes[0]
            and a.estAccessible(self)
            and a.get_autre_noeud(autre).estAccessible(self)
            for a in autre.aretes
        )

    def marcherAuHasard(self):
        """Comme toutes les fourmis, mais à vide elle retient son chemin pour rentrer."""
        aretes = self.aretesPraticables()
        if aretes:
            destination = random.choice(aretes)
            # Chargée, elle ne note rien : sinon, à la sortie du marécage, elle
            # remonterait son dernier pas et y retournerait
            if not self.a_nourriture:
                # oublierBoucle() effacera les allers-retours à l'arrivée
                self.chemin.append((self.position, destination))
            self.sEngager(destination)
        else:
            self.bloquee = True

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

            # Elle lit seulement les phéromones de sa propre équipe
            forces = [a.quantite_pheromone(self.nid, suivie) for a in choix]
            maximum = max(forces)
            choix = [a for a, force in zip(choix, forces) if force == maximum]

        # S'il reste plusieurs arêtes, le hasard décide
        return random.choice(choix)
