"""L'onglet "Comparaison" des statistiques : fourmis contre Dijkstra.

En haut, on choisit la destination. Au milieu, un tableau compare les trois
méthodes. En bas, une petite carte montre les trois chemins, avec l'explication.
"""

import pygame

from model.nourriture import Nourriture
from simulation.duel import nom_salle
from ui_pygame import couleurs as C
from ui_pygame import widgets as W
from ui_pygame.decor import bornes, couleur_equipe
from ui_pygame.accueil import couper_lignes

# Une couleur par méthode, la même dans le tableau, la mini-carte et la grande carte
COULEURS = (C.OR, (236, 236, 236), (255, 138, 60))
MEILLEUR = (120, 205, 95)
HAUTEUR_LIGNE = 28
LARGEUR_CRITERES = 210


def duree_calcul(secondes):
    if secondes is None:
        return "—"
    if secondes >= 1:
        return f"{secondes:.1f} s".replace(".", ",")
    return f"{secondes * 1000:.{2 if secondes < 0.01 else 0}f} ms".replace(".", ",")


def entier(valeur):
    return f"{valeur:,}".replace(",", " ")


def lignes_tableau(duel):
    """[(critère, [3 textes], [3 valeurs à comparer ou None])] : plus petit est meilleur."""
    resultats = duel.resultats

    def ligne(critere, lire, ecrire):
        valeurs = [lire(r) for r in resultats]
        return critere, ["—" if v is None else ecrire(v) for v in valeurs], valeurs

    trouve = [r.chemin is not None for r in resultats]
    return [
        ligne("Longueur du chemin", lambda r: r.longueur, lambda v: f"{v:.0f}"),
        ligne("Tunnels sur le chemin", lambda r: r.etapes, str),
        ligne("Occupation du chemin", lambda r: r.occupation, lambda v: f"{v * 100:.0f} %"),
        ligne("Temps de calcul mesuré", lambda r: r.temps_calcul, duree_calcul),
        ("Complexité", ["O(T × d)", "O((N + A) log N)", "O((N + A) log N)"], [None] * 3),
        ("Avec les chiffres", [r.calcul or "—" for r in resultats], [None] * 3),
        ligne("Opérations", lambda r: r.operations if trouve[resultats.index(r)] else None, entier),
        ("Plus court chemin garanti", ["non", "oui", "non : évite la foule"], [None] * 3),
    ]


def dessiner_trois_chemins(ecran, camera, positions, duel):
    """Les trois chemins côte à côte, sur la grande carte ou la mini-carte."""
    from ui_pygame.ecran_stats import dessiner_chemins

    dessiner_chemins(ecran, camera, positions, [(r.chemin, c) for r, c in zip(duel.resultats, COULEURS)])


class _MiniCamera:
    """Comme la caméra de la carte, mais pour tenir dans un petit rectangle."""

    def __init__(self, zone, positions):
        x0, y0, x1, y1 = bornes(positions)
        self.zoom = min(zone.w / max(1, x1 - x0), zone.h / max(1, y1 - y0))
        self.dx = zone.centerx - (x0 + x1) / 2 * self.zoom
        self.dy = zone.centery - (y0 + y1) / 2 * self.zoom

    def ecran(self, p):
        return self.dx + p[0] * self.zoom, self.dy + p[1] * self.zoom


