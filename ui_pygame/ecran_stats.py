"""L'écran de statistiques : les fourmis et leurs phéromones face aux algorithmes.

Pour l'équipe choisie, une ligne par source de nourriture compare :
- les vrais allers des exploratrices (distance marchée, chemin retenu) ;
- la piste de phéromones actuelle ;
- le plus court chemin (Dijkstra), l'arbre couvrant minimal (Kruskal) et le
  chemin le moins encombré (Dijkstra avec l'encombrement).

En bas, un graphique montre la distance marchée aller après aller : on voit les
fourmis apprendre. "Voir sur la carte" dessine les chemins sur le terrain.
"""

import math

import pygame

from ui_pygame import couleurs as C
from ui_pygame import widgets as W
from ui_pygame.decor import couleur_equipe

# Une couleur par chemin, la même dans le tableau, le graphique et sur la carte
COULEUR_FOURMIS = C.OR
COULEUR_PISTE = (214, 140, 255)
COULEUR_COURT = (236, 236, 236)
COULEUR_KRUSKAL = (92, 172, 255)
COULEUR_ENCOMBRE = (255, 138, 60)
LEGENDE = (
    ("Dernier aller des fourmis", COULEUR_FOURMIS),
    ("Piste de phéromones", COULEUR_PISTE),
    ("Plus court (Dijkstra)", COULEUR_COURT),
    ("Arbre minimal (Kruskal)", COULEUR_KRUSKAL),
    ("Moins encombré", COULEUR_ENCOMBRE),
)

MARGE = 22
HAUTEUR_LIGNE = 40
HAUTEUR_GRAPHIQUE = 230
DERNIERS_ALLERS = 20  # l'efficacité est calculée sur ces derniers allers
# Les colonnes : (titre, sous-titre, début en part de la largeur utile)
COLONNES = (
    ("SOURCE", "reste", 0.0),
    ("ALLERS", "", 0.12),
    ("FOURMIS", "marché · chemin · meilleur", 0.19),
    ("EFFICACITÉ", f"{DERNIERS_ALLERS} derniers", 0.39),
    ("PISTE", "longueur · salles", 0.49),
    ("PLUS COURT", "longueur · salles", 0.60),
    ("KRUSKAL", "longueur · salles", 0.71),
    ("MOINS ENCOMBRÉ", "longueur · salles · encombr.", 0.82),
)


def nom_source(analyse, nourriture):
    return f"Source {analyse.nourritures.index(nourriture) + 1}"


def texte_chemin(chemin):
    if chemin is None:
        return "—"
    return f"{chemin.longueur:.0f} · {chemin.nombre_noeuds}"


