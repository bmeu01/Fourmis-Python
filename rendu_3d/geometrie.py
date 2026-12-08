"""La forme de la fourmilière en 3D, calculée avec numpy (sans Blender).

- 1 pixel de la carte 2D vaut 1 cm dans Blender ;
- le plateau est un diorama : un bloc de sable posé sur un socle en bois ;
- chaque salle est un creux rond peu profond : son rayon suit sa capacité ;
- chaque tunnel est un chemin un peu creusé : sa largeur suit la "largeur" ;
- la longueur visible d'un tunnel suit sa "longueur" : un tunnel plus long que
  la distance entre ses deux salles serpente jusqu'à avoir la bonne longueur.
  Tout est recalculé à chaque génération : ajouter ou retirer une salle donne
  donc toujours un plateau cohérent.
"""

import math
import zlib

import numpy as np

ECHELLE = 0.01  # mètres par pixel de la carte 2D
PIXELS_PAR_LONGUEUR = 25.0  # pixels de la carte pour une unité de longueur

RAYON_SALLE = 0.34  # mètres, rayon du creux d'une salle de capacité 50
DEMI_CHEMIN = 0.055  # demi-largeur du fond plat d'un chemin de largeur 1 (là où marchent les fourmis)
TALUS = 0.03  # largeur de la pente douce au bord d'un chemin (plus 40 % de sa demi-largeur)
# Juste assez creusé pour qu'on voie les chemins, pas plus
PROFONDEUR_CHEMIN = 0.02
PROFONDEUR_SALLE = {"VIDE": 0.03, "NOURRITURE": 0.028, "NID": 0.042}

# Le marécage : une mare peu profonde autour de ses salles et de ses tunnels
MARGE_MARE_SALLE = 0.22  # l'eau dépasse le creux d'une salle de cette distance
MARGE_MARE_TUNNEL = 0.2  # demi-largeur de l'eau le long d'un tunnel du marécage
FOND_MARE = -0.024  # le sable entre les chemins descend jusque-là dans la mare
NIVEAU_EAU = -0.01  # hauteur de la surface de l'eau

BORD_DIORAMA = 0.55  # sable autour du graphe, jusqu'au bord du diorama
EPAISSEUR_TERRE = 0.28  # épaisseur du bloc de sable, visible sur les côtés
SOCLE = 0.38  # hauteur du socle en bois
DEBORD_SOCLE = 0.1  # le socle dépasse un peu du bloc de sable

# Qualité : pas de la grille du relief du diorama, en mètres
QUALITES = {"BROUILLON": 0.04, "NORMALE": 0.025, "FINE": 0.016}

MARGE_PLATE = 1.2  # mètres de sol plat autour du diorama (prairie autour)
RAYON_MONDE = 70.0  # la prairie s'étend jusque-là, collines comprises
PAS_PRAIRIE = {"BROUILLON": 0.2, "NORMALE": 0.12, "FINE": 0.07}


def graine_de(texte):
    """Un nombre stable tiré d'un texte : un même tunnel garde la même forme."""
    return zlib.crc32(str(texte).encode("utf-8"))


def lisse(a, b, x):
    """Passe doucement de 0 (x = a) à 1 (x = b). a peut être plus grand que b."""
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class Bruit:
    """Bruit de valeurs lissé : du relief naturel, toujours le même pour une graine."""

    def __init__(self, graine, taille=256):
        rng = np.random.default_rng(graine)
        self.table = rng.random((taille, taille))
        self.taille = taille

    def valeur(self, x, y):
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        xf, yf = np.floor(x), np.floor(y)
        tx, ty = x - xf, y - yf
        t = self.taille
        xi = xf.astype(np.int64) % t
        yi = yf.astype(np.int64) % t
        xj, yj = (xi + 1) % t, (yi + 1) % t
        u = tx * tx * (3 - 2 * tx)
        v = ty * ty * (3 - 2 * ty)
        tab = self.table
        haut = tab[yi, xi] + (tab[yi, xj] - tab[yi, xi]) * u
        bas = tab[yj, xi] + (tab[yj, xj] - tab[yj, xi]) * u
        return haut + (bas - haut) * v

    def fbm(self, x, y, frequence, octaves=4, persistance=0.5):
        """Plusieurs couches de bruit, de -1 à 1 environ."""
        total = 0.0
        amplitude, norme, f = 1.0, 0.0, frequence
        for o in range(octaves):
            couche = self.valeur(np.asarray(x) * f + 17.3 * o, np.asarray(y) * f - 9.1 * o)
            total = total + amplitude * (couche * 2.0 - 1.0)
            norme += amplitude
            amplitude *= persistance
            f *= 2.03
        return total / norme


