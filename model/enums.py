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


class TypeSalle(Enum):
    VIDE = auto()
    NID = auto()
    NOURRITURE = auto()
