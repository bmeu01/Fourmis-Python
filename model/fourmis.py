import random

from model.arete import Arete
from model.noeud import Noeud


class Fourmis:
    def __init__(self, type_fourmis, id_fourmis, position):
        self.type_fourmis = type_fourmis
        self.id_fourmis = id_fourmis
        self.a_nourriture = False
        self.position = position  # un Noeud ou une Arete

    def changer_position(self):
        if isinstance(self.position, Noeud):
            # Sur un noeud : on prend une de ses arêtes au hasard
            if self.position.aretes:
                self.position = random.choice(self.position.aretes)

        elif isinstance(self.position, Arete):
            # À CORRIGER : peut revenir au départ, alors que le graphe est orienté
            extremites = [
                noeud
                for noeud in (self.position.depart, self.position.arrive)
                if noeud is not None
            ]
            if extremites:
                self.position = random.choice(extremites)

        return self.position