class EcranStatistiques:
    """Recouvre la carte. La simulation continue de tourner derrière."""

    def __init__(self, app):
        self.app = app  # pour le graphe, les polices, les icônes et l'analyse
        self.nid = app.graph.nids[0] if app.graph.nids else None
        self.nourriture = None  # la ligne choisie
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.onglets = []  # [(rect, nid)]
        self.lignes = []  # [(rect, nourriture)]
        self.btn_fermer = W.Bouton("Fermer", app._basculer_stats)
        self.btn_carte = W.Bouton("Voir sur la carte", self._voir_sur_la_carte, icone=W.picto_lecture)
        self.btn_carte.actif = lambda: self.nourriture is not None

    def placer(self, vue):
        self.rect = vue.inflate(-36, -36)
        self.btn_fermer.placer(self.rect.right - MARGE - 120, self.rect.y + 16, 120, 34)
        self.btn_carte.placer(self.rect.right - MARGE - 320, self.rect.y + 16, 190, 34)

    def _voir_sur_la_carte(self):
        self.app.chemins_affiches = (self.nid, self.nourriture)
        self.app._basculer_stats()

    # ---------- Les événements ----------

    def evenement(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_ESCAPE, pygame.K_s):
            self.app._basculer_stats()
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for bouton in (self.btn_fermer, self.btn_carte):
                if bouton.clic(ev.pos):
                    return
            for rect, nid in self.onglets:
                if rect.collidepoint(ev.pos):
                    self.nid, self.nourriture = nid, None
                    return
            for rect, nourriture in self.lignes:
                if rect.collidepoint(ev.pos):
                    self.nourriture = nourriture
                    return

    # ---------- Le dessin ----------

    def _texte(self, ecran, texte, police, couleur, **position):
        image = self.app.polices[police].render(texte, True, couleur)
        rect = image.get_rect(**position)
        ecran.blit(image, rect)
        return rect

    def dessiner(self, ecran):
        analyse = self.app.analyse
        r = self.rect
        fond = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(fond, (*C.PANNEAU, 246), fond.get_rect(), border_radius=16)
        ecran.blit(fond, r)
        pygame.draw.rect(ecran, C.BOUTON_ACTIF, r, 2, border_radius=16)

        self._texte(ecran, "Statistiques des chemins", "titre", C.OR, topleft=(r.x + MARGE, r.y + 14))
        souris = pygame.mouse.get_pos()
        for bouton in (self.btn_fermer, self.btn_carte):
            bouton.dessiner(ecran, self.app.polices, souris)
        if analyse is None or self.nid is None:
            self._texte(ecran, "Lancez la simulation pour mesurer les trajets des fourmis.", "bouton", C.TEXTE,
                        topleft=(r.x + MARGE, r.y + 70))
            return

        y = self._dessiner_onglets(ecran, r.y + 58)
        y = self._dessiner_resume(ecran, analyse, y + 8)
        y = self._dessiner_tableau(ecran, analyse, y + 10)
        bas = pygame.Rect(r.x + MARGE, max(y + 12, r.bottom - HAUTEUR_GRAPHIQUE - MARGE), r.w - 2 * MARGE, 0)
        bas.h = r.bottom - MARGE - bas.y
        if bas.h > 90:
            self._dessiner_graphique(ecran, analyse, bas)

    def _dessiner_onglets(self, ecran, y):
        self.onglets = []
        x = self.rect.x + MARGE
        for nid in self.app.graph.nids:
            couleur = couleur_equipe(self.app.graph, nid)
            largeur = self.app.polices["gras"].size(nid.nom_equipe)[0] + 46
            rect = pygame.Rect(x, y, largeur, 34)
            choisi = nid is self.nid
            pygame.draw.rect(ecran, C.sombre(couleur, 0.45) if choisi else C.PANNEAU_CLAIR, rect, border_radius=10)
            if choisi:
                pygame.draw.rect(ecran, couleur, rect, 2, border_radius=10)
            pygame.draw.circle(ecran, couleur, (x + 17, rect.centery), 7)
            self._texte(ecran, nid.nom_equipe, "gras", C.TEXTE if choisi else C.TEXTE_DOUX, midleft=(x + 32, rect.centery))
            self.onglets.append((rect, nid))
            x += largeur + 8
        return y + 34

    def _dessiner_resume(self, ecran, analyse, y):
        reseau = analyse.reseaux.get(self.nid, set())
        longueur = sum(a.longueur for a in reseau)
        piste, cible = analyse.pistes.get(self.nid, (None, None))
        morceaux = [
            f"Réseau de phéromones : {len(reseau)} galeries, longueur {longueur:.0f}",
            f"Arbre couvrant minimal (Kruskal) : {len(analyse.arbre)} galeries, longueur {analyse.longueur_arbre:.0f}",
        ]
        if piste is not None:
            morceaux.append(f"La piste mène à la {nom_source(analyse, cible)} ({piste.longueur:.0f})")
        else:
            morceaux.append("Pas encore de piste complète")
        self._texte(ecran, "     ·     ".join(morceaux), "aide", C.TEXTE_DOUX, topleft=(self.rect.x + MARGE, y))
        return y + 18

    def _dessiner_tableau(self, ecran, analyse, y):
        r = self.rect
        utile = r.w - 2 * MARGE
        colonne = lambda i: r.x + MARGE + COLONNES[i][2] * utile
        for i, (titre, sous_titre, _) in enumerate(COLONNES):
            self._texte(ecran, titre, "section", C.TEXTE_DOUX, topleft=(colonne(i), y))
            if sous_titre:
                self._texte(ecran, sous_titre, "aide", C.TEXTE_INACTIF, topleft=(colonne(i), y + 16))
        y += 36
        pygame.draw.line(ecran, C.PANNEAU_CLAIR, (r.x + MARGE, y), (r.right - MARGE, y), 1)

        # Les sources les plus visitées d'abord
        comparaisons = sorted(analyse.comparaisons[self.nid], key=lambda c: -c.nombre_trajets)
        if self.nourriture is None and comparaisons and comparaisons[0].nombre_trajets:
            self.nourriture = comparaisons[0].nourriture
        place = r.bottom - HAUTEUR_GRAPHIQUE - MARGE - 12 - y
        nombre = max(1, min(len(comparaisons), place // HAUTEUR_LIGNE))
        self.lignes = []
        souris = pygame.mouse.get_pos()
        for c in comparaisons[:nombre]:
            ligne = pygame.Rect(r.x + 10, y + 2, r.w - 20, HAUTEUR_LIGNE - 2)
            if c.nourriture is self.nourriture:
                pygame.draw.rect(ecran, C.melanger(C.PANNEAU, C.BOUTON_ACTIF, 0.25), ligne, border_radius=8)
            elif ligne.collidepoint(souris):
                pygame.draw.rect(ecran, C.PANNEAU_CLAIR, ligne, border_radius=8)
            self.lignes.append((ligne, c.nourriture))
            milieu = ligne.centery
            pale = C.TEXTE if c.nombre_trajets else C.TEXTE_INACTIF

            self._texte(ecran, nom_source(analyse, c.nourriture), "gras", pale, midleft=(colonne(0), milieu - 1))
            self._texte(ecran, str(c.nourriture.quantite), "aide", C.TEXTE_DOUX, midleft=(colonne(0) + 88, milieu))
            self._texte(ecran, str(c.nombre_trajets), "gras", pale, midleft=(colonne(1), milieu))
            if c.nombre_trajets:
                meilleur = c.meilleur_trajet()
                texte = f"{c.moyenne('distance_marchee'):.0f} · {c.moyenne('longueur'):.0f} · {meilleur.longueur:.0f}"
                self._texte(ecran, texte, "bouton", COULEUR_FOURMIS, midleft=(colonne(2), milieu))
                efficacite = c.efficacite(DERNIERS_ALLERS)
                if efficacite is not None:
                    self._jauge(ecran, colonne(3), milieu, efficacite)
            else:
                self._texte(ecran, "pas encore d'aller", "aide", C.TEXTE_INACTIF, midleft=(colonne(2), milieu))
            self._texte(ecran, texte_chemin(c.piste), "bouton", COULEUR_PISTE, midleft=(colonne(4), milieu))
            self._texte(ecran, texte_chemin(c.plus_court), "bouton", COULEUR_COURT, midleft=(colonne(5), milieu))
            self._texte(ecran, texte_chemin(c.kruskal), "bouton", COULEUR_KRUSKAL, midleft=(colonne(6), milieu))
            texte = texte_chemin(c.moins_encombre)
            if c.moins_encombre is not None:
                texte += f" · {c.moins_encombre.encombrement() * 100:.1f} %"
            self._texte(ecran, texte, "bouton", COULEUR_ENCOMBRE, midleft=(colonne(7), milieu))
            y += HAUTEUR_LIGNE
        if len(comparaisons) > nombre:
            self._texte(ecran, f"+ {len(comparaisons) - nombre} sources jamais atteintes", "aide", C.TEXTE_INACTIF,
                        topleft=(r.x + MARGE, y + 2))
            y += 16
        return y

    def _jauge(self, ecran, x, milieu, part):
        rect = pygame.Rect(x, milieu - 6, 58, 12)
        pygame.draw.rect(ecran, C.sombre(C.BOUTON, 0.4), rect, border_radius=6)
        couleur = C.melanger((220, 80, 60), (120, 200, 90), part)
        pygame.draw.rect(ecran, couleur, (x, rect.y, max(6, rect.w * part), rect.h), border_radius=6)
        self._texte(ecran, f"{part * 100:.0f} %", "bouton", C.TEXTE, midleft=(rect.right + 6, milieu))

    def _dessiner_graphique(self, ecran, analyse, zone):
        comparaison = next((c for c in analyse.comparaisons[self.nid] if c.nourriture is self.nourriture), None)
        pygame.draw.rect(ecran, C.melanger(C.PANNEAU, (0, 0, 0), 0.3), zone, border_radius=12)
        if comparaison is None:
            self._texte(ecran, "Choisissez une source dans le tableau.", "bouton", C.TEXTE_DOUX, center=zone.center)
            return
        titre = f"{nom_source(analyse, comparaison.nourriture)} : distance marchée à chaque aller"
        self._texte(ecran, titre, "gras", C.TEXTE, topleft=(zone.x + 14, zone.y + 10))

        # La légende des lignes, en haut à droite
        x = zone.right - 14
        for texte, couleur in reversed((("aller", COULEUR_FOURMIS), ("moyenne glissante", C.clair(COULEUR_FOURMIS, 0.5)),
                                        ("plus court", COULEUR_COURT), ("Kruskal", COULEUR_KRUSKAL), ("moins encombré", COULEUR_ENCOMBRE))):
            rect = self._texte(ecran, texte, "aide", C.TEXTE_DOUX, topright=(x, zone.y + 13))
            pygame.draw.line(ecran, couleur, (rect.x - 22, rect.centery), (rect.x - 6, rect.centery), 3)
            x = rect.x - 34

        trace = pygame.Rect(zone.x + 52, zone.y + 40, zone.w - 70, zone.h - 64)
        trajets = comparaison.trajets
        references = [(ch.longueur, couleur) for ch, couleur in ((comparaison.plus_court, COULEUR_COURT),
                      (comparaison.kruskal, COULEUR_KRUSKAL), (comparaison.moins_encombre, COULEUR_ENCOMBRE)) if ch is not None]
        haut = max([t.distance_marchee for t in trajets] + [l for l, _ in references] + [1])
        haut = math.ceil(haut * 1.1 / 10) * 10
        y_de = lambda valeur: trace.bottom - valeur / haut * trace.h

        # Les graduations
        for k in range(5):
            valeur = haut * k / 4
            y = y_de(valeur)
            pygame.draw.line(ecran, C.PANNEAU_CLAIR, (trace.x, y), (trace.right, y), 1)
            self._texte(ecran, f"{valeur:.0f}", "aide", C.TEXTE_INACTIF, midright=(trace.x - 8, y))
        self._texte(ecran, "allers successifs →", "aide", C.TEXTE_INACTIF, topright=(trace.right, trace.bottom + 4))

        for longueur, couleur in references:
            y = y_de(longueur)
            for x in range(trace.x, trace.right, 14):  # en pointillés
                pygame.draw.line(ecran, couleur, (x, y), (min(x + 8, trace.right), y), 2)
        if not trajets:
            self._texte(ecran, "Aucun aller pour l'instant", "bouton", C.TEXTE_DOUX, center=trace.center)
            return

        pas = trace.w / max(1, len(trajets) - 1) if len(trajets) > 1 else 0
        x_de = lambda i: trace.x + i * pas if len(trajets) > 1 else trace.centerx
        for i, t in enumerate(trajets):
            pygame.draw.circle(ecran, C.sombre(COULEUR_FOURMIS, 0.15), (x_de(i), y_de(t.distance_marchee)), 3)
        # La moyenne glissante sur 10 allers montre la tendance
        if len(trajets) >= 2:
            points = []
            for i in range(len(trajets)):
                fenetre = trajets[max(0, i - 9): i + 1]
                points.append((x_de(i), y_de(sum(t.distance_marchee for t in fenetre) / len(fenetre))))
            pygame.draw.lines(ecran, C.clair(COULEUR_FOURMIS, 0.5), False, points, 3)


def dessiner_chemins(ecran, camera, positions, chemins):
    """Dessine sur la carte des chemins côte à côte : [(Chemin, couleur), ...]."""
    z = camera.zoom
    for rang, (chemin, couleur) in enumerate(chemins):
        if chemin is None or len(chemin.noeuds) < 2:
            continue
        decalage = (rang - (len(chemins) - 1) / 2) * 4.5 * z  # les chemins ne se cachent pas
        points = []
        for a, b in zip(chemin.noeuds, chemin.noeuds[1:]):
            (x1, y1), (x2, y2) = camera.ecran(positions[a]), camera.ecran(positions[b])
            longueur = math.dist((x1, y1), (x2, y2)) or 1
            nx, ny = -(y2 - y1) / longueur * decalage, (x2 - x1) / longueur * decalage
            points += [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny)]
        largeur = max(2, round(4 * z))
        pygame.draw.lines(ecran, C.NOIR, False, points, largeur + 3)
        pygame.draw.lines(ecran, couleur, False, points, largeur)


def dessiner_legende(ecran, polices, vue, titre):
    """La légende des chemins affichés, en haut à droite de la carte."""
    largeur, hauteur = 250, 40 + 22 * len(LEGENDE) + 22
    rect = pygame.Rect(vue.right - largeur - 16, vue.y + 16, largeur, hauteur)
    fond = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(fond, (20, 14, 10, 215), fond.get_rect(), border_radius=12)
    ecran.blit(fond, rect)
    image = polices["gras"].render(titre, True, C.OR)
    ecran.blit(image, (rect.x + 14, rect.y + 10))
    y = rect.y + 40
    for texte, couleur in LEGENDE:
        pygame.draw.line(ecran, couleur, (rect.x + 14, y + 8), (rect.x + 40, y + 8), 4)
        ecran.blit(polices["aide"].render(texte, True, C.TEXTE), (rect.x + 50, y))
        y += 22
    ecran.blit(polices["aide"].render("V : cacher les chemins", True, C.TEXTE_INACTIF), (rect.x + 14, y + 2))