# ---------- Le graphe placé dans l'espace ----------


class Salle:
    def __init__(self, donnees, x, y):
        self.donnees = donnees
        self.id = donnees["id"]
        self.type = donnees.get("type_salle", "VIDE")
        self.x, self.y = x, y
        self.capacite = float(donnees.get("capacite_max", 50) or 50)
        self.quantite = float(donnees.get("quantite", 0) or 0)
        self.equipe = donnees.get("nom_equipe")
        self.rayon = RAYON_SALLE  # rayon du creux, jusqu'en haut de sa pente
        self.tunnels = []
        self.marecage = None  # la Mare qui contient cette salle, s'il y en a une

    @property
    def point(self):
        return np.array([self.x, self.y])

    @property
    def rayon_fond(self):
        """Rayon du fond plat de la salle, là où les fourmis se promènent."""
        return 0.62 * self.rayon

    @property
    def profondeur(self):
        return PROFONDEUR_SALLE.get(self.type, PROFONDEUR_SALLE["VIDE"])


class Tunnel:
    def __init__(self, donnees, depart, arrive):
        self.donnees = donnees
        self.id = donnees["id"]
        self.depart, self.arrive = depart, arrive
        self.largeur = float(donnees.get("largeur", 1.0) or 1.0)
        self.longueur = float(donnees.get("longueur", 0) or 0)
        self.double_sens = bool(donnees.get("double_sens", True))
        self.demi_largeur = DEMI_CHEMIN  # demi-largeur du fond plat du chemin
        self.chemin = None  # points (n, 2) régulièrement espacés, du départ à l'arrivée
        self.longueur_metres = 0.0

    @property
    def talus(self):
        """Largeur de la pente douce entre le fond du chemin et le sable autour."""
        return TALUS + 0.4 * self.demi_largeur

    def chemin_hors_salles(self, marge=1.0):
        """Le chemin sans la partie qui traverse les deux salles."""
        debut = np.hypot(*(self.chemin - self.depart.point).T) > self.depart.rayon * marge
        fin = np.hypot(*(self.chemin - self.arrive.point).T) > self.arrive.rayon * marge
        garder = debut & fin
        if garder.sum() < 2:
            return None
        indices = np.flatnonzero(garder)
        return self.chemin[indices[0]:indices[-1] + 1]

    def point(self, s):
        """Point et direction à la fraction s (0 = départ, 1 = arrivée) du chemin."""
        n = len(self.chemin) - 1
        position = np.clip(s, 0.0, 1.0) * n
        i = min(int(position), n - 1)
        reste = position - i
        a, b = self.chemin[i], self.chemin[i + 1]
        return a + (b - a) * reste, b - a


