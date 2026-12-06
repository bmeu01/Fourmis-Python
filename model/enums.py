"""Les listes de choix fixes.

auto() donne à chaque choix une valeur différente. Seul le nom compte.
"""

from enum import Enum, auto


class GameState(Enum):
    MENU = auto()
    CONSTRUCTION = auto()  # l'utilisateur modifie le graphe
    SIMULATION = auto()  # les fourmis bougent


class Statut(Enum):
    LIBRE = auto()
    BLOQUE = auto()


class TypeFourmi(Enum):
    GUERRIERE = auto()
    EXPLORATRICE = auto()
    POMPIER = auto()
    VOLEUSE = auto()


class TypePheromone(Enum):
    DEPLACEMENT = auto()  # posée par une fourmi qui cherche de la nourriture
    NOURRITURE = auto()  # posée par une fourmi qui transporte de la nourriture


class TypeSalle(Enum):
    VIDE = auto()
    NID = auto()
    NOURRITURE = auto()
