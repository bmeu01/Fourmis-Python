import random
import heapq

from model.enums import TypeFourmi, TypePheromone
from model.arete import Arete
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture

EXPLORATION = 0.1  # chance d'ignorer les phéromones


class Fourmis:
    def __init__(self, type_fourmi, id_fourmis, position):
        self.type_fourmi = type_fourmi
        self.id_fourmis = id_fourmis
        self.a_nourriture = False
        self.position = position  # un Noeud ou une Arete
        self.est_vivante = True
        self.neud_origine = None
        self.traverse_fini = True
        self.progression = 0.0  # avancée sur l'arête : 0 = départ, 1 = arrivée
        self.attente = 0.0  # secondes à patienter avant de se mettre en route
        self.memoire_dijkstra = []
        self.chemin = []  # (noeud quitté, arête prise) depuis le nid

        if type_fourmi == TypeFourmi.GUERRIERE:
            self.resistance_acide = 0.9
            self.taille = 2
        if type_fourmi == TypeFourmi.POMPIER:
            self.resistance = 1
            self.taille = 3
        elif type_fourmi == TypeFourmi.EXPLORATRICE:
            self.resistance_acide = 0.7
            self.taille = 1

    # Appelée par le moteur quand la fourmi doit changer de position
    def changerPosition(self):
        if isinstance(self.position, Noeud):
            if self.est_vivante and self.VerifierRespirabilite(self.position):
                self.agirSurNoeud()
                self.changerPositionFeromone(self.position.aretes)
        else:
            self.changerPositionHasard()  # au bout d'une arête : rejoindre le noeud

    # Prendre la nourriture ou la déposer au nid
    def agirSurNoeud(self):
        noeud = self.position
        if isinstance(noeud, Nourriture) and noeud.quantite > 0 and not self.a_nourriture:
            noeud.quantite -= 1
            self.a_nourriture = True
            self.neud_origine = None  # le demi-tour redevient possible
        elif isinstance(noeud, Nid):
            if self.a_nourriture:
                self.neud_origine = None
            self.a_nourriture = False
            self.chemin.clear()

        # Oublier les boucles : on coupe le chemin au premier passage par ce noeud
        for i, (ancien, _) in enumerate(self.chemin):
            if ancien is noeud:
                del self.chemin[i:]
                break

    def changerPositionFeromone(self, aretes: list[Arete]):
        # Regarder feromone et prendre le chemin
        if self.est_vivante:
            if self.VerifierRespirabilite(self.position):
                aretes = [a for a in aretes if a.estAccessible(self)]
                if not aretes:
                    return

                # Quelle trace suivre et quelle trace laisser
                if self.a_nourriture:
                    suivie = TypePheromone.DEPLACEMENT
                    laissee = TypePheromone.NOURRITURE
                else:
                    suivie = TypePheromone.NOURRITURE
                    laissee = TypePheromone.DEPLACEMENT

                if self.a_nourriture and self.chemin and self.chemin[-1][1] in aretes:
                    # Retour au nid : on remonte son propre chemin
                    destination = self.chemin.pop()[1]
                else:
                    # Pas de demi-tour, sauf dans un cul-de-sac
                    choix = [
                        a
                        for a in aretes
                        if a.get_autre_noeud(self.position) is not self.neud_origine
                    ] or aretes
                    # Le plus souvent on garde les traces les plus fortes
                    if random.random() >= EXPLORATION:
                        meilleure = max(a.quantite_pheromone(suivie) for a in choix)
                        choix = [
                            a for a in choix if a.quantite_pheromone(suivie) == meilleure
                        ]
                    destination = random.choice(choix)
                    if not self.a_nourriture:
                        self.chemin.append((self.position, destination))

                destination.ajouter_pheromone(laissee)
                self.neud_origine = self.position
                self.position = destination

    def changerPositionHasard(self):
        if self.est_vivante:
            if self.VerifierRespirabilite(self.position):
                if isinstance(self.position, Noeud):
                    aretes_disponibles = []
                    for arete in self.position.aretes:
                        if arete.estAccessible(self):
                            aretes_disponibles.append(arete)
                    if aretes_disponibles:
                        self.neud_origine = self.position
                        self.position = random.choice(aretes_disponibles)

                elif isinstance(self.position, Arete):
                    # test pour savoir dans quel direction la fourmi doit aller
                    if self.neud_origine != self.position.depart:
                        destination = self.position.depart
                    elif self.neud_origine == self.position.depart:
                        destination = self.position.arrive
                    else:
                        destination = None
                        print("I can not see else we are in big trouble")

                    # avancer vers le neud suivant
                    if destination.estAccessible(self):
                        self.position = destination

                    # retour en arriere si l'arete est en double sens
                    else:
                        if self.position in destination.aretes:
                            self.position = self.neud_origine

                    # si la fourmis ne peut ni avancer ni retour en arriere elle attend

    # fonction utilisée par les pompiers pour eteindre acide
    def deplacementDijkstra(self, objectif):
        if self.est_vivante:
            chemin_plus_court = []
            cout_plus_court = 0

            if isinstance(self.position, Noeud):
                aretes_disponibles = []
                for arete in self.position.aretes:
                    if arete.estAccessible(self):
                        aretes_disponibles.append(arete)
                if aretes_disponibles:
                    self.neud_origine = self.position
                    self.position = random.choice(aretes_disponibles)

            elif isinstance(self.position, Arete):
                # test pour savoir dans quel direction la fourmi doit aller
                if self.neud_origine != self.position.depart:
                    destination = self.position.depart
                if self.neud_origine == self.position.depart:
                    destination = self.position.arrive

                # avancer vers le neud suivant
                if destination.estAccessible(self):
                    self.position = destination

                # retour en arriere si l'arete est en double sens
                else:
                    if self.position in destination.aretes:
                        self.position = self.neud_origine

    def VerifierRespirabilite(self, racine):
        if racine.taux_acide > self.resistance_acide:
            self.est_vivante = False
            return False
        else:
            return True


"""    
on s'arrange pour qu'il y'ai jamais de sens unique puis neud inacessible et si acide 
elle attend dans l'arete et si le taux d'acide monte au dessus de 60% elle meurt et 
si c'est juste encombré alors elle attend que ca se desengorge puis y va
"""
