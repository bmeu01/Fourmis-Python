"""Le diorama du rendu Blender, refait en temps réel dans Panda3D.

Le relief vient directement de rendu_3d/geometrie.py (le même code que dans Blender) :
salles un peu creusées, chemins qui serpentent avec un bourrelet de sable, cuvette
du marécage. Le décor reprend les formes et les couleurs de rendu_3d/decor.py et
rendu_3d/materiaux.py : sable orangé tacheté, socle en bois verni, rochers couverts
de mousse, champignons crème mouchetés de rose et bouquets corail, touffes d'herbe,
racines vernies en arche au-dessus des chemins.

Tout est en mètres, comme dans Blender (1 pixel de la carte = 1 cm), dans le noeud
« monde ». La vue 3D le grandit 10 fois pour retomber sur ses unités (0,1 par pixel).
"""

import math

import numpy as np
from panda3d.core import TransparencyAttrib

from model.nid import Nid
from model.nourriture import Nourriture
from rendu_3d import geometrie as G
from ui_3d import maillages as M
from ui_pygame import couleurs as C
from ui_pygame.decor import couleur_equipe

# Les couleurs de rendu_3d/materiaux.py et decor.py (linéaires, comme dans Blender)
SABLE = ((0.36, (0.48, 0.11, 0.045)), (0.5, (0.72, 0.25, 0.12)), (0.64, (0.86, 0.41, 0.23)))
SABLE_CHEMIN = (0.4, 0.11, 0.045)
SABLE_REBORD = (0.9, 0.52, 0.32)
SABLE_MOUILLE = (0.16, 0.09, 0.05)
TERRE = ((0.0, (0.2, 0.06, 0.03)), (0.5, (0.36, 0.12, 0.055)), (1.0, (0.55, 0.22, 0.1)))
BOIS = ((0.3, (0.27, 0.13, 0.055)), (0.55, (0.5, 0.29, 0.14)), (0.75, (0.62, 0.4, 0.21)))
MOUSSE = ((0.38, (0.09, 0.18, 0.035)), (0.5, (0.22, 0.37, 0.09)), (0.62, (0.4, 0.5, 0.16)))
PIERRES = [(0.46, 0.38, 0.3), (0.58, 0.5, 0.4), (0.36, 0.3, 0.25)]
RACINE = ((0.35, (0.14, 0.035, 0.01)), (0.55, (0.38, 0.1, 0.02)), (0.7, (0.55, 0.18, 0.04)))
PIED_HERBE = (0.1, 0.19, 0.025)
BOUTS_HERBE = [(0.55, 0.68, 0.1), (0.66, 0.7, 0.13), (0.45, 0.62, 0.08), (0.72, 0.68, 0.16)]
OEUFS = [(0.93, 0.91, 0.84), (0.97, 0.95, 0.9), (0.88, 0.85, 0.76)]
GRAINES = [(0.78, 0.71, 0.58), (0.86, 0.82, 0.72), (0.62, 0.5, 0.33)]
FEUILLE = (0.1, 0.24, 0.035)
TABLE = (0.55, 0.4, 0.31)
ROSEAU = (0.16, 0.22, 0.05)
MASSETTE = (0.12, 0.06, 0.025)
NENUPHAR = (0.06, 0.2, 0.04)
FLECHE = (0.95, 0.62, 0.42)
PETALES = [M.lineaire(c) for c in C.PETALES]
COEUR_FLEUR = M.lineaire(C.COEUR_FLEUR)


def rampe(valeur, paliers):
    """Comme le « ColorRamp » de Blender : paliers = ((position, couleur), ...)."""
    valeur = np.asarray(valeur, dtype=float)
    positions = [p for p, _ in paliers]
    return np.stack([np.interp(valeur, positions, [c[k] for _, c in paliers]) for k in range(3)], axis=-1)


def melange(a, b, part):
    part = np.asarray(part, dtype=float)[..., None]
    return np.asarray(a) * (1 - part) + np.asarray(b) * part


def donnees_du_graphe(graph, positions):
    """Le graphe en direct, au format JSON que lit rendu_3d/geometrie.py."""
    noeuds = []
    for n in graph.noeuds:
        sorte = "NID" if isinstance(n, Nid) else "NOURRITURE" if isinstance(n, Nourriture) else "VIDE"
        x, y = positions[n]
        noeuds.append({"id": str(n.id), "type_salle": sorte, "x": x, "y": y, "capacite_max": n.capacite_max,
                       "quantite": getattr(n, "quantite", 0), "nom_equipe": getattr(n, "nom_equipe", None)})
    aretes = [{"id": str(a.id), "depart": str(a.depart.id), "arrive": str(a.arrive.id), "largeur": a.largeur or 1.0,
               "longueur": a.longueur or 0.0, "double_sens": a.double_sens} for a in graph.aretes]
    zones = [{"id": str(getattr(z, "id", i)), "type_zone": "MARECAGE", "nom": z.nom, "capacite_max": z.capacite_max,
              "noeuds": [str(n.id) for n in z.liste_noeuds]} for i, z in enumerate(graph.zones)]
    return {"noeuds": noeuds, "aretes": aretes, "zones": zones}


def angle_libre(salle):
    """L'angle autour de la salle le plus loin de ses tunnels (pour le drapeau et les oeufs)."""
    directions = [math.atan2((t.arrive if t.depart is salle else t.depart).y - salle.y,
                             (t.arrive if t.depart is salle else t.depart).x - salle.x) for t in salle.tunnels]
    if not directions:
        return math.pi / 2
    essais = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    ecart = np.min(np.abs(np.angle(np.exp(1j * (essais[:, None] - np.array(directions)[None])))), axis=1)
    return float(essais[int(np.argmax(ecart))])