class Mare:
    """Un marécage du JSON ("zones"), en 3D : ses salles et ses tunnels internes."""

    def __init__(self, donnees, salles):
        self.id = donnees["id"]
        self.nom = donnees.get("nom", "Marécage")
        self.capacite = int(donnees.get("capacite_max", 10))
        self.salles = salles
        for salle in salles:
            salle.marecage = self
        # Les tunnels dont les deux bouts sont dans le marécage
        self.tunnels = sorted({t for s in salles for t in s.tunnels
                               if t.depart in salles and t.arrive in salles}, key=lambda t: t.id)

    def distance(self, X, Y):
        """Distance au bord de l'eau (négative dans l'eau), pour une grille (X, Y)."""
        X, Y = np.asarray(X, dtype=float), np.asarray(Y, dtype=float)
        d = np.full(X.shape, np.inf)
        for salle in self.salles:
            np.minimum(d, np.hypot(X - salle.x, Y - salle.y) - (salle.rayon + MARGE_MARE_SALLE), out=d)
        for tunnel in self.tunnels:
            chemin = tunnel.chemin[:: max(1, len(tunnel.chemin) // 40)]
            np.minimum(d, _distance_au_chemin(X, Y, chemin) - MARGE_MARE_TUNNEL, out=d)
        return d

    def limites(self, marge=0.0):
        xs = [s.x for s in self.salles]
        ys = [s.y for s in self.salles]
        bord = max(s.rayon for s in self.salles) + MARGE_MARE_SALLE + marge
        return min(xs) - bord, max(xs) + bord, min(ys) - bord, max(ys) + bord


class Disposition:
    """Les salles et les tunnels du graphe, en mètres, prêts à être construits."""

    def __init__(self, donnees):
        noeuds = donnees["noeuds"]
        if not noeuds:
            raise ValueError("Le graphe ne contient aucune salle.")
        xs = [float(d["x"]) for d in noeuds]
        ys = [float(d["y"]) for d in noeuds]
        # Le centre du dessin devient l'origine de Blender
        self.centre_px = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)

        self.salles = []
        self.salles_par_id = {}
        for d in noeuds:
            x, y = self.vers_monde(float(d["x"]), float(d["y"]))
            salle = Salle(d, x, y)
            self.salles.append(salle)
            self.salles_par_id[salle.id] = salle

        self.tunnels = []
        self.tunnels_par_id = {}
        for d in donnees["aretes"]:
            depart = self.salles_par_id.get(d["depart"])
            arrive = self.salles_par_id.get(d["arrive"])
            if depart is None or arrive is None or depart is arrive:
                continue  # tunnel vers une salle supprimée : il disparaît
            tunnel = Tunnel(d, depart, arrive)
            self.tunnels.append(tunnel)
            self.tunnels_par_id[tunnel.id] = tunnel
            depart.tunnels.append(tunnel)
            arrive.tunnels.append(tunnel)

        self._dimensionner()
        for tunnel in self.tunnels:
            self._tracer(tunnel)

        # Les zones spéciales du JSON : seulement les marécages pour l'instant
        self.marecages = []
        for d in donnees.get("zones", []):
            salles = [self.salles_par_id[i] for i in d.get("noeuds", []) if i in self.salles_par_id]
            if d.get("type_zone") == "MARECAGE" and salles:
                self.marecages.append(Mare(d, salles))

    # Conversion entre les pixels de la carte et les mètres de Blender
    def vers_monde(self, x, y):
        cx, cy = self.centre_px
        return (x - cx) * ECHELLE, -(y - cy) * ECHELLE  # l'axe y de l'écran descend

    def vers_pixels(self, x, y):
        cx, cy = self.centre_px
        return x / ECHELLE + cx, -y / ECHELLE + cy

    def _dimensionner(self):
        points = np.array([[s.x, s.y] for s in self.salles])
        for i, salle in enumerate(self.salles):
            # La surface suit la capacité : le rayon suit sa racine carrée
            rayon = RAYON_SALLE * math.sqrt(max(salle.capacite, 5.0) / 50.0)
            if salle.type == "NID":
                rayon *= 1.3
            elif salle.type == "NOURRITURE":
                rayon *= 1.12
            if len(points) > 1:
                distances = np.hypot(*(points - points[i]).T)
                distances[i] = np.inf
                # Deux salles voisines ne se mélangent jamais
                rayon = min(rayon, 0.42 * float(distances.min()))
            salle.rayon = float(np.clip(rayon, 0.08, 0.6))

        for tunnel in self.tunnels:
            plus_petit = min(tunnel.depart.rayon, tunnel.arrive.rayon)
            # La largeur du chemin suit la "largeur", sans dépasser le fond des salles
            tunnel.demi_largeur = float(np.clip(DEMI_CHEMIN * tunnel.largeur, 0.035, 0.4 * plus_petit))

    def _tracer(self, tunnel):
        """Trace le chemin du tunnel. Sa longueur visible suit tunnel.longueur."""
        a, b = tunnel.depart.point, tunnel.arrive.point
        distance = float(np.hypot(*(b - a)))
        if distance < 1e-6:
            tunnel.chemin = np.array([a, b + 1e-4])
            return
        direction = (b - a) / distance
        normale = np.array([-direction[1], direction[0]])
        rng = np.random.default_rng(graine_de(tunnel.id))
        signe = rng.choice([-1.0, 1.0])

        t = np.linspace(0.0, 1.0, 160)
        # Une légère courbe naturelle, même pour un tunnel "droit"
        base = signe * 0.035 * distance * np.sin(np.pi * t)
        base += 0.012 * distance * rng.uniform(-1, 1) * np.sin(2 * np.pi * t)

        def points(amplitude, vagues):
            decalage = base + amplitude * np.sin(np.pi * vagues * t)
            return a + np.outer(t, b - a) + np.outer(decalage, normale)

        def longueur(p):
            return float(np.hypot(*np.diff(p, axis=0).T).sum())

        cible = tunnel.longueur * PIXELS_PAR_LONGUEUR * ECHELLE
        chemin = points(0.0, 1)
        if cible > longueur(chemin) * 1.01:
            # Le tunnel serpente : plus il est long, plus il fait de vagues
            vagues = int(np.clip(round((cible / distance - 1.0) * 5) + 1, 1, 6))
            bas, haut = 0.0, 2.0 * distance
            for _ in range(40):  # recherche par dichotomie de l'amplitude
                milieu = (bas + haut) / 2
                if longueur(points(signe * milieu, vagues)) < cible:
                    bas = milieu
                else:
                    haut = milieu
            chemin = points(signe * bas, vagues)

        tunnel.longueur_metres = longueur(chemin)
        # Points espacés régulièrement : une fourmi à 50 % est bien au milieu
        nombre = max(24, int(tunnel.longueur_metres / 0.015))
        cumul = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(chemin, axis=0).T))])
        reguliers = np.linspace(0.0, cumul[-1], nombre)
        tunnel.chemin = np.column_stack(
            [np.interp(reguliers, cumul, chemin[:, 0]), np.interp(reguliers, cumul, chemin[:, 1])]
        )

    def limites(self, marge=0.0):
        xs = [s.x - s.rayon for s in self.salles] + [s.x + s.rayon for s in self.salles]
        ys = [s.y - s.rayon for s in self.salles] + [s.y + s.rayon for s in self.salles]
        for tunnel in self.tunnels:
            xs += [float(tunnel.chemin[:, 0].min()), float(tunnel.chemin[:, 0].max())]
            ys += [float(tunnel.chemin[:, 1].min()), float(tunnel.chemin[:, 1].max())]
        return min(xs) - marge, max(xs) + marge, min(ys) - marge, max(ys) + marge


