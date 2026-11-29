class Graph:
    def __init__(self):
        self.noeuds = []
        self.aretes = []
        self.nids = []
        # TODO : la liste des fourmis n'est pas encore créée (None = "rien")
        self.fourmis = None

    # Ajoute un noeud dans la liste du graphe
    def ajouter_noeud(self, noeud):
        if noeud is not None and noeud not in self.noeuds:
            self.noeuds.append(noeud)

    # Ajoute une arête dans la liste du graphe
    def ajouter_arete(self, arete):
        if arete is not None and arete not in self.aretes:
            self.aretes.append(arete)
            # TODO : ranger aussi l'arête dans la liste de son noeud de départ

    def ajouter_fourmi(self, fourmi):
        if fourmi is not None and fourmi not in self.fourmis:
            self.fourmis.append(fourmi)
