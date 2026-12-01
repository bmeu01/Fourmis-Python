import random
import heapq

from model.enums import TypeFourmi
from model.arete import Arete
from model.noeud import Noeud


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

        if type_fourmi == TypeFourmi.GUERRIERE:
            self.resistance_acide = 0.9
            self.taille = 2
        if type_fourmi == TypeFourmi.POMPIER:
            self.resistance = 1
            self.taille = 3
        elif type_fourmi == TypeFourmi.EXPLORATRICE:
            self.resistance_acide = 0.7
            self.taille = 1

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
