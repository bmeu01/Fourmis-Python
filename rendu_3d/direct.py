"""Le mode « en direct » : le MoteurSimulation du projet tourne dans Blender.

Comme dans la fenêtre tkinter, le moteur avance à chaque instant et la 3D lit
le graphe pour se mettre à jour : les fourmis bougent, l'acide se propage, les
phéromones s'allument et les tas de graines rétrécissent. On peut verser de
l'acide sur une salle pendant que la simulation tourne.

Les animations enregistrées sont mises de côté pendant le direct, puis remises
en place à l'arrêt.
"""

import math

import bpy

from rendu_3d import animation, fourmis_debout, marecage_3d
from rendu_3d.enregistrement import choisir_sources, creer_moteur, etat_de, pheromones, statistiques
from rendu_3d.geometrie import Disposition, Relief
from rendu_3d.outils_blender import PREFIXE

MOMENT_ACIDE = 3.0  # secondes de simulation avant de verser l'acide des sources


class SimulationDirecte:
    def __init__(self, chemin_json, donnees, effectifs, vitesse, sources_acide, sources_imposees,
                 qualite="NORMALE", graine=7):
        from model.chargement import charger_json

        self.dispo = Disposition(donnees)
        self.relief = Relief(self.dispo, qualite, graine)  # le même sable que celui de la génération
        self.graph, _ = charger_json(chemin_json)
        self.moteur = creer_moteur(self.graph, effectifs)
        self.moteur.start_sim()
        self.sources = choisir_sources(self.graph, sources_acide, sources_imposees)
        self.acide_verse = False
        self.vitesse = vitesse
        self.temps = 0.0
        self.quantite_depart = sum(getattr(n, "quantite", 0) for n in self.graph.noeuds if hasattr(n, "quantite"))
        self.stats = statistiques(self.graph, 0.0, self.quantite_depart)
        self.noeuds_par_id = {str(n.id): n for n in self.graph.noeuds}

        objets = bpy.data.objects
        self.fourmis_3d = sorted((o for o in objets if o.name.startswith(PREFIXE + "Fourmi_")
                                  and "graine" in o), key=lambda o: o.name)
        self.fourmis_sim = list(self.graph.fourmis)  # même ordre que l'enregistrement
        self.poses = [animation.Pose(i) for i in range(len(self.fourmis_3d))]
        self.derniers = [None] * len(self.fourmis_3d)  # pour faire avancer les pas
        self.nuages = {o["id_graphe"]: o for o in objets if o.name.startswith(PREFIXE + "Acide_") and "id_graphe" in o}
        self.pistes = {o["id_graphe"]: o for o in objets if o.name.startswith(PREFIXE + "Piste_") and "id_graphe" in o}
        self.tas = {o["id_graphe"]: o for o in objets if o.name.startswith(PREFIXE + "Nourriture_") and "id_graphe" in o}
        self.eaux = {o["zone_id"]: o for o in objets if o.name.startswith(PREFIXE + "Eau_") and "zone_id" in o}
        self.col_acide = bpy.data.collections.get("Acide") or bpy.context.scene.collection
        self.crees = []
        self.actions = []
        self._mettre_animations_de_cote()
        self.mettre_a_jour()

    # ----- Les animations enregistrées -----

    def _mettre_animations_de_cote(self):
        a_figer = list(self.fourmis_3d) + list(self.nuages.values()) + list(self.pistes.values())
        a_figer += list(self.tas.values()) + list(self.eaux.values())
        for fourmi in self.fourmis_3d:
            graine = bpy.data.objects.get(fourmi["graine"])
            if graine is not None:
                a_figer.append(graine)
        for nuage in self.nuages.values():
            lueur = bpy.data.objects.get(nuage.get("lueur", ""))
            if lueur is not None:
                a_figer.append(lueur.data)
        for bloc in a_figer:
            donnees = bloc.animation_data
            if donnees is not None and donnees.action is not None:
                self.actions.append((bloc, donnees.action))
                donnees.action = None

    def arreter(self):
        for bloc in self.crees:
            if isinstance(bloc, bpy.types.Object) and bloc.name in bpy.data.objects:
                donnees = bloc.data
                bpy.data.objects.remove(bloc, do_unlink=True)
                if isinstance(donnees, bpy.types.Light) and donnees.users == 0:
                    bpy.data.lights.remove(donnees)
        for bloc, action in self.actions:
            try:
                bloc.animation_data.action = action
            except (ReferenceError, AttributeError):
                pass
        scene = bpy.context.scene
        scene.frame_set(scene.frame_current)

    # ----- Le temps -----

    def avancer(self, secondes_reelles):
        pas = secondes_reelles * self.vitesse
        if not self.acide_verse and self.temps >= MOMENT_ACIDE:
            for source in self.sources:
                self.graph.poser_acide(source)
            self.acide_verse = True
        self.moteur.tick(pas)
        self.temps += pas
        self.mettre_a_jour()

    def verser_acide(self, ids):
        """Verse de l'acide sur les salles choisies, tout de suite."""
        touchees = 0
        for identifiant in ids:
            noeud = self.noeuds_par_id.get(str(identifiant))
            if noeud is not None:
                self.graph.poser_acide(noeud)
                touchees += 1
        self.mettre_a_jour()
        return touchees

    # ----- La 3D lit le graphe -----

    def mettre_a_jour(self):
        presentes = set(self.graph.fourmis)
        for numero, (obj, pose, fourmi) in enumerate(zip(self.fourmis_3d, self.poses, self.fourmis_sim)):
            etat = etat_de(fourmi) if fourmi in presentes else None
            x, y, cap, visible, vivante, porte = pose.placer(etat, self.dispo)
            sable = float(self.relief.hauteur(x, y))
            obj.location = (x, y, sable + animation.Z_FOURMI + (0.0 if vivante else fourmis_debout.HAUTEUR_MORTE))
            obj.rotation_euler = (0.0, 0.0 if vivante else -math.pi / 2, cap)
            obj.scale = (1.0,) * 3 if visible else (0.0,) * 3
            # Les jambes et les bras suivent la distance parcourue
            avant = self.derniers[numero]
            pas = min(math.dist(avant, (x, y)), 0.03) if avant is not None and visible else 0.0
            self.derniers[numero] = (x, y)
            obj["pas"] = obj.get("pas", 0.0) + pas / fourmis_debout.FOULEE * 2 * math.pi
            en_marche = 1.0 if pas > 1e-4 and vivante else 0.0
            obj["marche"] = 0.75 * obj.get("marche", 0.0) + 0.25 * en_marche
            obj.update_tag()
            graine = bpy.data.objects.get(obj["graine"])
            if graine is not None:
                graine.scale = (1.0 if porte else 0.0,) * 3
        for obj in self.fourmis_3d[len(self.fourmis_sim):]:
            obj.scale = (0.0,) * 3  # plus de fourmis en 3D que dans la simulation

        for noeud in self.graph.noeuds:
            self._acide(str(noeud.id), noeud.taux_acide, salle=True)
            tas = self.tas.get(str(noeud.id))
            if tas is not None and hasattr(noeud, "quantite"):
                depart = float(tas.get("quantite_depart", getattr(noeud, "quantite_initiale", 1)) or 1)
                part = math.sqrt(min(max(noeud.quantite / depart, 0.0), 1.0))
                tas.scale = (part,) * 3
        for arete in self.graph.aretes:
            self._acide(str(arete.id), arete.taux_acide, salle=False)
            piste = self.pistes.get(str(arete.id))
            if piste is not None:
                piste["ph_nourriture"], piste["ph_deplacement"] = pheromones(arete)
                piste.update_tag()
        self.stats = statistiques(self.graph, self.temps, self.quantite_depart)
        for identifiant, _nom, _n, _cap, taux in self.stats.get("marecages", []):
            eau = self.eaux.get(identifiant)
            if eau is not None:
                marecage_3d.regler_eau(eau, taux)

    def _acide(self, identifiant, taux, salle):
        nuage = self.nuages.get(identifiant)
        if nuage is None:
            if taux <= 0:
                return
            # Première fois que l'acide touche ce lieu : on crée son nuage
            if salle:
                lieu = self.dispo.salles_par_id.get(identifiant)
                nuage = animation.creer_nuage_salle(lieu, self.col_acide, self.relief) if lieu else None
            else:
                lieu = self.dispo.tunnels_par_id.get(identifiant)
                nuage = animation.creer_nuage_tunnel(lieu, self.col_acide, self.relief) if lieu else None
            if nuage is None:
                return
            self.nuages[identifiant] = nuage
            self.crees.append(nuage)
            lueur = bpy.data.objects.get(nuage.get("lueur", ""))
            if lueur is not None:
                self.crees.append(lueur)
        animation.regler_nuage(nuage, max(0.0, float(taux)))


