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
        self.capteur_acide = capteur_acide
        self.type_salle = type_salle
        # On n'écrit pas "aretes=[]" entre les parenthèses ci-dessus :
        # en Python, tous les noeuds partageraient alors la même liste.
        self.aretes = aretes if aretes is not None else []
