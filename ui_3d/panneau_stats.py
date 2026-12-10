"""Les statistiques dans la fenêtre 3D : la même comparaison que l'onglet 2D.

Le panneau est en bas à droite. Les trois chemins sont dessinés sur le diorama.
Fermé, il laisse un bouton "Stats (S)" à sa place.
"""

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectButton import DirectButton
from direct.gui.DirectFrame import DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import LineSegs, Point2, Point3, TextNode

from simulation.duel import nom_salle
from ui_3d import brume as B
from ui_3d import maillages as M
from ui_pygame.onglet_duel import COULEURS, lignes_tableau

ECHELLE = 0.8
LARGEUR, HAUTEUR = 1.34, 0.9
BAS = 0.13  # au-dessus de la ligne d'aide
TEXTE = 0.036
DOUX = (0.75, 0.68, 0.57, 1)
CLAIR = (1, 0.96, 0.88, 1)
# Les critères du tableau 2D montrés en 3D, avec un nom plus court
CRITERES = {"Longueur du chemin": "Longueur", "Tunnels sur le chemin": "Tunnels",
            "Occupation du chemin": "Occupation", "Temps de calcul mesuré": "Temps",
            "Complexité": "Complexité", "Opérations": "Opérations"}
FOND_BOUTON = ((0.24, 0.16, 0.09, 0.96), (0.5, 0.34, 0.12, 1), (0.38, 0.26, 0.12, 1), (0.2, 0.15, 0.1, 0.6))


def bouton(parent, texte, x, z, action, largeur=None, taille=0.04):
    """Un bouton plat. Sans "largeur", il s'ajuste à son texte."""
    options = dict(parent=parent, text=texte, text_scale=taille, text_fg=CLAIR, pos=(x, 0, z),
                   relief=DGG.FLAT, frameColor=FOND_BOUTON, command=action, pressEffect=False)
    if largeur is None:
        options["pad"] = (0.025, 0.018)
    else:
        options["frameSize"] = (-largeur / 2, largeur / 2, -taille * 0.7, taille * 1.35)
    return DirectButton(**options)