# ---------- Le relief du diorama ----------


def _distance_au_chemin(X, Y, chemin):
    """Distance de chaque point de la grille (X, Y) à une ligne brisée."""
    d = np.full(X.shape, np.inf)
    for a, b in zip(chemin[:-1], chemin[1:]):
        ab = b - a
        l2 = float(ab @ ab) or 1e-12
        t = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1]) / l2, 0.0, 1.0)
        np.minimum(d, np.hypot(X - a[0] - t * ab[0], Y - a[1] - t * ab[1]), out=d)
    return d


class Relief:
    """La surface du diorama : du sable qui ondule doucement, chemins et salles un peu creusés.

    La surface est une grille régulière. Pour chaque point on garde :
    - sa hauteur ;
    - "chemin" : 1 au fond d'un chemin ou d'une salle, 0 sur le sable autour ;
    - l'écart : la distance au bord creusé le plus proche (négative dedans),
      pour poser le décor sans boucher le passage des fourmis.
    """

    def __init__(self, dispo, qualite="NORMALE", graine=7):
        self.dispo = dispo
        self.bruit = Bruit(graine + 101)
        self.pas = pas = QUALITES.get(qualite, QUALITES["NORMALE"])
        x0, x1, y0, y1 = dispo.limites(BORD_DIORAMA)
        self.nx = int(math.ceil((x1 - x0) / pas)) + 1
        self.ny = int(math.ceil((y1 - y0) / pas)) + 1
        self.x0, self.y0 = x0, y0
        self.x1, self.y1 = x0 + (self.nx - 1) * pas, y0 + (self.ny - 1) * pas
        X, Y = np.meshgrid(x0 + pas * np.arange(self.nx), y0 + pas * np.arange(self.ny))
        self.X, self.Y = X, Y
        self.creux = np.zeros(X.shape)  # profondeur creusée
        self.fond = np.zeros(X.shape)  # 1 au fond d'un chemin ou d'une salle
        self.rebord = np.zeros(X.shape)  # petit bourrelet de sable au bord
        self.ecart_ = np.full(X.shape, 9.0)

        for tunnel in dispo.tunnels:
            chemin = np.vstack([tunnel.chemin[:: max(1, len(tunnel.chemin) // 60)], tunnel.chemin[-1:]])
            portee = tunnel.demi_largeur + tunnel.talus + 0.1
            zone = self._fenetre(chemin[:, 0].min() - portee, chemin[:, 0].max() + portee,
                                 chemin[:, 1].min() - portee, chemin[:, 1].max() + portee)
            d = _distance_au_chemin(X[zone], Y[zone], chemin)
            self._creuser(zone, d, tunnel.demi_largeur, tunnel.talus, PROFONDEUR_CHEMIN)
        for salle in dispo.salles:
            portee = salle.rayon + 0.1
            zone = self._fenetre(salle.x - portee, salle.x + portee, salle.y - portee, salle.y + portee)
            d = np.hypot(X[zone] - salle.x, Y[zone] - salle.y)
            self._creuser(zone, d, salle.rayon_fond, salle.rayon - salle.rayon_fond, salle.profondeur)

        # Pas de bourrelet au milieu d'un autre chemin
        self.rebord *= 1.0 - self.fond
        b = self.bruit
        dunes = 0.014 * b.fbm(X, Y, 0.9, 3) + 0.005 * b.fbm(X, Y, 4.0, 2)
        # Le fond des chemins est tassé par les fourmis : presque plat
        self.Z = dunes * (1.0 - 0.8 * self.fond) - self.creux + self.rebord

        # Le marécage : une cuvette douce remplie d'eau, du sable mouillé autour
        self.ecart_chemins_ = self.ecart_.copy()  # sans la mare : pour poser les nénuphars
        self.mouille = np.zeros(X.shape)
        for mare in dispo.marecages:
            zone = self._fenetre(*mare.limites(0.3))
            d = mare.distance(X[zone], Y[zone])
            part = lisse(0.06, -0.1, d)
            self.Z[zone] = self.Z[zone] * (1.0 - part) + np.minimum(self.Z[zone], FOND_MARE) * part
            np.maximum(self.mouille[zone], lisse(0.2, -0.02, d), out=self.mouille[zone])
            # Le décor (rochers, herbe...) reste hors de l'eau
            np.minimum(self.ecart_[zone], d - 0.02, out=self.ecart_[zone])

    def _fenetre(self, xmin, xmax, ymin, ymax):
        i0 = max(0, int((xmin - self.x0) / self.pas))
        i1 = min(self.nx, int((xmax - self.x0) / self.pas) + 2)
        j0 = max(0, int((ymin - self.y0) / self.pas))
        j1 = min(self.ny, int((ymax - self.y0) / self.pas) + 2)
        return np.s_[j0:j1, i0:i1]

    def _creuser(self, zone, d, plat, talus, profondeur):
        """Creuse un fond plat (d < plat) bordé d'une pente douce (jusqu'à plat + talus)."""
        part = lisse(plat + talus, plat, d)
        np.maximum(self.creux[zone], profondeur * part, out=self.creux[zone])
        np.maximum(self.fond[zone], part, out=self.fond[zone])
        bosse = 0.005 * np.exp(-(((d - plat - talus - 0.012) / 0.02) ** 2))
        np.maximum(self.rebord[zone], bosse, out=self.rebord[zone])
        np.minimum(self.ecart_[zone], d - plat - talus, out=self.ecart_[zone])

    # ----- Lire la surface en n'importe quel point -----

    def _lire(self, grille, x, y, dehors):
        fx = (np.asarray(x, dtype=float) - self.x0) / self.pas
        fy = (np.asarray(y, dtype=float) - self.y0) / self.pas
        loin = (fx < 0) | (fy < 0) | (fx > self.nx - 1) | (fy > self.ny - 1)
        i = np.clip(np.floor(fx).astype(int), 0, self.nx - 2)
        j = np.clip(np.floor(fy).astype(int), 0, self.ny - 2)
        tx, ty = np.clip(fx - i, 0, 1), np.clip(fy - j, 0, 1)
        haut = grille[j, i] * (1 - tx) + grille[j, i + 1] * tx
        bas = grille[j + 1, i] * (1 - tx) + grille[j + 1, i + 1] * tx
        valeur = haut * (1 - ty) + bas * ty
        return valeur if dehors is None else np.where(loin, dehors, valeur)

    def hauteur(self, x, y):
        return self._lire(self.Z, x, y, None)

    def ecart(self, x, y):
        """Distance au bord creusé le plus proche ; -1 hors du diorama."""
        return self._lire(self.ecart_, x, y, -1.0)

    def ecart_chemins(self, x, y):
        """Comme ecart(), mais sans tenir compte du marécage."""
        return self._lire(self.ecart_chemins_, x, y, -1.0)

    def distance_au_bord(self, x, y):
        """Distance au bord du diorama (négative dehors)."""
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        return np.minimum(np.minimum(x - self.x0, self.x1 - x), np.minimum(y - self.y0, self.y1 - y))

    def poser(self, xy, en_plus=0.0):
        """Ajoute la hauteur du sable à des points (n, 2)."""
        xy = np.asarray(xy, dtype=float).reshape(-1, 2)
        return np.column_stack([xy, self.hauteur(xy[:, 0], xy[:, 1]) + en_plus])

    def points(self, rng, nombre, marge, bord=0.05):
        """Des points au hasard sur le sable, à au moins "marge" des chemins et des salles."""
        trouves, total = [], 0
        for _ in range(60):
            lot = max(512, nombre * 4)
            x, y = rng.uniform(self.x0, self.x1, lot), rng.uniform(self.y0, self.y1, lot)
            garder = (self.ecart(x, y) > marge) & (self.distance_au_bord(x, y) > bord)
            trouves.append(np.column_stack([x[garder], y[garder]]))
            total += int(garder.sum())
            if total >= nombre:
                break
        return np.vstack(trouves)[:nombre] if trouves else np.zeros((0, 2))

    # ----- Les maillages -----

    def maillage(self):
        """Renvoie (sommets, quadrilatères, attributs) du dessus du diorama."""
        indices = np.arange(self.nx * self.ny).reshape(self.ny, self.nx)
        quads = np.column_stack([indices[:-1, :-1].ravel(), indices[:-1, 1:].ravel(),
                                 indices[1:, 1:].ravel(), indices[1:, :-1].ravel()])
        sommets = np.column_stack([self.X.ravel(), self.Y.ravel(), self.Z.ravel()])
        return sommets, quads, {"chemin": self.fond.ravel(), "rebord": (self.rebord / 0.005).ravel(),
                                "mouille": self.mouille.ravel()}

    def tranche(self):
        """Les quatre côtés du bloc de sable, coupés net jusqu'au socle."""
        nx, ny = self.nx, self.ny
        # Le tour du bord, dans le sens inverse des aiguilles d'une montre vu d'en haut
        tour = ([(0, i) for i in range(nx - 1)] + [(j, nx - 1) for j in range(ny - 1)]
                + [(ny - 1, i) for i in range(nx - 1, 0, -1)] + [(j, 0) for j in range(ny - 1, 0, -1)])
        j, i = np.array(tour).T
        haut = np.column_stack([self.X[j, i], self.Y[j, i], self.Z[j, i]])
        bas = haut.copy()
        bas[:, 2] = -EPAISSEUR_TERRE
        m = len(haut)
        k = np.arange(m)
        quads = np.column_stack([k, m + k, m + (k + 1) % m, (k + 1) % m])
        return np.vstack([haut, bas]), quads


# ---------- La prairie autour (facultative) ----------


class Monde:
    """La prairie autour du diorama (si on la demande) : plate près du socle, des collines au loin.

    Rien ne pousse sous le diorama : distance_diorama() le dit.
    """

    def __init__(self, dispo, qualite="NORMALE", graine=7):
        self.dispo = dispo
        self.bruit = Bruit(graine)
        self.pas = PAS_PRAIRIE.get(qualite, PAS_PRAIRIE["NORMALE"])
        self.x0, self.x1, self.y0, self.y1 = dispo.limites(0.3)  # le plateau plat
        largeur, hauteur = self.x1 - self.x0, self.y1 - self.y0
        # Une mare dans la prairie, à droite du plateau : (x, y, rayon x, rayon y, profondeur)
        self.mare = (self.x1 + MARGE_PLATE + 2.4, (self.y0 + self.y1) / 2 - 0.15 * hauteur,
                     1.5 + 0.05 * largeur, 1.05 + 0.04 * hauteur, 0.28)
        self.niveau_eau = -0.06

    # ----- Les formes du sol -----

    def distance_plateau(self, x, y):
        """Distance au rectangle du plateau (0 à l'intérieur)."""
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        dx = np.maximum(np.maximum(self.x0 - x, x - self.x1), 0.0)
        dy = np.maximum(np.maximum(self.y0 - y, y - self.y1), 0.0)
        return np.hypot(dx, dy)

    def dans_la_mare(self, x, y):
        """0 au milieu de la mare, 1 sur sa rive, plus loin au-delà."""
        mx, my, rx, ry, _ = self.mare
        return np.hypot((np.asarray(x) - mx) / rx, (np.asarray(y) - my) / ry)

    def hauteur(self, x, y):
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        b = self.bruit
        d = self.distance_plateau(x, y)
        # La prairie ondule doucement, mais seulement loin du plateau
        prairie = lisse(MARGE_PLATE, MARGE_PLATE + 3.0, d) * (
            0.09 * b.fbm(x, y, 0.32, 3) + 0.05 * b.fbm(x, y, 1.3, 2) + 0.06)
        # Les collines montent au loin et cachent le bord du monde
        collines = lisse(9.0, 48.0, d) ** 1.3 * (5.0 + 4.0 * b.fbm(x + 50.0, y, 0.03, 4))
        h = prairie + collines
        u = self.dans_la_mare(x, y)
        return h - self.mare[4] * lisse(1.35, 0.7, u)

    def _axe(self, a0, a1):
        """Coordonnées de la grille : fines près du plateau, de plus en plus espacées au loin."""
        dedans = np.arange(a0 - 5.0, a1 + 5.0 + 1e-9, self.pas)

        def dehors(depart, signe):
            points, pas, p = [], self.pas, depart
            while abs(p - depart) < RAYON_MONDE:
                pas *= 1.11
                p += signe * pas
                points.append(p)
            return points

        return np.concatenate([dehors(dedans[0], -1)[::-1], dedans, dehors(dedans[-1], 1)])

    def maillage(self):
        """Renvoie (sommets, quadrilatères, attributs) du sol."""
        xs, ys = self._axe(self.x0, self.x1), self._axe(self.y0, self.y1)
        X, Y = np.meshgrid(xs, ys)
        Z = self.hauteur(X, Y)
        nx, ny = len(xs), len(ys)
        indices = np.arange(nx * ny).reshape(ny, nx)
        quads = np.column_stack([indices[:-1, :-1].ravel(), indices[:-1, 1:].ravel(),
                                 indices[1:, 1:].ravel(), indices[1:, :-1].ravel()])
        sommets = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
        x, y = X.ravel(), Y.ravel()
        d = self.distance_plateau(x, y)
        b = self.bruit
        attributs = {
            # 1 sur le plateau (terre battue et mousse), 0 dans la prairie
            "clairiere": 1.0 - lisse(0.15, MARGE_PLATE + 0.6, d + 0.25 * b.fbm(x, y, 0.8, 2)),
            "herbe": self.herbe(x, y),
            "rive": lisse(1.7, 1.0, self.dans_la_mare(x, y)),
        }
        return sommets, quads, attributs

    def herbe(self, x, y):
        """Densité de l'herbe de 0 à 1 : nulle sur le plateau et dans l'eau, en touffes ailleurs."""
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        d = self.distance_plateau(x, y)
        u = self.dans_la_mare(x, y)
        return (lisse(0.3, 1.7, d) * (1.0 - lisse(18.0, 30.0, d)) * lisse(1.05, 1.3, u)
                * np.clip(0.55 + 0.9 * self.bruit.fbm(x + 9.0, y, 0.45, 3), 0.0, 1.0))

    # ----- Où est le diorama ? -----

    def distance_diorama(self, x, y):
        """Distance au diorama et à son socle (négative dessous)."""
        return self.distance_plateau(x, y) - (BORD_DIORAMA - 0.3 + DEBORD_SOCLE)

    def champs(self, x, y):
        """Tout ce qu'il faut savoir d'un point pour décider d'y poser quelque chose."""
        return {
            "x": x, "y": y,
            "diorama": self.distance_diorama(x, y),
            "plateau": self.distance_plateau(x, y),
            "mare": self.dans_la_mare(x, y),
            "herbe": self.herbe(x, y),
        }

    def points(self, rng, nombre, condition, zone, essais=60):
        """Tire au hasard des points de la zone (x0, x1, y0, y1) qui vérifient la condition."""
        x0, x1, y0, y1 = zone
        trouves, total = [], 0
        for _ in range(essais):
            lot = max(256, nombre * 4)
            x, y = rng.uniform(x0, x1, lot), rng.uniform(y0, y1, lot)
            garder = condition(self.champs(x, y))
            if garder.any():
                trouves.append(np.column_stack([x[garder], y[garder]]))
                total += int(garder.sum())
            if total >= nombre:
                break
        if not trouves:
            return np.zeros((0, 2))
        return np.vstack(trouves)[:nombre]

    def poser(self, xy, en_plus=0.0):
        """Ajoute la hauteur du sol à des points (n, 2)."""
        xy = np.asarray(xy, dtype=float).reshape(-1, 2)
        return np.column_stack([xy, self.hauteur(xy[:, 0], xy[:, 1]) + en_plus])
