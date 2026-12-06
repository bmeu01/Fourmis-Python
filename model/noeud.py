"""Un noeud est une salle de la fourmilière."""

from model.enums import Statut, TypeSalle
from model.racine import Racine


class Noeud(Racine):
    def __init__(
        self,
        type_salle=TypeSalle.VIDE,
        capteur_acide=False,
        taux_acide=0.0,
        accessibilite="O",
        capacite_max=50,
        taux_occupation=0.0,
        statut=Statut.LIBRE,
        aretes=None,
        identifiant=None,
    ):
        super().__init__(
            taux_acide,
            accessibilite,
            capacite_max,
            taux_occupation,
            statut,
            identifiant,
        )
        self.type_salle = type_salle
        self.capteur_acide = capteur_acide  # pas encore utilisé

        # Les arêtes qui permettent de quitter ce noeud.
        # La valeur par défaut est None et non [] : avec [], tous les noeuds
        # partageraient la même liste.
        self.aretes = aretes if aretes is not None else []
        # La zone spéciale (par exemple un Marecage) qui contient ce noeud, ou None
        self.zone = None

    def protege_de_l_acide(self):
        """Pas d'acide dans le marécage : l'eau le dilue."""
        return self.zone is not None

    def estAccessible(self, fourmi):
        """En plus des règles de Racine, la zone du noeud doit avoir de la place."""
        if not super().estAccessible(fourmi):
            return False
        return self.zone is None or self.zone.peut_entrer(fourmi)
