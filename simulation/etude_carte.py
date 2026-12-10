"""La comparaison de duel.py répétée plusieurs fois sur la carte ouverte.

Les fourmis marchent en partie au hasard : un seul essai ne suffit pas. On garde
les valeurs médianes, pour le nid et la destination choisis.
"""

import statistics

from simulation.duel import FOURMIS_D_ESSAI, Duel, forme_carte

ESSAIS = 7


def mediane(valeurs):
    """La valeur du milieu, sans les essais qui n'ont rien mesuré ; None s'il n'y en a aucune."""
    connues = [v for v in valeurs if v is not None]
    return statistics.median(connues) if connues else None


class EtudeCarte:
    """Calcule les essais petit à petit : avancer() à chaque image jusqu'à "fini"."""

    def __init__(self, graph, nid, cible):
        self.graph = graph
        self.nid = nid
        self.cible = cible
        self.forme = forme_carte(graph)
        self.essais = []  # un dictionnaire par essai terminé
        self._duel = None  # l'essai en cours

    def correspond(self, duel):
        """Faux si on a changé de nid ou de destination, ou modifié la carte."""
        return duel.nid is self.nid and duel.cible is self.cible and forme_carte(self.graph) == self.forme

    @property
    def fini(self):
        return len(self.essais) >= ESSAIS

    @property
    def progression(self):
        en_cours = 0.0 if self._duel is None else self._duel.progression
        return min(1.0, (len(self.essais) + en_cours) / ESSAIS)

    def avancer(self, budget=0.04):
        """Fait environ "budget" secondes de calcul."""
        if self.fini:
            return
        if self._duel is None:
            self._duel = Duel(self.graph, self.nid, self.cible, FOURMIS_D_ESSAI)
        self._duel.avancer(budget)
        if self._duel.fini:
            self._noter(self._duel)
            self._duel = None

    def _noter(self, duel):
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
