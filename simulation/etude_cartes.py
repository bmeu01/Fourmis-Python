"""Le même essai répété sur chaque carte : comment le travail grandit avec la taille.

Pour chaque carte, on lance plusieurs fois la comparaison de duel.py, du premier
nid vers sa nourriture la plus éloignée. On garde les valeurs médianes : les
fourmis marchent en partie au hasard, un seul essai ne suffit pas.
"""

import statistics

from model.chargement import charger_json
from simulation.duel import Comparateur

ESSAIS = 7  # par carte


def mediane(valeurs):
    """La valeur du milieu, sans les essais qui n'ont rien mesuré ; None s'il n'y en a aucune."""
    connues = [v for v in valeurs if v is not None]
    return statistics.median(connues) if connues else None


class LigneCarte:
    """Les mesures d'une carte, essai après essai."""

    def __init__(self, infos):
        self.nom = infos["nom"]
        self.chemin = infos["chemin"]
        self.salles = infos["noeuds"]
        self.tunnels = infos["aretes"]
        self.essais = []  # un dictionnaire par essai terminé

    def noter(self, duel):
        fourmis, court = duel.resultats[0], duel.resultats[1]
        self.essais.append({
            "dijkstra": court.operations,
            "premiere": duel.operations_premiere_arrivee,
            "entier": fourmis.operations,
            "detour": None if fourmis.chemin is None or court.chemin is None or not court.longueur
            else (fourmis.longueur / court.longueur - 1) * 100,
            "arrivees": len(duel.trajets),
        })

    def valeur(self, cle):
        return mediane(essai[cle] for essai in self.essais)

    @property
    def rapport(self):
        """Opérations des fourmis sur tout l'essai, divisées par celles de Dijkstra."""
        if not self.essais:
            return None
        return self.valeur("entier") / max(1, self.valeur("dijkstra"))


class EtudeCartes:
    """Calcule l'étude petit à petit : avancer() à chaque image jusqu'à "fini"."""

    def __init__(self, cartes):
        # De la plus petite à la plus grande : on lit la croissance de haut en bas
        self.lignes = [LigneCarte(infos) for infos in sorted(cartes, key=lambda c: c["noeuds"])]
        self._comparateur = None  # sur la carte en cours
        self._duel = None  # l'essai en cours

    def _en_cours(self):
        """La première carte qui n'a pas tous ses essais, ou None."""
        return next((ligne for ligne in self.lignes if len(ligne.essais) < ESSAIS), None)

    @property
    def fini(self):
        return self._en_cours() is None

    @property
    def progression(self):
        faits = sum(len(ligne.essais) for ligne in self.lignes)
        if self._duel is not None:
            faits += self._duel.progression
        return min(1.0, faits / max(1, ESSAIS * len(self.lignes)))

    def avancer(self, budget=0.04):
        """Fait environ "budget" secondes de calcul."""
        ligne = self._en_cours()
        if ligne is None:
            return
        if self._duel is None:
            if self._comparateur is None:
                graph, _ = charger_json(ligne.chemin)
                self._comparateur = Comparateur(graph)
            self._comparateur.duel = None  # un nouvel essai, sur le même terrain
            self._duel = self._comparateur.preparer()
            if self._duel is None:  # carte sans nid ou sans destination
                self.lignes.remove(ligne)
                self._comparateur = None
                return
        self._duel.avancer(budget)
        if self._duel.fini:
            ligne.noter(self._duel)
            self._duel = None
            if len(ligne.essais) >= ESSAIS:
                self._comparateur = None
