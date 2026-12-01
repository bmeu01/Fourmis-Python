"""Les listes de choix fixes."""

from enum import Enum, auto


class GameState(Enum):
    MENU = auto()
    CONSTRUCTION = auto()
    SIMULATION = auto()


class Statut(Enum):
    LIBRE = auto()
    BLOQUE = auto()


class TypeFourmi(Enum):
    GUERRIERE = auto()
    EXPLORATRICE = auto()
    POMPIER = auto()


class TypePheromone(Enum):
    DEPLACEMENT = auto()  # posée par une fourmi qui cherche de la nourriture
    NOURRITURE = auto()  # posée par une fourmi qui en rapporte au nid


class TypeSalle(Enum):
    VIDE = auto()
    NID = auto()
    NOURRITURE = auto()
