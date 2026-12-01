from uuid import uuid4

from model.enums import GameState, TypeFourmi
from model.fourmis import Fourmis


class MoteurSimulation:
    """Déplacements, phéromones, logique par tick."""

    def __init__(self, graph, state):
        self.graph = graph
        self.state = state
        self.vitesse = 1 #temps en seconde que met une fourmis à traverser une unité (un tick) de longueur 

    def start_sim(self):
        self.state = GameState.SIMULATION
        # Faire apparaître les fourmis dans leur nid
        # Leur donner la bonne équipe / couleur
        # Les faire bouger et explorer (chance de dévier ou de rester sur le chemin)
        for nid in self.graph.nids:
            self.spawn_ants(nid)

    def start_sim_json(self, fichier_json) : 
        #charger toutes les neuds et attributs sauf aretes
        #charger toutes les aretes et les mettre dans les relier aux neuds 
        return 0 


    # Fait apparaître les fourmis à la position du nid
    def spawn_ants(self, nid):
        for _ in range(5):
            fourmi = Fourmis(TypeFourmi.EXPLORATRICE, uuid4(), nid)
            self.graph.ajouter_fourmi(fourmi)

    def modifierVitesseSimulation(self) : 
        coeficient_vitesse = 1 #input via slider de la vitesse de simulation
        vitesse = self.vitesse * coeficient_vitesse
        return vitesse



    def ticker(self, graphe) : 
        while True : #modifier pour que simulation tourne tant que ya de la bouffe et que ya des fourmis vivantes 
            temps_attente = self.modifierVitesseSimulation(self)
            for fourmi in graphe.inventaire_fourmis :
                fourmi.changerPositionHasard()
            #atttendre temps_attente

    def stop_sim(self):
        self.state = GameState.CONSTRUCTION


