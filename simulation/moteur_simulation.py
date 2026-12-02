"""Fait avancer la simulation par petits pas de temps."""

from uuid import uuid4

from model.arete import Arete
from model.enums import GameState, TypeFourmi
from model.fourmis import Fourmis
from model.nourriture import Nourriture

SECONDES_PAR_LONGUEUR = 0.2  # temps de marche pour une unité de longueur
DELAI_ENTRE_DEPARTS = 0.2  # secondes entre les départs de deux fourmis d'un nid
SECONDES_ENTRE_PROPAGATIONS = 5.0  # l'acide se propage une fois par intervalle


class MoteurSimulation:
    """Gère le temps : naissance, déplacements et évaporation.

    Le moteur ne dessine rien. L'interface lit le graphe puis l'affiche.
    """

    def __init__(self, graph, state, fourmis_par_nid=5):
        self.graph = graph
        self.state = state
        self.fourmis_par_nid = fourmis_par_nid
        self.stocks = {}  # {nourriture: quantité au lancement}
        self.acide_initial = {}  # {noeud ou arête: taux d'acide au lancement}
        self.temps_depuis_propagation = 0.0

    def start_sim(self):
        """Mémorise la nourriture disponible puis crée les fourmis de chaque nid."""
        self.state = GameState.SIMULATION
        self.acide_initial = {
            lieu: lieu.taux_acide for lieu in self.graph.noeuds + self.graph.aretes
        }
        self.stocks = {
            n: n.quantite for n in self.graph.noeuds if isinstance(n, Nourriture)
        }
        # TODO : donner à chaque fourmi la couleur de son équipe
        for nid in self.graph.nids:
            self.spawn_ants(nid)

    def spawn_ants(self, nid):
        """Crée les fourmis dans leur nid."""
        for numero in range(self.fourmis_par_nid):
            fourmi = Fourmis(TypeFourmi.EXPLORATRICE, uuid4(), nid)
            # Chaque fourmi part un peu après la précédente pour rester visible
            fourmi.attente = numero * DELAI_ENTRE_DEPARTS
            self.graph.ajouter_fourmi(fourmi)

    def tick(self, duree):
        """Avance la simulation de "duree" secondes.

        L'interface appelle cette méthode en boucle. Une boucle "while True"
        placée ici bloquerait la fenêtre.
        """
        # TODO : multiplier "duree" par le réglage d'un curseur de vitesse
        for arete in self.graph.aretes:
            arete.evaporer_pheromones(duree)

        # L'acide avance par étapes régulières, pas à chaque image
        self.temps_depuis_propagation += duree
        while self.temps_depuis_propagation >= SECONDES_ENTRE_PROPAGATIONS:
            self.temps_depuis_propagation -= SECONDES_ENTRE_PROPAGATIONS
            self.graph.propagationAcideNoeud()
            self.graph.propagationAcideArete()

        for fourmi in self.graph.fourmis:
            self._avancer(fourmi, duree)

    def _avancer(self, fourmi, duree):
        if not fourmi.est_vivante:
            return

        if fourmi.attente > 0:
            fourmi.attente -= duree
            return

        # Sur une arête, la fourmi doit finir la traversée avant d'en sortir
        if isinstance(fourmi.position, Arete):
            temps_traversee = fourmi.position.longueur * SECONDES_PAR_LONGUEUR
            fourmi.progression = min(1.0, fourmi.progression + duree / temps_traversee)
            if fourmi.progression < 1.0:
                return

        ancienne_position = fourmi.position
        fourmi.changerPosition()
        if fourmi.position is not ancienne_position:
            fourmi.progression = 0.0  # la fourmi commence au début de sa position

    def stop_sim(self):
        """Retire les fourmis et remet le graphe comme avant le lancement."""
        self.state = GameState.CONSTRUCTION
        self.graph.fourmis.clear()

        for arete in self.graph.aretes:
            arete.vider_pheromones()
        for lieu, taux in self.acide_initial.items():
            lieu.taux_acide = taux  # l'acide revient comme avant le lancement
        for nourriture, quantite in self.stocks.items():
            nourriture.quantite = quantite