class PanneauStats:
    def __init__(self, vue):
        self.vue = vue
        base = vue.base
        self.ouvert = False
        self.chemins = None  # les tracés 3D
        self.dessines = None  # ce qu'ils montrent, pour ne les refaire que s'ils changent
        self.point_cible = None  # la destination dans le diorama, pour écrire son nom
        self.support_cible = base.aspect2d.attachNewNode("destination")
        self.nom_cible = OnscreenText(text="", parent=self.support_cible, pos=(0, 0), scale=0.048,
                                      fg=(1, 0.84, 0, 1), bg=(0.08, 0.055, 0.04, 0.85), mayChange=True)
        self.support_cible.hide()

        self.btn_ouvrir = bouton(base.a2dBottomRight, "Stats (S)", -0.16, 0.16, self.basculer)
        self.btn_ouvrir.setBin("gui-popup", 1)

        self.racine = base.a2dBottomRight.attachNewNode("stats")
        self.racine.setBin("gui-popup", 1)
        self.racine.setScale(ECHELLE)
        gauche, haut = -LARGEUR - 0.04, BAS + HAUTEUR
        # state=NORMAL : le panneau arrête la souris, glisser dessus ne tourne pas la caméra
        self.fond = DirectFrame(parent=self.racine, frameSize=(gauche, -0.04, BAS, haut),
                                frameColor=(0.08, 0.055, 0.04, 0.9), state=DGG.NORMAL)

        def texte(x, z, couleur=CLAIR, taille=TEXTE, **options):
            return OnscreenText(text="", parent=self.racine, pos=(x, z), scale=taille, fg=couleur,
                                align=TextNode.ALeft, mayChange=True, **options)

        self.titre = texte(gauche + 0.04, haut - 0.075, (1, 0.84, 0, 1), 0.048)
        self.titre.setText("Fourmis contre Dijkstra")
        comparateur = lambda: self.vue.app.comparateur
        z = haut - 0.17
        self.btn_depart = bouton(self.racine, "", gauche + 0.24, z, lambda: comparateur().equipe_suivante(), 0.4, 0.034)
        self.btn_cible = bouton(self.racine, "", gauche + 0.69, z, lambda: comparateur().nourriture_suivante(), 0.46, 0.034)
        self.btn_hasard = bouton(self.racine, "Au hasard (loin)", gauche + 1.13, z,
                                 lambda: comparateur().au_hasard(), 0.38, 0.034)
        self.btn_fermer = bouton(self.racine, "Fermer (S)", -0.16, haut - 0.07, self.basculer, 0.21, 0.03)

        z = haut - 0.27
        self.entetes = []
        for i, (nom, couleur) in enumerate(zip(("Fourmis", "Plus court", "Moins encombré"), COULEURS)):
            entete = texte(gauche + 0.34 + i * 0.32, z, (*(c / 255 for c in couleur), 1))
            entete.setText(nom)
            self.entetes.append(entete)
        z -= 0.06
        self.criteres = texte(gauche + 0.04, z, DOUX)
        self.colonnes = [texte(gauche + 0.34 + i * 0.32, z) for i in range(3)]
        self.etat = texte(gauche + 0.04, z - 0.36, DOUX, 0.031)
        self.conclusion = texte(gauche + 0.04, z - 0.42, CLAIR, 0.034, wordwrap=(LARGEUR - 0.08) / 0.034)
        self.widgets = [self.btn_ouvrir, self.btn_depart, self.btn_cible, self.btn_hasard, self.btn_fermer, self.fond]
        self.textes = [self.titre, self.criteres, self.etat, self.conclusion, *self.entetes, *self.colonnes]
        self.racine.hide()

    def basculer(self):
        self.ouvert = not self.ouvert
        if self.ouvert:
            self.racine.show()
            self.btn_ouvrir.hide()
            self.mettre_a_jour()
        else:
            self.racine.hide()
            self.btn_ouvrir.show()
            self.effacer_chemins()

    def detruire(self):
        self.effacer_chemins()
        for element in (*self.widgets, *self.textes, self.nom_cible):
            element.destroy()
        self.support_cible.removeNode()
        self.racine.removeNode()

    def _ecrire(self, texte, valeur):
        if texte.getText() != valeur:  # refaire un texte coûte cher : seulement s'il a changé
            texte.setText(valeur)

    def mettre_a_jour(self):
        if not self.ouvert:
            return
        app = self.vue.app
        duel = app.comparateur.preparer()
        if duel is None:
            self._ecrire(self.conclusion, "Il faut un nid et au moins une autre salle reliée.")
            self.effacer_chemins()
            return
        for element, valeur in ((self.btn_depart, f"Nid : {duel.nid.nom_equipe}"),
                                (self.btn_cible, f"Vers : {nom_salle(app.graph, duel.cible)}")):
            if element["text"] != valeur:
                element["text"] = valeur
        lignes = [(CRITERES[critere], textes) for critere, textes, _ in lignes_tableau(duel) if critere in CRITERES]
        self._ecrire(self.criteres, "\n".join(critere for critere, _ in lignes))
        for i, colonne in enumerate(self.colonnes):
            # La police de Panda3D n'a pas le signe "×"
            self._ecrire(colonne, "\n".join(textes[i] for _, textes in lignes).replace("×", "x"))
        etat = "essai terminé" if duel.fini else f"les fourmis cherchent... {duel.progression * 100:.0f} %"
        self._ecrire(self.etat, f"{etat} ({len(duel.trajets)} arrivées)    "
                                f"N = {len(app.graph.noeuds)} salles, A = {len(app.graph.aretes)} tunnels")
        self._ecrire(self.conclusion, " ".join(duel.conclusion()))
        self._tracer(duel)

    # ---------- Les chemins sur le diorama ----------

    def effacer_chemins(self):
        if self.chemins is not None:
            self.chemins.removeNode()
            self.chemins = None
        self.dessines = None
        self.point_cible = None
        self.support_cible.hide()

    def _tracer(self, duel):
        d = self.vue.diorama
        voulus = (d, duel.cible, tuple(None if r.chemin is None else tuple(r.chemin.noeuds) for r in duel.resultats))
        if voulus == self.dessines and self.chemins is not None and not self.chemins.isEmpty():
            return
        self.effacer_chemins()
        self.dessines = voulus
        self.chemins = self.vue.monde.attachNewNode("chemins")
        for rang, (resultat, couleur) in enumerate(zip(duel.resultats, COULEURS)):
            if resultat.chemin is None:
                continue
            trait = LineSegs()
            trait.setThickness(4)
            trait.setColor(*M.lineaire(couleur), 1)
            premier = True
            for a, arete in zip(resultat.chemin.noeuds, resultat.chemin.aretes):
                tunnel = d.tunnel_de.get(arete)
                if tunnel is None or tunnel.chemin is None:
                    continue
                chemin = tunnel.chemin if tunnel.depart is d.salle_de.get(a) else tunnel.chemin[::-1]
                points, _, normales, _ = B.le_long(chemin, 0.03)
                if len(points) == 0:
                    continue
                points = points + normales * (rang - 1) * 0.028  # côte à côte
                hauteurs = d.relief.hauteur(points[:, 0], points[:, 1]) + self.vue._bosses(points) + 0.05
                for (x, y), z in zip(points, hauteurs):
                    (trait.moveTo if premier else trait.drawTo)(float(x), float(y), float(z))
                    premier = False
            noeud = self.chemins.attachNewNode(trait.create())
            noeud.setShaderOff(1)
            noeud.setLightOff(1)
        salle = d.salle_de[duel.cible]
        self.point_cible = Point3(salle.x, salle.y, d.hauteur(salle.x, salle.y) + 0.3)
        self.nom_cible.setText(f"Destination : {nom_salle(self.vue.app.graph, duel.cible)}")
        self.chemins.setDepthTest(False)  # visibles par-dessus le décor
        self.chemins.setDepthWrite(False)
        self.chemins.setBin("fixed", 30)

    def placer_nom(self):
        """Le nom de la destination, dessiné à plat par-dessus l'image, au-dessus d'elle."""
        if self.point_cible is None:
            return
        base = self.vue.base
        p = base.cam.getRelativePoint(self.vue.monde, self.point_cible)
        ecran = Point2()
        if p.y > 0 and base.camLens.project(p, ecran):
            self.support_cible.setPos(ecran.x * base.getAspectRatio(), 0, ecran.y)
            self.support_cible.show()
        else:
            self.support_cible.hide()