def libre(xy, evites, marge=0.0):
    xy = np.asarray(xy, dtype=float).reshape(-1, 2)
    garder = np.ones(len(xy), dtype=bool)
    for x, y, r in evites:
        garder &= np.hypot(xy[:, 0] - x, xy[:, 1] - y) > r + marge
    return garder


class Diorama:
    """Construit le diorama d'un graphe. Garde le relief pour poser les fourmis et les effets."""

    def __init__(self, graph, positions, parent, finesse=None):
        self.graph = graph
        self.dispo = G.Disposition(donnees_du_graphe(graph, positions))
        largeur = (max(s.x for s in self.dispo.salles) - min(s.x for s in self.dispo.salles)) + 2
        hauteur = (max(s.y for s in self.dispo.salles) - min(s.y for s in self.dispo.salles)) + 2
        # Le pas de la grille du sable : assez fin, sans dépasser environ 400 000 points
        pas = finesse or max(0.025, math.sqrt(largeur * hauteur / 400000))
        G.QUALITES["PANDA"] = pas
        self.relief = G.Relief(self.dispo, "PANDA")
        self.salle_de = {n: self.dispo.salles_par_id[str(n.id)] for n in graph.noeuds}
        self.tunnel_de = {a: self.dispo.tunnels_par_id[str(a.id)] for a in graph.aretes
                          if str(a.id) in self.dispo.tunnels_par_id}
        self.mare_de = {z: m for z, m in zip(graph.zones, self.dispo.marecages)}
        self.rng = np.random.default_rng(7)
        self._preparer_lecture()

        # Le monde en mètres : la vue le grandit 10 fois, et le centre revient à sa place
        cx, cy = self.dispo.centre_px
        self.monde = parent.attachNewNode("monde")
        self.monde.setScale(10)
        self.monde.setPos(cx * 0.1, -cy * 0.1, 0)
        self.statique = self.monde.attachNewNode("decor")

        self.eaux = []  # [(zone du modèle, noeud de l'eau)]
        self.evites = []  # [(x, y, rayon)] : drapeaux, oeufs... le décor les évite
        self._sable()
        self._socle()
        self._nids()
        self._marecages()
        self._fleches()
        self._fleurs()
        rochers = self._rochers()
        self._cailloux(rochers)
        self._racines()
        self._champignons(rochers)
        self._herbes(rochers)

    # ---------- Lire le relief ----------

    def _preparer_lecture(self):
        """Des copies en listes Python : lire un seul point est bien plus rapide qu'avec numpy."""
        r = self.relief
        self._z = r.Z.tolist()
        self._x0, self._y0, self._pas = r.x0, r.y0, r.pas
        self._nx, self._ny = r.nx, r.ny
        self.chemins = {}  # {tunnel: (xs, ys)}
        for tunnel in self.dispo.tunnels:
            self.chemins[tunnel] = (tunnel.chemin[:, 0].tolist(), tunnel.chemin[:, 1].tolist())

    def hauteur(self, x, y):
        """La hauteur du sable en (x, y), en mètres (lecture bilinéaire de la grille)."""
        fx = min(max((x - self._x0) / self._pas, 0.0), self._nx - 1.001)
        fy = min(max((y - self._y0) / self._pas, 0.0), self._ny - 1.001)
        i, j = int(fx), int(fy)
        tx, ty = fx - i, fy - j
        ligne, suivante = self._z[j], self._z[j + 1]
        haut = ligne[i] + (ligne[i + 1] - ligne[i]) * tx
        bas = suivante[i] + (suivante[i + 1] - suivante[i]) * tx
        return haut + (bas - haut) * ty

    def point(self, tunnel, s):
        """Point (x, y) et direction (dx, dy) à la fraction s d'un tunnel, sans numpy."""
        xs, ys = self.chemins[tunnel]
        n = len(xs) - 1
        position = min(max(s, 0.0), 1.0) * n
        i = min(int(position), n - 1)
        reste = position - i
        dx, dy = xs[i + 1] - xs[i], ys[i + 1] - ys[i]
        return xs[i] + dx * reste, ys[i] + dy * reste, dx, dy

    def vers_monde(self, px, py):
        return self.dispo.vers_monde(px, py)

    def _ajouter(self, modele, nom, rugosite=0.8, deux_faces=False, alpha=1.0, parent=None):
        objet = M.noeud(modele, nom, alpha=alpha)
        objet.setMaterial(M.materiau(rugosite), 1)
        if deux_faces:
            objet.setTwoSided(True)
        objet.reparentTo(parent or self.statique)
        return objet

    # ---------- Le bloc de sable et son socle ----------

    def _sable(self):
        r = self.relief
        bruit = r.bruit
        X, Y = r.X, r.Y
        # Les taches du sable : de grandes plaques rouges et des marbrures plus claires
        taches = 0.5 + 0.5 * (0.7 * bruit.fbm(X, Y, 0.55, 4) + 0.3 * bruit.fbm(X + 31, Y - 7, 2.2, 3))
        couleur = rampe(taches, SABLE)
        couleur = melange(couleur, SABLE_CHEMIN, r.fond * 0.32)
        couleur = melange(couleur, SABLE_REBORD, np.clip(r.rebord / 0.005, 0, 1) * 0.3)
        couleur = melange(couleur, SABLE_MOUILLE, r.mouille * 0.85)
        couleur *= self.rng.uniform(0.94, 1.06, X.shape)[..., None]  # le grain du sable

        pas = r.pas
        dzdy, dzdx = np.gradient(r.Z, pas)
        normales = np.stack([-dzdx, -dzdy, np.ones_like(r.Z)], axis=-1)
        normales /= np.linalg.norm(normales, axis=-1, keepdims=True)
        sommets = np.stack([X, Y, r.Z], axis=-1).reshape(-1, 3)
        indices = np.arange(r.nx * r.ny).reshape(r.ny, r.nx)
        quads = np.column_stack([indices[:-1, :-1].ravel(), indices[:-1, 1:].ravel(),
                                 indices[1:, 1:].ravel(), indices[1:, :-1].ravel()])
        sable = M.noeud((sommets, M.triangles_de_quads(quads), couleur.reshape(-1, 3)), "sable",
                        normales=normales.reshape(-1, 3))
        sable.setMaterial(M.materiau(0.92), 1)
        sable.reparentTo(self.statique)

        # Les côtés du bloc : des couches de terre
        sommets, quads = r.tranche()
        bas = sommets[:, 2] < -0.01
        profondeur = np.clip(-sommets[:, 2] / G.EPAISSEUR_TERRE, 0, 1)
        couches = 0.5 + 0.35 * np.sin(profondeur * 19 + 2.0 * bruit.fbm(sommets[:, 0], sommets[:, 1], 1.5, 2))
        couleur = rampe(np.where(bas, couches * 0.8, 0.95), TERRE)
        self._ajouter((sommets, M.triangles_de_quads(quads), couleur), "tranche", 0.95, deux_faces=True)

    def _boite_bois(self, x0, x1, y0, y1, z0, z1):
        """Une boîte en bois verni, avec des veines qui suivent la longueur."""
        morceaux = []
        bruit = self.relief.bruit

        def face(coin, u, v, nu, nv, veine_u):
            a, b = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv))
            points = np.asarray(coin) + a[..., None] * np.asarray(u) + b[..., None] * np.asarray(v)
            le_long = (a if veine_u else b) * np.linalg.norm(u if veine_u else v)
            en_travers = (b if veine_u else a) * np.linalg.norm(v if veine_u else u)
            veines = 0.5 + 0.25 * np.sin(en_travers * 160 + 3 * bruit.fbm(le_long * 2, en_travers * 9, 1.0, 3)) \
                + 0.1 * bruit.fbm(le_long * 6, en_travers * 40, 1.0, 2)
            indices = np.arange(nu * nv).reshape(nv, nu)
            quads = np.column_stack([indices[:-1, :-1].ravel(), indices[:-1, 1:].ravel(),
                                     indices[1:, 1:].ravel(), indices[1:, :-1].ravel()])
            morceaux.append((points.reshape(-1, 3), M.triangles_de_quads(quads), rampe(veines, BOIS).reshape(-1, 3)))

        lx, ly, lz = x1 - x0, y1 - y0, z1 - z0
        face((x0, y0, z1), (lx, 0, 0), (0, ly, 0), 160, 60, lx >= ly)  # dessus
        face((x0, y0, z0), (lx, 0, 0), (0, 0, lz), 160, 12, True)  # devant
        face((x1, y1, z0), (-lx, 0, 0), (0, 0, lz), 160, 12, True)  # derrière
        face((x0, y1, z0), (0, -ly, 0), (0, 0, lz), 120, 12, True)  # gauche
        face((x1, y0, z0), (0, ly, 0), (0, 0, lz), 120, 12, True)  # droite
        return M.joindre(*morceaux)

    def _socle(self):
        r = self.relief
        d = G.DEBORD_SOCLE
        z_haut = -G.EPAISSEUR_TERRE
        socle = self._boite_bois(r.x0 - d, r.x1 + d, r.y0 - d, r.y1 + d, z_haut - G.SOCLE, z_haut)
        objet = self._ajouter(socle, "socle", 0.45, deux_faces=True)
        objet.setTwoSided(True)
        # La table de l'atelier, loin en dessous
        cote = max(r.x1 - r.x0, r.y1 - r.y0) * 2.5
        cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
        z = z_haut - G.SOCLE
        sommets = np.array([(cx - cote, cy - cote, z), (cx + cote, cy - cote, z), (cx + cote, cy + cote, z),
                            (cx - cote, cy + cote, z)])
        self._ajouter((sommets, np.array([(0, 1, 2), (0, 2, 3)]), np.array(TABLE)), "table", 0.7)

    # ---------- Les nids, les fleurs et les flèches ----------

    def _nids(self):
        """Un trou d'entrée, des oeufs contre le bord et le drapeau de l'équipe."""
        morceaux, drapeaux = [], []
        for nid in self.graph.nids:
            salle = self.salle_de[nid]
            libre_ = angle_libre(salle)
            z = self.hauteur(salle.x, salle.y)
            # Le trou : un bourrelet de sable tassé autour d'un puits bien noir, à la taille de la salle
            k = max(0.8, salle.rayon_fond / 0.22)
            # (tout est posé au-dessus du sable : un vrai puits serait caché par le sol ;
            #  le profil va du bord vers le centre pour que les faces regardent vers le haut)
            morceaux.append(M.tour([(0.15, -0.006), (0.11, 0.018), (0.08, 0.026), (0.058, 0.012), (0.045, 0.006),
                                    (0.0, 0.006)],
                                   [(0.55, 0.2, 0.09), (0.55, 0.23, 0.11), (0.42, 0.17, 0.08), (0.06, 0.03, 0.015),
                                    (0.008, 0.005, 0.003), (0.004, 0.003, 0.002)], 28))
            morceaux[-1] = (morceaux[-1][0] * [k, k, 1.3] + [salle.x, salle.y, z], morceaux[-1][1], morceaux[-1][2])
            # Les oeufs, en tas du côté libre
            loin = min(0.85 * salle.rayon_fond, 0.15 * k + 0.045)  # juste à côté du bourrelet
            ox, oy = salle.x + loin * math.cos(libre_), salle.y + loin * math.sin(libre_)
            for _ in range(14):
                ex, ey = ox + self.rng.normal(0, 0.018), oy + self.rng.normal(0, 0.018)
                taille = self.rng.uniform(0.008, 0.011)
                angle = self.rng.uniform(0, 6.3)
                oeuf = M.boule((0, 0, 0), (taille, taille * 1.5, taille), OEUFS[int(self.rng.integers(0, 3))])
                rot = M.rotations([angle])[0]
                morceaux.append((oeuf[0] @ rot.T + [ex, ey, self.hauteur(ex, ey) + taille * 0.8], oeuf[1], oeuf[2]))
            self.evites.append((ox, oy, 0.08))
            # Le drapeau, planté au bord
            fx = salle.x + (salle.rayon + 0.07) * math.cos(libre_)
            fy = salle.y + (salle.rayon + 0.07) * math.sin(libre_)
            fz = self.hauteur(fx, fy)
            mat = M.tube([(fx, fy, fz - 0.02), (fx, fy, fz + 0.42)], 0.006, (0.25, 0.14, 0.06), 8)
            couleur = M.lineaire(couleur_equipe(self.graph, nid))
            vers = (-math.sin(libre_), math.cos(libre_))
            vagues = np.linspace(0, 1, 12)
            haut = [(fx + vers[0] * 0.17 * t, fy + vers[1] * 0.17 * t, fz + 0.41 - 0.004 * math.sin(t * 7)) for t in vagues]
            bas = [(x, y, z - 0.1) for x, y, z in haut]
            toile = np.array(haut + bas)
            quads = [(i, i + 1, 12 + i + 1, 12 + i) for i in range(11)]
            drapeaux.append(M.joindre(mat, (toile, M.triangles_de_quads(quads), np.array(couleur))))
            self.evites.append((fx, fy, 0.14))
        if morceaux:
            self._ajouter(M.joindre(*morceaux), "nids", 0.6)
        if drapeaux:
            self._ajouter(M.joindre(*drapeaux), "drapeaux", 0.7, deux_faces=True)

    def _fleches(self):
        """Des petites flèches claires au fond des chemins à sens unique."""
        morceaux = []
        for arete, tunnel in self.tunnel_de.items():
            if arete.double_sens:
                continue
            chemin = tunnel.chemin_hors_salles(1.05)
            if chemin is None or len(chemin) < 4:
                continue
            longueur = float(np.hypot(*np.diff(chemin, axis=0).T).sum())
            for k in range(1, int(longueur / 0.22) + 1):
                i = min(len(chemin) - 2, int(len(chemin) * k * 0.22 / (longueur + 0.22)))
                p, d = chemin[i], chemin[i + 1] - chemin[i]
                d = d / (np.linalg.norm(d) or 1)
                n = np.array([-d[1], d[0]])
                pointe = p + d * 0.03
                ailes = [p - d * 0.02 + n * 0.025, p - d * 0.02 - n * 0.025]
                z = self.hauteur(*p) + 0.002
                sommets = np.array([(*pointe, z), (*ailes[0], z), (*ailes[1], z), (*(p - d * 0.005), z)])
                morceaux.append((sommets, np.array([(0, 1, 3), (0, 3, 2)]), np.array(FLECHE)))
        if morceaux:
            self._ajouter(M.joindre(*morceaux), "fleches", 0.8, deux_faces=True)

    def _fleur(self, x, y, couleur):
        z = self.hauteur(x, y)
        h = self.rng.uniform(0.03, 0.06)
        tige = M.tube([(x, y, z), (x, y, z + h)], 0.002, (0.1, 0.3, 0.04), 3)
        petales = []
        for k in range(5):
            a = k * 2 * math.pi / 5
            petales.append(M.boule((x + 0.009 * math.cos(a), y + 0.009 * math.sin(a), z + h),
                                   (0.009, 0.009, 0.0025), couleur, 0))
        coeur = M.boule((x, y, z + h + 0.002), (0.004, 0.004, 0.003), COEUR_FLEUR, 0)
        return M.joindre(tige, *petales, coeur)

    def _fleurs(self):
        """Les zones fleuries (que les guerrières évitent) : des fleurs le long des chemins et autour des salles."""
        morceaux = []
        for arete, tunnel in self.tunnel_de.items():
            if not arete.est_fleuri():
                continue
            chemin = tunnel.chemin_hors_salles(1.1)
            if chemin is None:
                continue
            for i in range(0, len(chemin) - 1, 4):
                d = chemin[i + 1] - chemin[i]
                d = d / (np.linalg.norm(d) or 1)
                n = np.array([-d[1], d[0]])
                for cote in (-1, 1):
                    p = chemin[i] + n * cote * (tunnel.demi_largeur + tunnel.talus + self.rng.uniform(0.01, 0.04))
                    morceaux.append(self._fleur(*p, PETALES[int(self.rng.integers(0, len(PETALES)))]))
        for noeud, salle in self.salle_de.items():
            if noeud.est_fleuri():
                for k in range(16):
                    a = k * 2 * math.pi / 16 + self.rng.uniform(-0.1, 0.1)
                    p = (salle.x + (salle.rayon + 0.03) * math.cos(a), salle.y + (salle.rayon + 0.03) * math.sin(a))
                    morceaux.append(self._fleur(*p, PETALES[int(self.rng.integers(0, len(PETALES)))]))
        if morceaux:
            self._ajouter(M.joindre(*morceaux), "fleurs", 0.5)

    # ---------- Le marécage ----------

    def _marecages(self):
        r = self.relief
        for zone, mare in self.mare_de.items():
            fenetre = r._fenetre(*mare.limites(0.3))
            X, Y = r.X[fenetre], r.Y[fenetre]
            d = mare.distance(X, Y)
            ny, nx = X.shape
            sommets = np.stack([X, Y, np.full(X.shape, G.NIVEAU_EAU)], axis=-1).reshape(-1, 3)
            indices = np.arange(nx * ny).reshape(ny, nx)
            quads = np.column_stack([indices[:-1, :-1].ravel(), indices[:-1, 1:].ravel(),
                                     indices[1:, 1:].ravel(), indices[1:, :-1].ravel()])
            dedans = (d.ravel()[quads] < 0.03).any(axis=1)  # l'eau dépasse un peu et passe sous le sable
            eau = M.noeud((sommets, M.triangles_de_quads(quads[dedans]), np.ones(3)), "eau",
                          normales=np.tile((0, 0, 1.0), (len(sommets), 1)), alpha=0.86)
            eau.setMaterial(M.materiau(0.08), 1)
            eau.setTransparency(TransparencyAttrib.MAlpha)
            eau.setDepthWrite(False)
            eau.setBin("transparent", 5)
            eau.reparentTo(self.monde)
            self.eaux.append((zone, eau))
            self._bords_de_mare(mare)

    def _bords_de_mare(self, mare):
        """Des roseaux et des massettes sur la rive, des nénuphars sur l'eau, jamais sur les chemins."""
        r, rng = self.relief, self.rng
        x0, x1, y0, y1 = mare.limites(0.25)
        xy = np.column_stack([rng.uniform(x0, x1, 6000), rng.uniform(y0, y1, 6000)])
        d = mare.distance(xy[:, 0], xy[:, 1])
        loin_des_chemins = r.ecart_chemins(xy[:, 0], xy[:, 1])
        roseaux, nenuphars = [], []
        rive = xy[(d > -0.02) & (d < 0.1) & (loin_des_chemins > 0.06)][:90]
        for x, y in rive:
            z = self.hauteur(x, y)
            for _ in range(int(rng.integers(2, 5))):
                h = rng.uniform(0.16, 0.32)
                bx, by = x + rng.normal(0, 0.012), y + rng.normal(0, 0.012)
                penche = rng.normal(0, 0.03, 2)
                points = [(bx + penche[0] * t * t, by + penche[1] * t * t, z + h * t) for t in np.linspace(0, 1, 5)]
                roseaux.append(M.tube(points, np.linspace(0.0035, 0.0012, 5), ROSEAU, 5))
                if rng.random() < 0.4:
                    roseaux.append(M.boule(points[-2], (0.006, 0.006, 0.025), MASSETTE))
        eau = xy[(d < -0.06) & (loin_des_chemins > 0.05)][:60]
        for x, y in eau:
            rayon = rng.uniform(0.022, 0.04)
            echancrure = rng.uniform(0, 2 * np.pi)
            angles = np.linspace(echancrure + 0.35, echancrure + 2 * np.pi - 0.35, 14)
            bord = np.column_stack([x + rayon * np.cos(angles), y + rayon * np.sin(angles), np.full(14, G.NIVEAU_EAU + 0.001)])
            sommets = np.vstack([(x, y, G.NIVEAU_EAU + 0.001), bord])
            triangles = np.array([(0, k, k + 1) for k in range(1, 14)])
            nenuphars.append((sommets, triangles, np.array(NENUPHAR) * rng.uniform(0.8, 1.3)))
            if rng.random() < 0.25:
                nenuphars.append(M.boule((x, y, G.NIVEAU_EAU + 0.008), (0.012, 0.012, 0.008), (0.95, 0.55, 0.7)))
        if roseaux:
            self._ajouter(M.joindre(*roseaux), "roseaux", 0.6)
        if nenuphars:
            self._ajouter(M.joindre(*nenuphars), "nenuphars", 0.35, deux_faces=True)

    # ---------- Rochers, cailloux, racines, champignons, herbe ----------

    def _variantes_rocher(self, nombre, subdivisions, force, nom):
        s, t = M.icosphere(subdivisions)
        return [(M.deformer(s, G.graine_de(f"{nom}{k}"), force), t) for k in range(nombre)]

    def _poser_rochers(self, places, subdivisions=3, force=0.45, aplati=(0.62, 0.9), moussus=True):
        """Des rochers ronds, bosselés et un peu enfoncés. places = [(x, y, rayon), ...]."""
        places = np.asarray(places, dtype=float).reshape(-1, 3)
        rng = self.rng
        morceaux = []
        choix = rng.integers(0, 4, len(places))
        for k, (s, t) in enumerate(self._variantes_rocher(4, subdivisions, force, "rocher" + str(subdivisions))):
            part = places[choix == k]
            m = len(part)
            if m == 0:
                continue
            r = part[:, 2]
            haut = rng.uniform(*aplati, m)
            echelles = np.column_stack([r, r * rng.uniform(0.75, 1.0, m), r * haut])
            z = self.relief.hauteur(part[:, 0], part[:, 1]) - 0.3 * r * haut
            if moussus:
                # La mousse : tachetée, plus claire sur le dessus, la pierre affleure en bas
                bruit = self.relief.bruit.fbm(s[:, 0] * 3 + k * 7, s[:, 1] * 3 + s[:, 2] * 2, 1.0, 3)
                couleur = rampe(0.5 + 0.45 * bruit + 0.08 * s[:, 2], MOUSSE)
                couleur = melange(couleur, (0.3, 0.28, 0.24), np.clip(-s[:, 2] - 0.35, 0, 1) * 0.7)
            else:
                couleur = np.ones((len(s), 3))
            teintes = M.couleurs_aleatoires(rng, [(1, 1, 1)] if moussus else PIERRES, m, 0.15)
            morceaux.append(M.copies((s, t, couleur), np.column_stack([part[:, :2], z]), echelles,
                                     M.rotations(rng.uniform(0, 6.3, m), rng.normal(0, 0.12, m), rng.normal(0, 0.12, m)),
                                     teintes))
        return M.joindre(*morceaux)

    def _rochers(self):
        """De gros rochers couverts de mousse, souvent par deux ou trois."""
        r, rng = self.relief, self.rng
        surface = (r.x1 - r.x0) * (r.y1 - r.y0)
        voulu = int(np.clip(surface / 2.4, 10, 90))
        candidats = r.points(rng, 4000, 0.12)
        if len(candidats) == 0:
            return []
        ecart = r.ecart(candidats[:, 0], candidats[:, 1])
        bord = r.distance_au_bord(candidats[:, 0], candidats[:, 1])
        ordre = np.argsort(-(ecart + rng.uniform(0, 0.5, len(ecart))))
        places = []

        def essayer(x, y, r_voulu):
            rayon = min(r_voulu, (float(r.ecart(x, y)) - 0.03) / 1.2, float(r.distance_au_bord(x, y)) + 0.02)
            if rayon < 0.05 or not libre([(x, y)], self.evites, rayon + 0.04)[0]:
                return None
            if places:
                p = np.array(places)
                if np.any(np.hypot(p[:, 0] - x, p[:, 1] - y) < (rayon + p[:, 2]) * 0.85):
                    return None
            places.append((x, y, rayon))
            return rayon

        gros = 0
        for i in ordre:
            if gros >= voulu:
                break
            rmax = min((ecart[i] - 0.03) / 1.2, bord[i] + 0.02, 0.6)
            if rmax < 0.12:
                continue
            rayon = essayer(*candidats[i], 0.12 + (rmax - 0.12) * rng.random() ** 0.9)
            if rayon is None:
                continue
            gros += 1
            for _ in range(int(rng.integers(0, 3))):
                a = rng.uniform(0, 2 * np.pi)
                petit = rayon * rng.uniform(0.35, 0.6)
                essayer(candidats[i][0] + (rayon + petit * 0.7) * math.cos(a),
                        candidats[i][1] + (rayon + petit * 0.7) * math.sin(a), petit)
        if places:
            self._ajouter(self._poser_rochers(places), "rochers", 1.0)
        return places

    def _cailloux(self, rochers):
        """Plein de petits cailloux, moussus pour la plupart, au pied des rochers et le long des chemins."""
        r, rng = self.relief, self.rng
        morceaux = []
        for x, y, rayon in rochers:
            k = int(rng.integers(3, 9))
            a = rng.uniform(0, 2 * np.pi, k)
            d = rayon * rng.uniform(1.0, 1.5, k)
            morceaux.append(np.column_stack([x + d * np.cos(a), y + d * np.sin(a)]))
        surface = (r.x1 - r.x0) * (r.y1 - r.y0)
        morceaux.append(r.points(rng, int(np.clip(surface * 1.2, 260, 900)), 0.02))
        pres = r.points(rng, 6000, 0.008)
        morceaux.append(pres[r.ecart(pres[:, 0], pres[:, 1]) < 0.08][:int(np.clip(surface * 0.8, 160, 600))])
        xy = np.vstack(morceaux)
        garder = (r.ecart(xy[:, 0], xy[:, 1]) > 0.008) & (r.distance_au_bord(xy[:, 0], xy[:, 1]) > 0.03)
        if rochers:
            garder &= libre(xy, [(x, y, rr * 0.95) for x, y, rr in rochers])
        xy = xy[garder]
        taille = 0.012 + 0.035 * rng.random(len(xy)) ** 2
        places = np.column_stack([xy, taille])
        moussus = rng.random(len(xy)) < 0.75
        gros = taille > 0.03  # les petits cailloux n'ont pas besoin d'autant de facettes
        self._ajouter(M.joindre(self._poser_rochers(places[moussus & gros], 2, 0.4, (0.6, 0.85)),
                                self._poser_rochers(places[moussus & ~gros], 1, 0.4, (0.6, 0.85))),
                      "cailloux_mousse", 1.0)
        self._ajouter(M.joindre(self._poser_rochers(places[~moussus & gros], 2, 0.5, (0.45, 0.6), moussus=False),
                                self._poser_rochers(places[~moussus & ~gros], 1, 0.5, (0.45, 0.6), moussus=False)),
                      "cailloux", 0.75)

    def _racines(self):
        """Quelques racines vernies qui font une arche au-dessus des chemins, loin des salles."""
        r, rng, dispo = self.relief, self.rng, self.dispo
        candidats = []
        for tunnel in dispo.tunnels:
            if tunnel.depart.marecage is not None or tunnel.arrive.marecage is not None:
                continue
            for s_ in (0.5, 0.38, 0.62):
                p, d = tunnel.point(s_)
                loin = min(math.dist(p, tunnel.depart.point) - tunnel.depart.rayon,
                           math.dist(p, tunnel.arrive.point) - tunnel.arrive.rayon)
                if loin > 0.45 and libre([p], self.evites, 0.3)[0]:
                    candidats.append((tunnel, p, d))
                    break
        voulu = int(np.clip(len(dispo.tunnels) // 12, 3, 12))
        places, morceaux = [], []
        for i in rng.permutation(len(candidats)):
            if len(places) >= voulu:
                break
            tunnel, p, d = candidats[i]
            if any(math.dist(p, q) < 1.6 for q in places):
                continue
            points = self._arche(tunnel, p, d, rng.uniform(0.06, 0.08), rng.uniform(0.2, 0.28))
            if points is None:
                continue
            places.append(tuple(p))
            # Une courbe lisse entre les points, comme la NURBS de Blender
            longueurs = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(points[:, :3], axis=0), axis=1))])
            fin = np.linspace(0, longueurs[-1], 90)
            lisse = np.column_stack([np.interp(fin, longueurs, points[:, k]) for k in range(4)])
            for _ in range(2):
                lisse[1:-1] = (lisse[:-2] + 2 * lisse[1:-1] + lisse[2:]) / 4
            veines = 0.5 + 0.07 * np.sin(fin * 9 + rng.uniform(0, 6)) + 0.04 * rng.random(len(fin))  # bois lisse
            morceaux.append(M.tube(lisse[:, :3], lisse[:, 3], rampe(veines, RACINE), 12))
            dehors = r.ecart(points[:, 0], points[:, 1]) > 0
            self.evites += [(x, y, 0.06) for x, y in points[dehors, :2]]
        if morceaux:
            self._ajouter(M.joindre(*morceaux), "racines", 0.32)

    def _arche(self, tunnel, centre, direction, rayon, sommet):
        """Les points (x, y, z, rayon) d'une racine qui sort du sable, enjambe le chemin et rampe de l'autre côté."""
        r, rng = self.relief, self.rng
        d = direction / np.linalg.norm(direction)
        n = np.array([-d[1], d[0]]) * rng.choice([-1.0, 1.0])
        demi = tunnel.demi_largeur + tunnel.talus + rng.uniform(0.1, 0.18)
        biais = d * rng.uniform(-0.12, 0.12)
        penche = d * rng.uniform(-0.08, 0.08)
        u = np.linspace(-1.0, 1.0, 13)
        xy = centre + np.outer(u * demi, n) - np.outer(u, biais) + np.outer(1 - u ** 2, penche)
        if np.any(r.ecart(xy[[0, -1], 0], xy[[0, -1], 1]) < 0.02):
            return None
        hauteur = np.sin(np.pi * (u + 1) / 2) ** 0.7 * sommet * (1 + 0.08 * np.sin(u * rng.uniform(5, 9)))

        def queue(depart, dehors):
            angle = math.atan2(dehors[1], dehors[0])
            points, q = [], np.array(depart, dtype=float)
            for _ in range(int(rng.integers(4, 9))):
                angle += rng.normal(0, 0.35)
                q = q + 0.07 * np.array([math.cos(angle), math.sin(angle)])
                if r.ecart(q[0], q[1]) < 0.04 or r.distance_au_bord(q[0], q[1]) < 0.06:
                    break
                points.append(q)
            return points

        debut, fin = queue(xy[0], -n), queue(xy[-1], n)
        plan = np.array(debut[::-1] + list(xy) + fin)
        en_l_air = np.concatenate([np.zeros(len(debut)), hauteur, np.zeros(len(fin))])
        longueurs = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(plan, axis=0).T))])
        t = longueurs / longueurs[-1]
        rayons = rayon * (1.35 - 0.95 * t) * (1 + 0.15 * np.sin(longueurs * rng.uniform(18, 30) + rng.uniform(0, 6.3)))
        bouts = np.minimum(t, 1 - t) * longueurs[-1]
        z = r.hauteur(plan[:, 0], plan[:, 1]) + en_l_air + rayons * np.clip(bouts / 0.25, 0.0, 1.0) * 0.4 - rayons * 0.5
        z[0] -= 2.5 * rayons[0]
        z[-1] -= 2.5 * rayons[-1]
        return np.column_stack([plan, z, rayons])

    def _champignon_creme(self):
        rng = self.rng
        creme, chapeau, rose = (0.93, 0.86, 0.72), (0.96, 0.88, 0.76), (0.92, 0.38, 0.48)
        h = rng.uniform(0.07, 0.12)
        pied = M.tour([(0.022, 0), (0.018, 0.03), (0.016, h * 0.7), (0.017, h)], [creme] * 4, 12)
        profil = [(0.017, h), (0.068, h + 0.004), (0.08, h + 0.02), (0.068, h + 0.045), (0.04, h + 0.062), (0.0, h + 0.068)]
        tete = M.tour(profil, [(0.85, 0.75, 0.6)] * 2 + [chapeau] * 4, 22)
        morceaux = [pied, tete]
        for _ in range(int(rng.integers(8, 15))):
            a = rng.uniform(0, 2 * np.pi)
            rr = rng.uniform(0.0, 0.066)
            z = float(np.interp(rr, [0.0, 0.04, 0.068, 0.08], [h + 0.068, h + 0.062, h + 0.045, h + 0.02]))
            taille = rng.uniform(0.006, 0.011)
            morceaux.append(M.boule((rr * math.cos(a), rr * math.sin(a), z - 0.001), (taille, taille, taille * 0.4), rose))
        return M.joindre(*morceaux)

    def _bouquet_corail(self):
        rng = self.rng
        corail, pied = (0.95, 0.36, 0.28), (0.96, 0.72, 0.6)
        morceaux = []
        for _ in range(int(rng.integers(5, 10))):
            x, y = rng.normal(0, 0.025, 2)
            h = rng.uniform(0.035, 0.11)
            rr = rng.uniform(0.014, 0.028)
            penche = rng.normal(0, 0.015, 2)
            s, t, c = M.joindre(
                M.tour([(0.005, 0), (0.004, h)], [pied] * 2, 8),
                M.tour([(0.004, h), (rr, h + 0.003), (rr * 0.85, h + rr * 0.5), (rr * 0.45, h + rr * 0.8), (0, h + rr * 0.9)],
                       [corail] * 5, 14))
            s = s + np.column_stack([penche[0] * s[:, 2] / h, penche[1] * s[:, 2] / h, np.zeros(len(s))])
            morceaux.append((s + [x, y, 0], t, c))
        return M.joindre(*morceaux)

    def _champignons(self, rochers):
        """Des champignons par petits groupes, souvent au pied des rochers."""
        r, rng = self.relief, self.rng
        modeles = [("creme", self._champignon_creme()) for _ in range(3)] + [("corail", self._bouquet_corail())
                                                                            for _ in range(3)]
        surface = (r.x1 - r.x0) * (r.y1 - r.y0)
        groupes = int(np.clip(surface / 3.0, 8, 70))
        centres = []
        for x, y, rayon in rochers[: groupes // 2]:
            a = rng.uniform(0, 2 * np.pi)
            centres.append((x + (rayon + 0.05) * math.cos(a), y + (rayon + 0.05) * math.sin(a)))
        centres += [tuple(p) for p in r.points(rng, groupes - len(centres), 0.15)]
        positions = {k: [] for k in range(len(modeles))}
        for cx, cy in centres:
            creme = rng.random() < 0.6
            for _ in range(int(rng.integers(1, 5 if creme else 3))):
                positions[int(rng.choice([0, 1, 2] if creme else [3, 4, 5]))].append(
                    (cx + rng.normal(0, 0.06), cy + rng.normal(0, 0.06)))
        pas_dans = [(x, y, rr * 0.9) for x, y, rr in rochers] + list(self.evites)
        morceaux = []
        for k, (nom, modele) in enumerate(modeles):
            if not positions[k]:
                continue
            xy = np.array(positions[k])
            xy = xy[(r.ecart(xy[:, 0], xy[:, 1]) > 0.1) & libre(xy, pas_dans, 0.1)
                    & (r.distance_au_bord(xy[:, 0], xy[:, 1]) > 0.08)]
            m = len(xy)
            if m == 0:
                continue
            taille = rng.uniform(1.4, 2.4, m) if nom == "creme" else rng.uniform(1.8, 2.8, m)
            morceaux.append(M.copies(modele, r.poser(xy, -0.004), np.column_stack([taille] * 3),
                                     M.rotations(rng.uniform(0, 6.3, m), rng.normal(0, 0.08, m), rng.normal(0, 0.08, m)),
                                     rng.uniform(0.92, 1.05, (m, 3))))
        if morceaux:
            self._ajouter(M.joindre(*morceaux), "champignons", 0.45)

    def _touffe(self, brins, hauteur):
        rng = self.rng
        morceaux = []
        t = np.linspace(0, 1, 5)
        for _ in range(brins):
            azimut = rng.uniform(0, 2 * np.pi)
            penche = rng.uniform(0.25, 1.0)
            h = hauteur * rng.uniform(0.45, 1.1)
            direction = np.array([math.cos(azimut), math.sin(azimut)])
            depart = rng.normal(0, 0.018, 2)
            xy = depart + np.outer(penche * h * t ** 1.6 * 0.7, direction)
            centre = np.column_stack([xy, h * (t - 0.3 * penche * t ** 2)])
            cote = np.array([-direction[1], direction[0], 0.0]) * rng.uniform(0.012, 0.02)
            largeur = (1 - t) ** 0.6
            sommets = np.vstack([centre - cote * largeur[:, None], centre + cote * largeur[:, None]])
            triangles = [(i, i + 1, 5 + i + 1) for i in range(4)] + [(i, 5 + i + 1, 5 + i) for i in range(4)]
            bout = np.asarray(BOUTS_HERBE[int(rng.integers(0, len(BOUTS_HERBE)))]) * rng.uniform(0.85, 1.1)
            degrade = np.outer(1 - t ** 0.45, PIED_HERBE) + np.outer(t ** 0.45, bout)
            morceaux.append((sommets, np.array(triangles), np.vstack([degrade, degrade])))
        return M.joindre(*morceaux)

    def _herbes(self, rochers):
        """Des touffes d'herbe vert tendre, contre les rochers et au bord du diorama."""
        r, rng = self.relief, self.rng
        modeles = [self._touffe(int(rng.integers(30, 44)), 0.26) for _ in range(4)]
        morceaux = []
        for x, y, rayon in rochers:
            k = int(rng.integers(1, 4))
            a = rng.uniform(0, 2 * np.pi, k)
            morceaux.append(np.column_stack([x + (rayon + 0.03) * np.cos(a), y + (rayon + 0.03) * np.sin(a)]))
        surface = (r.x1 - r.x0) * (r.y1 - r.y0)
        morceaux.append(r.points(rng, int(np.clip(surface * 0.9, 40, 300)), 0.12))
        bord = r.points(rng, 4000, 0.12, 0.03)
        morceaux.append(bord[r.distance_au_bord(bord[:, 0], bord[:, 1]) < 0.2][:120])
        xy = np.vstack(morceaux)
        pas_dans = [(x, y, rr * 0.9) for x, y, rr in rochers] + list(self.evites)
        xy = xy[(r.ecart(xy[:, 0], xy[:, 1]) > 0.09) & libre(xy, pas_dans, 0.02)
                & (r.distance_au_bord(xy[:, 0], xy[:, 1]) > 0.04)]
        choix = rng.integers(0, len(modeles), len(xy))
        touffes = []
        for k, modele in enumerate(modeles):
            part = xy[choix == k]
            m = len(part)
            if m == 0:
                continue
            touffes.append(M.copies(modele, r.poser(part, -0.005), rng.uniform(0.7, 1.25, (m, 1)),
                                    M.rotations(rng.uniform(0, 6.3, m)), rng.uniform(0.85, 1.1, (m, 3))))
        if touffes:
            self._ajouter(M.joindre(*touffes), "herbe", 0.55, deux_faces=True)

    def retirer(self):
        self.monde.removeNode()


def boite_englobante(diorama):
    """(x0, x1, y0, y1) du diorama, socle compris, en unités de la vue 3D."""
    r = diorama.relief
    cx, cy = diorama.dispo.centre_px
    d = G.DEBORD_SOCLE
    return ((r.x0 - d) * 10 + cx * 0.1, (r.x1 + d) * 10 + cx * 0.1, (r.y0 - d) * 10 - cy * 0.1, (r.y1 + d) * 10 - cy * 0.1)