def lignes_infos(stats, en_direct=False):
    """Le texte affiché par-dessus la vue 3D et sur les images rendues."""
    if not stats:
        return []
    par_type = stats.get("par_type", {})
    titre = "EN DIRECT — " if en_direct else ""
    return [
        f"{titre}MoteurSimulation du projet   t = {stats['t']:.1f} s",
        f"Fourmis vivantes : {stats['vivantes']}   (exploratrices {par_type.get('EXPLORATRICE', 0)}, "
        f"pompiers {par_type.get('POMPIER', 0)}, guerrières {par_type.get('GUERRIERE', 0)})",
        f"Graines transportées : {stats['portent']}   Nourriture restante : "
        f"{stats['nourriture']:.0f} / {stats['nourriture_depart']:.0f}",
        f"Acide : {stats['salles_acides']} salles, {stats['tunnels_acides']} tunnels   "
        f"(taux max {stats['acide_max'] * 100:.0f} %)",
        "Traces dorées : phéromones vers la nourriture   ·   bleues : exploration",
    ] + [_texte_marecage(m) for m in stats.get("marecages", [])]


def _texte_marecage(marecage):
    _id, nom, nombre, capacite, taux = marecage
    if taux >= 1:
        alerte = "   PLEIN !"
    elif taux >= 0.75:
        alerte = "   bientôt plein !"
    else:
        alerte = ""
    return f"{nom} : {nombre} / {capacite} fourmis{alerte}"



def ligne_unique(stats):
    """Le même texte sur une seule ligne (pour le tampon des images rendues)."""
    if not stats:
        return ""
    par_type = stats.get("par_type", {})
    return (f"t = {stats['t']:.0f} s  ·  {stats['vivantes']} fourmis  ·  "
            f"{stats['portent']} graines portées  ·  nourriture {stats['nourriture']:.0f}/"
            f"{stats['nourriture_depart']:.0f}  ·  acide : {stats['salles_acides']} salles, "
            f"{stats['tunnels_acides']} tunnels"
            + "".join(f"  ·  {_texte_marecage(m)}" for m in stats.get("marecages", [])))

