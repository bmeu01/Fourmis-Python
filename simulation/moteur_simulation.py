from uuid import uuid4

from model.arete import Arete
from model.enums import GameState, TypeFourmi
from model.fourmis import Fourmis
from model.nourriture import Nourriture


DELAI_ENTRE_DEPARTS = 0.2  # secondes entre deux fourmis qui quittent le même nid


class MoteurSimulation:
    """Déplacements, phéromones, logique par tick."""

    def __init__(self, graph, state, fourmis_par_nid=5):
        self.graph = graph
        self.state = state
        self.fourmis_par_nid = fourmis_par_nid
        self.stocks = {}  # {nourriture: quantité au lancement}
        self.vitesse = 0.2  # temps en seconde que met une fourmis à traverser une unité (un tick) de longueur

    def start_sim(self):
        self.state = GameState.SIMULATION
        self.stocks = {
            n: n.quantite for n in self.graph.noeuds if isinstance(n, Nourriture)
        }
        # Faire apparaître les fourmis dans leur nid
        # Leur donner la bonne équipe / couleur
        # Les faire bouger et explorer (chance de dévier ou de rester sur le chemin)
        for nid in self.graph.nids:
            self.spawn_ants(nid)

    def start_sim_json(self, fichier_json):
        # charger toutes les neuds et attributs sauf aretes
        # charger toutes les aretes et les mettre dans les relier aux neuds
        return 0

    # Fait apparaître les fourmis à la position du nid
    def spawn_ants(self, nid):
        for numero in range(self.fourmis_par_nid):
            fourmi = Fourmis(TypeFourmi.EXPLORATRICE, uuid4(), nid)
            # Les départs sont échelonnés pour que les fourmis ne se superposent pas
            fourmi.attente = numero * DELAI_ENTRE_DEPARTS
            self.graph.ajouter_fourmi(fourmi)

    def modifierVitesseSimulation(self):
        coeficient_vitesse = 1  # input via slider de la vitesse de simulation
        vitesse = self.vitesse * coeficient_vitesse
        return vitesse

    # Fait avancer la simulation de "duree" secondes. L'interface l'appelle en
    # boucle : une boucle "while True" ici bloquerait la fenêtre.
    def tick(self, duree):
        for arete in self.graph.aretes:
            for pheromone in arete.pheromones.values():
                pheromone.evaporer(duree)

        for fourmi in self.graph.fourmis:
            if not fourmi.est_vivante:
                continue

            if fourmi.attente > 0:
                fourmi.attente -= duree
                continue

            # Sur une arête, la fourmi avance avant de pouvoir changer de position
            if isinstance(fourmi.position, Arete):
                temps_traversee = fourmi.position.longueur * self.modifierVitesseSimulation()
                fourmi.progression = min(1.0, fourmi.progression + duree / temps_traversee)
                if fourmi.progression < 1.0:
                    continue

            ancienne_position = fourmi.position
            fourmi.changerPosition()
            if fourmi.position is not ancienne_position:
                fourmi.progression = 0.0

    def stop_sim(self):
        self.state = GameState.CONSTRUCTION
        self.graph.fourmis.clear()
        # Tout revient comme avant le lancement
        for arete in self.graph.aretes:
            for pheromone in arete.pheromones.values():
                pheromone.vider()
        for nourriture, quantite in self.stocks.items():
            nourriture.quantite = quantite