class OngletDuel:
    def __init__(self, stats):
        self.stats = stats  # l'écran de statistiques, pour écrire les textes
        self.app = stats.app
        self.choix = []  # [(rect, action)] : les boutons de destination et d'équipe
        self.btn_hasard = W.Bouton("Salle lointaine au hasard", self.app.comparateur.au_hasard)

    def evenement(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if self.btn_hasard.clic(ev.pos):
                return
            for rect, action in self.choix:
                if rect.collidepoint(ev.pos):
                    action()
                    return
        elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_UP, pygame.K_DOWN):
            self.app.comparateur.nourriture_suivante()

    def _pastille(self, ecran, x, y, texte, choisie, couleur, action):
        largeur = self.app.polices["gras"].size(texte)[0] + 26
        rect = pygame.Rect(x, y, largeur, 30)
        pygame.draw.rect(ecran, C.sombre(couleur, 0.5) if choisie else C.PANNEAU_CLAIR, rect, border_radius=9)
        if choisie or rect.collidepoint(pygame.mouse.get_pos()):
            pygame.draw.rect(ecran, couleur, rect, 2, border_radius=9)
        self.stats._texte(ecran, texte, "gras", C.TEXTE if choisie else C.TEXTE_DOUX, center=rect.center)
        self.choix.append((rect, action))
        return rect.right + 8

    def dessiner(self, ecran, zone):
        comparateur = self.app.comparateur
        duel = comparateur.preparer()
        self.choix = []
        if duel is None:
            self.stats._texte(ecran, "Il faut un nid et au moins une autre salle reliée.", "bouton", C.TEXTE,
                              topleft=zone.topleft)
            return
        y = self._dessiner_choix(ecran, duel, zone)
        y = self._dessiner_tableau(ecran, duel, zone, y)
        bas = pygame.Rect(zone.x, y + 8, zone.w, zone.bottom - y - 8)
        if bas.h <= 90:  # petit écran : au moins la conclusion
            for i, phrase in enumerate(duel.conclusion()[:max(0, bas.h // 19)]):
                self.stats._texte(ecran, phrase, "gras", C.TEXTE, topleft=(bas.x, bas.y + i * 19))
        else:
            carte = pygame.Rect(bas.x, bas.y, int(bas.w * 0.52), bas.h)
            self._dessiner_mini_carte(ecran, duel, carte)
            self._dessiner_explications(ecran, duel, pygame.Rect(carte.right + 18, bas.y,
                                                                 bas.right - carte.right - 18, bas.h))

    def _dessiner_choix(self, ecran, duel, zone, mini_carte=True):
        """L'équipe, puis la destination. Renvoie le bas de la partie."""
        graph, comparateur = self.app.graph, self.app.comparateur
        etiquette, y = 110, zone.y
        self.stats._texte(ecran, "DÉPART", "section", C.TEXTE_DOUX, midleft=(zone.x, y + 15))
        x = zone.x + etiquette
        for nid in graph.nids:
            x = self._pastille(ecran, x, y, f"nid {nid.nom_equipe}", nid is duel.nid, couleur_equipe(graph, nid),
                               lambda n=nid: setattr(comparateur, "nid", n))
        y += 38
        nourritures = comparateur.nourritures()
        courts = len(nourritures) > 6  # beaucoup de nourritures : seulement leur numéro
        self.stats._texte(ecran, "NOURRITURE N°" if courts else "DESTINATION", "section", C.TEXTE_DOUX,
                          midleft=(zone.x, y + 15))
        x = zone.x + etiquette
        cibles = nourritures if duel.cible in nourritures else nourritures + [duel.cible]
        for cible in cibles:
            texte = nom_salle(graph, cible)
            if courts:
                texte = texte.removeprefix("Nourriture ")
            if x + self.app.polices["gras"].size(texte)[0] + 26 > zone.right:
                x, y = zone.x + etiquette, y + 36
            x = self._pastille(ecran, x, y, texte, cible is duel.cible, C.OR,
                               lambda c=cible: setattr(comparateur, "cible", c))
        if x + 220 > zone.right:
            x, y = zone.x + etiquette, y + 36
        self.btn_hasard.placer(x, y, 220, 30)
        self.btn_hasard.dessiner(ecran, self.app.polices, pygame.mouse.get_pos())
        y += 38
        sorte = "une salle qui contient des graines" if isinstance(duel.cible, Nourriture) else "une salle ordinaire"
        distance = "aucun chemin" if duel.distance_tunnels is None else f"au moins {duel.distance_tunnels} tunnel(s)"
        suite = " Elle est entourée en or sur la mini-carte." if mini_carte else ""
        self.stats._texte(ecran, f"{nom_salle(graph, duel.cible)} est {sorte}, à {distance} du nid.{suite}",
                          "aide", C.TEXTE_DOUX, topleft=(zone.x, y))
        return y + 22

    def _dessiner_tableau(self, ecran, duel, zone, y):
        colonne = (zone.w - LARGEUR_CRITERES) // 3
        x_de = [zone.x + LARGEUR_CRITERES + i * colonne for i in range(3)]
        for x, resultat, couleur in zip(x_de, duel.resultats, COULEURS):
            rect = pygame.Rect(x, y, colonne - 8, 32)
            pygame.draw.rect(ecran, C.PANNEAU_CLAIR, rect, border_radius=9)
            pygame.draw.rect(ecran, couleur, (rect.x + 8, rect.centery - 3, 16, 6), border_radius=3)
            self.stats._texte(ecran, resultat.nom, "gras", couleur, midleft=(rect.x + 30, rect.centery))
        y += 38
        for rang, (critere, textes, valeurs) in enumerate(lignes_tableau(duel)):
            if rang % 2 == 0:
                pygame.draw.rect(ecran, C.melanger(C.PANNEAU, (0, 0, 0), 0.25),
                                 (zone.x, y, zone.w - 8, HAUTEUR_LIGNE), border_radius=7)
            milieu = y + HAUTEUR_LIGNE // 2
            self.stats._texte(ecran, critere, "bouton", C.TEXTE_DOUX, midleft=(zone.x + 10, milieu))
            connues = [v for v in valeurs if v is not None]
            # Deux valeurs qui s'écrivent pareil gagnent ensemble (4,9 % et 5,2 % : "5 %")
            meilleur = textes[valeurs.index(min(connues))] if len(connues) == 3 else None
            for x, texte in zip(x_de, textes):
                gagne = texte == meilleur and len(set(textes)) > 1
                self.stats._texte(ecran, texte, "gras", MEILLEUR if gagne else C.TEXTE, midleft=(x + 30, milieu))
            y += HAUTEUR_LIGNE
        # Où en sont les fourmis
        barre = pygame.Rect(x_de[0], y + 5, colonne - 8, 8)
        pygame.draw.rect(ecran, C.PANNEAU_CLAIR, barre, border_radius=4)
        pygame.draw.rect(ecran, COULEURS[0], (barre.x, barre.y, barre.w * duel.progression, barre.h), border_radius=4)
        etat = "essai terminé" if duel.fini else f"les fourmis cherchent... {duel.progression * 100:.0f} %"
        self.stats._texte(ecran, f"{etat}  ({len(duel.trajets)} arrivées)", "aide", C.TEXTE_DOUX,
                          topleft=(barre.x, barre.bottom + 4))
        self.stats._texte(ecran, "En vert : le meilleur des trois.", "aide", MEILLEUR, topleft=(zone.x + 10, y + 6))
        return y + 34

    def _dessiner_mini_carte(self, ecran, duel, zone):
        graph, positions = self.app.graph, self.app.positions
        pygame.draw.rect(ecran, C.melanger(C.PANNEAU, (0, 0, 0), 0.35), zone, border_radius=12)
        camera = _MiniCamera(zone.inflate(-50, -44), positions)
        for arete in graph.aretes:
            pygame.draw.line(ecran, C.FOND_GALERIE, camera.ecran(positions[arete.depart]),
                             camera.ecran(positions[arete.arrive]), 3)
        for noeud in graph.noeuds:
            nourriture = isinstance(noeud, Nourriture)
            pygame.draw.circle(ecran, C.GRAINE if nourriture else C.FOND_SALLE_CENTRE,
                               camera.ecran(positions[noeud]), 5 if nourriture else 3)
        precedent = ecran.get_clip()
        ecran.set_clip(zone)
        dessiner_trois_chemins(ecran, camera, positions, duel)
        ecran.set_clip(precedent)
        couleur = couleur_equipe(graph, duel.nid)
        depart = camera.ecran(positions[duel.nid])
        pygame.draw.circle(ecran, C.NOIR, depart, 10)
        pygame.draw.circle(ecran, couleur, depart, 8)
        pygame.draw.circle(ecran, C.OR, camera.ecran(positions[duel.cible]), 11, 3)
        # Les noms : le départ, la destination et les autres nourritures
        noms = {duel.nid: ("départ", C.TEXTE)}
        nourritures = self.app.comparateur.nourritures()
        for noeud in nourritures if len(nourritures) <= 6 else []:  # sinon la mini-carte déborde de noms
            noms[noeud] = (nom_salle(graph, noeud), C.TEXTE_DOUX)
        noms[duel.cible] = (nom_salle(graph, duel.cible), C.OR)
        for noeud, (texte, teinte) in noms.items():
            x, y = camera.ecran(positions[noeud])
            image = self.app.polices["aide"].render(texte, True, teinte)
            rect = image.get_rect(midbottom=(x, y - 9)).clamp(zone)
            pygame.draw.rect(ecran, (15, 10, 7), rect.inflate(6, 0), border_radius=4)
            ecran.blit(image, rect)

    def _dessiner_explications(self, ecran, duel, zone):
        graph = self.app.graph
        morceaux = [(duel.conclusion(), "gras", C.TEXTE)]
        detail = []
        if duel.operations_premiere_arrivee is not None:
            fourmis = duel.resultats[0]
            detail.append(f"Jusqu'à la première arrivée : {entier(duel.operations_premiere_arrivee)} opérations "
                          f"({duel.premiere_arrivee:.0f} s simulées). Sur tout l'essai, environ "
                          f"{entier(round(fourmis.operations / duel.nombre_fourmis))} par fourmi.")
        morceaux.append((detail + [
            f"N = {len(graph.noeuds)} salles, A = {len(graph.aretes)} tunnels, T = pas de toutes les fourmis, "
            "d = tunnels regardés à chaque pas.",
            "Dijkstra connaît toute la carte. Les fourmis ne voient que leur salle et ne savent pas quand "
            "s'arrêter. La complexité donne un ordre de grandeur, pas un compte exact.",
            f"Essai : {duel.nombre_fourmis} exploratrices sur une copie du terrain, sans acide ni faim. "
            "Leur chemin est le plus pris lors des dernières arrivées, boucles effacées.",
        ], "bouton", C.TEXTE_DOUX))
        y = zone.y + 4
        for phrases, police, couleur in morceaux:
            for phrase in phrases:
                for ligne in couper_lignes(phrase, self.app.polices[police], zone.w):
                    if y + 18 > zone.bottom:
                        return
                    self.stats._texte(ecran, ligne, police, couleur, topleft=(zone.x, y))
                    y += 19
                y += 4
            y += 4
