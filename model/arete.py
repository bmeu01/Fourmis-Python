"""Une arête est un tunnel entre deux noeuds."""

from model.enums import Statut
from model.pheromone import Pheromone
from model.racine import COEF_ACIDE, Racine

# Longueur à partir de laquelle la propagation sur l'arête est divisée par 2
LONGUEUR_REFERENCE = 10.0


class Arete(Racine):
    def __init__(
        self,
        depart,
        arrive,
        taux_acide=0.0,
        accessibilite="O",
        capacite_max=20,
        taux_occupation=0.0,
        statut=Statut.LIBRE,
        largeur=1.0,
        longueur=10.0,
        identifiant=None,
        double_sens=True,
    ):
        super().__init__(
            taux_acide,
            accessibilite,
            capacite_max,
            taux_occupation,
            statut,
            identifiant,
        )

        # TODO : cette condition refuse seulement deux noeuds absents.
        # Il faut refuser l'arête dès qu'un seul noeud manque.
        if depart is None and arrive is None:
            raise ValueError(
                "Les noeuds de départ et d'arrivée ne peuvent pas être None."
            )

        self.depart = depart
        self.arrive = arrive
        # False : les fourmis vont seulement du départ vers l'arrivée
        self.double_sens = double_sens
        self.largeur = largeur  # pas encore utilisé
        self.longueur = longueur  # plus elle est grande, plus la traversée est longue

        # Chaque équipe a ses propres phéromones, repérées par son nid :
        # {(nid, type de phéromone): Pheromone}
        self.pheromones = {}

    def estAccessible(self, fourmi):
        """Une fourmi morte dans le tunnel bloque le passage tant que son corps y reste."""
        if self.cadavres:
            return False
        return super().estAccessible(fourmi)

    def get_autre_noeud(self, noeud):
        """Renvoie le noeud qui est à l'autre bout de l'arête."""
        if noeud is self.depart:
            return self.arrive
        if noeud is self.arrive:
            return self.depart
        raise ValueError("Ce noeud n'appartient pas à cette arête.")

    def zone_traversee(self):
        """Renvoie la zone (le marécage) si les deux bouts y sont, sinon None."""
        zone = self.depart.zone
        if zone is not None and zone is self.arrive.zone:
            return zone
        return None

    def protege_de_l_acide(self):
        """Un tunnel à l'intérieur du marécage reste sans acide."""
        return self.zone_traversee() is not None

    # ---------- Phéromones ----------

    def ajouter_pheromone(self, equipe, type_pheromone, quantite=1.0):
        cle = (equipe, type_pheromone)
        if cle not in self.pheromones:
            self.pheromones[cle] = Pheromone(type_pheromone)
        self.pheromones[cle].ajouter(quantite)

    def quantite_pheromone(self, equipe, type_pheromone):
        pheromone = self.pheromones.get((equipe, type_pheromone))
        return pheromone.quantite if pheromone else 0.0

    def quantite_totale(self, type_pheromone):
        """Additionne les phéromones de ce type pour toutes les équipes."""
        return sum(
            p.quantite
            for p in self.pheromones.values()
            if p.type_pheromone == type_pheromone
        )

    def evaporer_pheromones(self, duree):
        for pheromone in self.pheromones.values():
            pheromone.evaporer(duree)

    def vider_pheromones(self):
        self.pheromones.clear()

    # ---------- L'acide ----------

    def _coef_acide_effectif(self, coef_acide):
        """Réduit la propagation de l'acide en fonction de la longueur de l'arête."""
        return coef_acide / (1 + self.longueur / LONGUEUR_REFERENCE)

    def augmenter_taux_acide(self, coef_acide=COEF_ACIDE):
        super().augmenter_taux_acide(self._coef_acide_effectif(coef_acide))

    def contaminer(self, coef_acide=COEF_ACIDE, equipe=None):
        super().contaminer(self._coef_acide_effectif(coef_acide), equipe)
