"""Point d'entrée dans Blender : un panneau « Fourmilière » qui génère le diorama de la fourmilière.

Utilisation (voir aussi rendu_3d/LISEZMOI.md) :
  - Blender > onglet Scripting > Ouvrir ce fichier > Exécuter (Alt+P).
  - Ou en ligne de commande, depuis le dossier du projet :
        blender --python rendu_3d/blender_fourmiliere.py -- --generer
  - Le panneau apparaît dans la vue 3D : touche N > onglet « Fourmilière ».

À chaque génération, le code du projet (model/, simulation/) est relu : la 3D
suit donc toujours la dernière version de la simulation.
"""

import json
import math
import os
import sys
import tempfile
import time
import traceback
import uuid
from pathlib import Path

import bpy

NOM_RACINE = "Fourmilière 3D"
NOM_REPERES = "Graphe (repères)"
SOUS_COLLECTIONS = ("Diorama", "Décor", "Marécage", "Prairie", "Fourmis", "Acide", "Phéromones", "Lumières et caméras")


# ---------- Où est le projet ? ----------


def dossier_projet():
    candidats = []
    if "__file__" in globals():
        candidats.append(Path(__file__).resolve().parent.parent)
    for texte in bpy.data.texts:
        if texte.filepath.endswith("blender_fourmiliere.py"):
            candidats.append(Path(bpy.path.abspath(texte.filepath)).resolve().parent.parent)
    reglages = getattr(bpy.context.scene, "fourmiliere", None)
    if reglages is not None and reglages.dossier_projet:
        candidats.insert(0, Path(bpy.path.abspath(reglages.dossier_projet)))
    for dossier in candidats:
        if (dossier / "model" / "chargement.py").exists():
            return dossier
    raise FileNotFoundError(
        "Dossier du projet introuvable : indique-le dans le panneau Fourmilière."
    )


def _preparer_imports():
    """Relit le code du projet et du rendu 3D, même s'il a changé depuis le dernier clic."""
    dossier = str(dossier_projet())
    if dossier not in sys.path:
        sys.path.insert(0, dossier)
    for nom in list(sys.modules):
        if nom.split(".")[0] in ("model", "simulation", "rendu_3d"):
            del sys.modules[nom]


def fichier_par_defaut():
    dossier = dossier_projet()
    export = dossier / "rendu_3d" / "graphe_blender.json"
    return export if export.exists() else dossier / "data" / "graphe_grand.json"


# ---------- Lire le graphe depuis les repères modifiés à la main ----------


def _communs(obj, defauts):
    donnees = {}
    for cle, defaut in defauts.items():
        valeur = obj.get(cle, defaut)
        if hasattr(valeur, "to_dict"):
            valeur = valeur.to_dict()
        donnees[cle] = valeur
    return donnees


def lire_reperes():
    """Construit le dictionnaire du graphe d'après les repères de la scène."""
    from rendu_3d.geometrie import ECHELLE, PIXELS_PAR_LONGUEUR

    scene = bpy.context.scene
    centre = scene.get("fourmiliere_centre_px", (0.0, 0.0))
    cx, cy = float(centre[0]), float(centre[1])

    def vers_pixels(obj):
        x, y = obj.matrix_world.translation.x, obj.matrix_world.translation.y
        return x / ECHELLE + cx, -y / ECHELLE + cy

    # Trier par nom : l'original "Salle vide 1a2b" passe avant sa copie "... .001"
    objets = sorted(scene.objects, key=lambda o: o.name)
    noeuds, deja_vus, nouveaux, positions = [], set(), [], {}
    equipes = 0
    for obj in objets:
        if obj.get("fourmiliere") != "salle":
            continue
        d = _communs(obj, {
            "id": "", "type_salle": "VIDE", "capteur_acide": False, "taux_acide": 0.0,
            "accessibilite": "O", "capacite_max": 50, "taux_occupation": 0.0, "statut": "LIBRE",
        })
        d["capteur_acide"] = bool(d["capteur_acide"])
        if not d["id"] or d["id"] in deja_vus:
            d["id"] = str(uuid.uuid4())  # une salle dupliquée devient une nouvelle salle
            nouveaux.append(d["id"])
        deja_vus.add(d["id"])
        d["x"], d["y"] = (round(v, 2) for v in vers_pixels(obj))
        if d["type_salle"] == "NID":
            equipes += 1
            d["nom_equipe"] = obj.get("nom_equipe", f"Equipe {equipes}")
        if d["type_salle"] == "NOURRITURE":
            d["quantite"] = obj.get("quantite", 100)
        noeuds.append(d)
        positions[d["id"]] = (d["x"], d["y"])

    aretes, tunnels_vus, relies = [], set(), set()
    for obj in objets:
        if obj.get("fourmiliere") != "tunnel":
            continue
        depart, arrive = obj.get("depart"), obj.get("arrive")
        if depart not in positions or arrive not in positions or obj.get("id") in tunnels_vus:
            continue  # une de ses salles a été supprimée : le tunnel disparaît
        tunnels_vus.add(obj.get("id"))
        d = _communs(obj, {
            "id": str(uuid.uuid4()), "depart": depart, "arrive": arrive, "taux_acide": 0.0,
            "accessibilite": "O", "capacite_max": 20, "taux_occupation": 0.0, "statut": "LIBRE",
            "double_sens": True, "largeur": 1.0, "longueur": 1.0,
        })
        d["double_sens"] = bool(d["double_sens"])
        if obj.get("longueur_auto", True):
            d["longueur"] = round(math.dist(positions[depart], positions[arrive]) / PIXELS_PAR_LONGUEUR, 3)
        aretes.append(d)
        relies.update((depart, arrive))

    # Une nouvelle salle sans tunnel est reliée à ses deux voisines les plus proches
    for d in noeuds:
        if d["id"] in relies and d["id"] not in nouveaux:
            continue
        if any(a["depart"] == d["id"] or a["arrive"] == d["id"] for a in aretes):
            continue
        autres = sorted(
            (math.dist(positions[d["id"]], positions[o["id"]]), o["id"]) for o in noeuds if o is not d
        )
        for distance, voisin in autres[:2]:
            aretes.append({
                "id": str(uuid.uuid4()), "depart": d["id"], "arrive": voisin, "taux_acide": 0.0,
                "accessibilite": "O", "capacite_max": 20, "taux_occupation": 0.0,
                "statut": "LIBRE", "double_sens": True, "largeur": 1.0,
                "longueur": round(distance / PIXELS_PAR_LONGUEUR, 3),
            })
    # Les marécages ne sont pas des repères : on reprend ceux du dernier JSON généré,
    # sans les salles qui ont été supprimées
    ids = {d["id"] for d in noeuds}
    zones = []
    for zone in json.loads(scene.get("fourmiliere_zones", "[]")):
        zone = dict(zone, noeuds=[i for i in zone.get("noeuds", []) if i in ids])
        if zone["noeuds"]:
            zones.append(zone)
    return {"noeuds": noeuds, "aretes": aretes, "zones": zones}


# ---------- La génération ----------


def _collections():
    from rendu_3d.outils_blender import collection, vider_collection

    racine = collection(NOM_RACINE)
    # Les collections d'une ancienne version (terrain creusé...) disparaissent
    for enfant in list(racine.children):
        if enfant.name not in SOUS_COLLECTIONS and enfant.name != NOM_REPERES:
            vider_collection(enfant)
            bpy.data.collections.remove(enfant)
    return racine, {nom: collection(nom, racine) for nom in SOUS_COLLECTIONS}


def _supprimer_scene_par_defaut():
    """Retire le cube et la lampe d'un fichier neuf (pas les objets de l'utilisateur)."""
    cube = bpy.data.objects.get("Cube")
    if cube is not None and cube.type == "MESH" and len(cube.data.vertices) == 8:
        bpy.data.objects.remove(cube, do_unlink=True)
    lampe = bpy.data.objects.get("Light")
    if lampe is not None and lampe.type == "LIGHT":
        bpy.data.objects.remove(lampe, do_unlink=True)


def salles_acides_choisies(scene):
    return [str(i) for i in scene.get("fourmiliere_acide", [])]


def _lire_source(source, reglages):
    if source == "reperes":
        donnees = lire_reperes()
        chemin = os.path.join(tempfile.gettempdir(), "fourmiliere_reperes.json")
        with open(chemin, "w", encoding="utf-8") as fichier:
            json.dump(donnees, fichier)
    else:
        chemin = bpy.path.abspath(reglages.fichier) if reglages.fichier else str(fichier_par_defaut())
        with open(chemin, encoding="utf-8") as fichier:
            donnees = json.load(fichier)
    return chemin, donnees


def generer(source="json"):
    """source : "json" (le fichier choisi) ou "reperes" (le graphe modifié dans Blender)."""
    arreter_direct()
    debut = time.time()
    _preparer_imports()
    from rendu_3d import animation, construction, decor, geometrie, marecage_3d, outils_blender
    import numpy as np

    scene = bpy.context.scene
    reglages = scene.fourmiliere
    chemin, donnees = _lire_source(source, reglages)
    dispo = geometrie.Disposition(donnees)
    relief = geometrie.Relief(dispo, reglages.qualite, reglages.graine)
    # Le mode en direct refait exactement le même relief
    scene["fourmiliere_qualite"] = reglages.qualite
    scene["fourmiliere_graine"] = int(reglages.graine)
    scene["fourmiliere_centre_px"] = list(dispo.centre_px)
    scene["fourmiliere_json"] = chemin
    scene["fourmiliere_zones"] = json.dumps(donnees.get("zones", []))

    rapport = []
    try:
        # Importé ici : si le code du projet ne se charge pas (en cours d'écriture...),
        # le diorama est quand même construit, sans fourmis
        from rendu_3d import enregistrement

        enreg = enregistrement.enregistrer(
            chemin,
            duree=reglages.duree,
            images_par_seconde=reglages.images_par_seconde,
            vitesse=reglages.vitesse,
            effectifs=(reglages.exploratrices, reglages.pompiers, reglages.guerrieres),
            sources_acide=reglages.sources_acide,
            graine=reglages.graine,
            sources_imposees=salles_acides_choisies(scene),
        )
        rapport.append(enreg["resume"])
        if enreg["erreur"]:
            rapport.append("Erreur du projet : " + enreg["erreur"].strip().splitlines()[-1])
            print(enreg["erreur"])
    except Exception:
        enreg = None
        erreur = traceback.format_exc()
        print(erreur)
        rapport.append("Simulation impossible, plateau seul : " + erreur.strip().splitlines()[-1])
    nombre_images = enreg["nombre_images"] if enreg is not None else 1

    _supprimer_scene_par_defaut()
    racine, cols = _collections()
    for col in cols.values():
        outils_blender.vider_collection(col)
    reperes = outils_blender.collection(NOM_REPERES, racine)
    outils_blender.vider_collection(reperes)
    outils_blender.nettoyer_donnees_orphelines()

    rng = np.random.default_rng(reglages.graine)
    equipes = animation.numeros_equipes(dispo)
    construction.construire_diorama(relief, cols["Diorama"], table=not reglages.prairie)
    tas = construction.construire_salles(dispo, relief, cols["Diorama"], rng, equipes)
    construction.construire_sens_uniques(dispo, relief, cols["Diorama"])
    decor.construire_decor(dispo, relief, cols["Décor"], rng)
    eaux = marecage_3d.construire_marecage(dispo, relief, cols["Marécage"], rng)
    if reglages.prairie:
        from rendu_3d import nature

        monde = geometrie.Monde(dispo, reglages.qualite, reglages.graine)
        nature.construire_monde(monde, dispo, cols["Prairie"], rng, nombre_images)
        _poser_sous_le_diorama(cols["Prairie"])
    construction.creer_reperes(dispo, reperes)
    construction.construire_eclairage(dispo, relief, cols["Lumières et caméras"], reglages.prairie)
    pistes = animation.creer_pistes(dispo, relief, cols["Phéromones"])

    stats = []
    if enreg is not None:
        animation.animer_fourmis(enreg, dispo, relief, cols["Fourmis"])
        animation.animer_acide(enreg, dispo, relief, cols["Acide"])
        animation.animer_pheromones(enreg, pistes)
        animation.animer_nourriture(enreg, tas)
        animation.placer_cameras(enreg, dispo, cols["Fourmis"])
        stats = enreg["stats"]
        _animer_eaux(eaux, stats)
    # Les chiffres de chaque image, pour l'affichage (gardés dans le fichier .blend)
    scene["fourmiliere_stats"] = json.dumps(stats, separators=(",", ":"))
    _STATS_CACHE.clear()
    construction.regler_rendu(nombre_images, reglages.images_par_seconde)
    regler_tampon(scene)
    bpy.context.view_layer.update()
    scene.frame_set(min(scene.frame_end, int(nombre_images * 0.35) + 1))

    rapport.insert(0, f"{len(dispo.salles)} salles, {len(dispo.tunnels)} tunnels, "
                      f"{time.time() - debut:.1f} s")
    reglages.rapport = " | ".join(rapport)
    _vue_materiau()
    return reglages.rapport


def _animer_eaux(eaux, stats):
    """La couleur de l'eau de chaque marécage suit son remplissage, image par image."""
    from rendu_3d.outils_blender import cles_aux_changements, courbe

    for identifiant, eau in eaux.items():
        valeurs = []
        for image in stats:
            taux = [m[4] for m in image.get("marecages", []) if m[0] == identifiant]
            valeurs.append(taux[0] if taux else 0.0)
        if valeurs:
            images, cles = cles_aux_changements(valeurs, transition=8)
            courbe(eau, '["remplissage"]', 0, [i + 1 for i in images], cles)


def _poser_sous_le_diorama(col):
    """La prairie descend d'un cran : le socle du diorama est posé sur l'herbe."""
    from rendu_3d.geometrie import EPAISSEUR_TERRE, SOCLE
    from rendu_3d.outils_blender import PREFIXE

    niveau = bpy.data.objects.new(PREFIXE + "Niveau_prairie", None)
    col.objects.link(niveau)
    niveau.location.z = -(EPAISSEUR_TERRE + SOCLE)
    for obj in list(col.objects):
        if obj is not niveau and obj.parent is None:
            obj.parent = niveau


def _vue_materiau():
    """Affiche les matériaux dans la vue 3D."""
    ecran = bpy.context.screen
    if ecran is None:
        return
    for zone in ecran.areas:
        if zone.type == "VIEW_3D":
            for espace in zone.spaces:
                if espace.type == "VIEW_3D":
                    espace.shading.type = "MATERIAL"
                    espace.clip_end = 400


def enregistrer_json(chemin=None):
    """Écrit le graphe des repères dans un JSON que l'éditeur tkinter sait ouvrir."""
    _preparer_imports()
    donnees = lire_reperes()
    chemin = chemin or str(dossier_projet() / "rendu_3d" / "graphe_blender.json")
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(donnees, fichier, indent=2, ensure_ascii=False)
    return chemin


# ---------- Les chiffres de la simulation à l'écran ----------

_STATS_CACHE = {}


def stats_image(scene):
    """Les chiffres de la simulation pour l'image affichée (ou ceux du direct)."""
    if DIRECT is not None:
        return DIRECT.stats, True
    texte = scene.get("fourmiliere_stats", "")
    if not texte:
        return None, False
    cle = (scene.name, len(texte))
    if cle not in _STATS_CACHE:
        _STATS_CACHE.clear()
        _STATS_CACHE[cle] = json.loads(texte)
    liste = _STATS_CACHE[cle]
    if not liste:
        return None, False
    index = min(max(scene.frame_current - 1, 0), len(liste) - 1)
    return liste[index], False


def _textes():
    try:
        from rendu_3d.direct import ligne_unique, lignes_infos
    except ImportError:
        _preparer_imports()
        from rendu_3d.direct import ligne_unique, lignes_infos
    return ligne_unique, lignes_infos


def regler_tampon(scene):
    """Les chiffres de la simulation s'impriment en bas des images rendues."""
    rendu = scene.render
    for nom in ("use_stamp_date", "use_stamp_time", "use_stamp_render_time", "use_stamp_frame",
                "use_stamp_frame_range", "use_stamp_memory", "use_stamp_hostname", "use_stamp_camera",
                "use_stamp_lens", "use_stamp_scene", "use_stamp_marker", "use_stamp_filename",
                "use_stamp_sequencer_strip"):
        if hasattr(rendu, nom):
            setattr(rendu, nom, False)
    rendu.use_stamp_note = True
    rendu.use_stamp = scene.fourmiliere.infos_sur_rendu
    rendu.stamp_font_size = 22
    rendu.stamp_foreground = (1.0, 1.0, 1.0, 1.0)
    rendu.stamp_background = (0.0, 0.0, 0.0, 0.45)
    _mettre_a_jour_tampon(scene)


def _mettre_a_jour_tampon(scene):
    if not getattr(scene.render, "use_stamp_note", False):
        return
    stats, _ = stats_image(scene)
    ligne_unique, _ = _textes()
    scene.render.stamp_note_text = ligne_unique(stats) if stats else ""


@bpy.app.handlers.persistent
def fourmiliere_changement_image(scene, *_):
    try:
        if scene.get("fourmiliere_stats"):
            _mettre_a_jour_tampon(scene)
    except Exception:
        pass


def fourmiliere_dessiner_infos():
    """Écrit les chiffres de la simulation en haut à gauche de la vue 3D."""
    import blf

    contexte = bpy.context
    scene = contexte.scene
    if scene is None or not hasattr(scene, "fourmiliere") or not scene.fourmiliere.infos_dans_vue:
        return
    stats, en_direct = stats_image(scene)
    if not stats:
        return
    _, lignes_infos = _textes()
    region = contexte.region
    taille = 15
    police = 0
    blf.size(police, taille)
    y = region.height - 60
    for numero, ligne in enumerate(lignes_infos(stats, en_direct)):
        couleur = (1.0, 0.75, 0.3, 1.0) if numero == 4 else (1.0, 1.0, 1.0, 1.0)
        if numero == 0 and en_direct:
            couleur = (0.55, 1.0, 0.3, 1.0)
        blf.color(police, 0.0, 0.0, 0.0, 0.8)
        blf.position(police, 21, y - 1, 0)
        blf.draw(police, ligne)
        blf.color(police, *couleur)
        blf.position(police, 20, y, 0)
        blf.draw(police, ligne)
        y -= taille + 7


# ---------- Le mode en direct ----------

DIRECT = None


def arreter_direct():
    global DIRECT
    if DIRECT is not None:
        try:
            DIRECT.arreter()
        finally:
            DIRECT = None


def _redessiner():
    ecran = bpy.context.screen
    if ecran is None:
        return
    for zone in ecran.areas:
        if zone.type in ("VIEW_3D", "PROPERTIES"):
            zone.tag_redraw()


# ---------- Le panneau ----------


def _mettre_a_jour_reglage(self, context):
    _redessiner()
    if context.scene.get("fourmiliere_stats"):
        regler_tampon(context.scene)


class FourmiliereReglages(bpy.types.PropertyGroup):
    dossier_projet: bpy.props.StringProperty(
        name="Projet", subtype="DIR_PATH",
        description="Dossier qui contient main.py (rempli tout seul la plupart du temps)")
    fichier: bpy.props.StringProperty(
        name="Fichier", subtype="FILE_PATH",
        description="Vide : rendu_3d/graphe_blender.json s'il existe, sinon data/graphe_grand.json")
    duree: bpy.props.FloatProperty(name="Durée simulée (s)", default=90.0, min=5.0, max=1800.0)
    vitesse: bpy.props.FloatProperty(
        name="Accélération", default=1.0, min=0.1, max=20.0,
        description="Secondes de simulation par seconde de vidéo (et en direct). "
                    "1 = temps réel, comme la vitesse 1 de l'interface tkinter")
    images_par_seconde: bpy.props.IntProperty(name="Images par seconde", default=24, min=6, max=60)
    # Mêmes nombres par défaut que l'interface tkinter
    exploratrices: bpy.props.IntProperty(name="Exploratrices", default=10, min=0, max=200)
    pompiers: bpy.props.IntProperty(name="Pompiers", default=2, min=0, max=50)
    guerrieres: bpy.props.IntProperty(name="Guerrières", default=1, min=0, max=50)
    sources_acide: bpy.props.IntProperty(
        name="Acide loin des nids", default=0, min=0, max=20,
        description="Nombre de salles vides, les plus éloignées des nids, où l'on verse de l'acide "
                    "après 3 secondes (en plus des salles choisies à la main)")
    graine: bpy.props.IntProperty(name="Graine", default=7, description="Change le hasard")
    prairie: bpy.props.BoolProperty(
        name="Prairie et forêt autour", default=False,
        description="Pose le diorama dans l'herbe, avec des arbres, une mare et une forêt au loin "
                    "(plus lent). Sinon, il est posé sur une table, comme une maquette")
    qualite: bpy.props.EnumProperty(name="Finesse du relief", default="NORMALE", items=[
        ("BROUILLON", "Brouillon", "Rapide, peu détaillé"),
        ("NORMALE", "Normale", ""),
        ("FINE", "Fine", "Plus de détails, plus lent"),
    ])
    type_salle: bpy.props.EnumProperty(name="Nouvelle salle", items=[
        ("VIDE", "Salle vide", ""), ("NID", "Nid", ""), ("NOURRITURE", "Nourriture", ""),
    ])
    infos_dans_vue: bpy.props.BoolProperty(
        name="Chiffres dans la vue 3D", default=True, update=_mettre_a_jour_reglage,
        description="Affiche le temps, les fourmis vivantes, la nourriture et l'acide")
    infos_sur_rendu: bpy.props.BoolProperty(
        name="Chiffres sur les images rendues", default=True, update=_mettre_a_jour_reglage)
    rapport: bpy.props.StringProperty(name="Rapport", default="")


class FOURMILIERE_OT_generer(bpy.types.Operator):
    bl_idname = "fourmiliere.generer"
    bl_label = "Générer depuis le JSON"
    bl_description = "Construit le diorama de sable et son décor, puis rejoue la simulation du projet"
    bl_options = {"REGISTER", "UNDO"}

    source: bpy.props.StringProperty(default="json")

    def execute(self, context):
        try:
            rapport = generer(self.source)
        except Exception as erreur:
            traceback.print_exc()
            self.report({"ERROR"}, f"Échec : {erreur}")
            return {"CANCELLED"}
        self.report({"INFO"}, rapport)
        return {"FINISHED"}


class FOURMILIERE_OT_ajouter_salle(bpy.types.Operator):
    bl_idname = "fourmiliere.ajouter_salle"
    bl_label = "Ajouter une salle au curseur"
    bl_description = "Ajoute un repère de salle à l'emplacement du curseur 3D"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        type_salle = context.scene.fourmiliere.type_salle
        repere = bpy.data.objects.new(f"Salle {type_salle.lower()} nouvelle", None)
        col = bpy.data.collections.get(NOM_REPERES) or context.scene.collection
        col.objects.link(repere)
        repere.empty_display_type = "SPHERE"
        repere.empty_display_size = 0.25
        repere.location = context.scene.cursor.location
        repere.hide_render = True
        repere["fourmiliere"] = "salle"
        repere["id"] = str(uuid.uuid4())
        repere["type_salle"] = type_salle
        repere["capacite_max"] = 50
        if type_salle == "NOURRITURE":
            repere["quantite"] = 100
        self.report({"INFO"}, "Salle ajoutée : clique sur « Reconstruire depuis les repères »")
        return {"FINISHED"}


class FOURMILIERE_OT_enregistrer(bpy.types.Operator):
    bl_idname = "fourmiliere.enregistrer"
    bl_label = "Enregistrer le graphe en JSON"
    bl_description = "Écrit rendu_3d/graphe_blender.json, lisible par main.py et l'éditeur tkinter"

    def execute(self, context):
        try:
            chemin = enregistrer_json()
        except Exception as erreur:
            self.report({"ERROR"}, f"Échec : {erreur}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Graphe écrit dans {chemin}")
        return {"FINISHED"}


def _salles_selectionnees(context):
    """Les salles choisies : un repère du graphe, ou un morceau de nid ou de tas de graines."""
    ids = []
    for o in context.selected_objects:
        if o.get("fourmiliere") == "salle" and o.get("id"):
            ids.append(str(o["id"]))
        elif o.get("salle_graphe"):
            ids.append(str(o["salle_graphe"]))
    return list(dict.fromkeys(ids))  # sans doublon, dans l'ordre


class FOURMILIERE_OT_acide(bpy.types.Operator):
    bl_idname = "fourmiliere.acide"
    bl_label = "Verser de l'acide sur la sélection"
    bl_description = ("Sélectionne une ou plusieurs salles (leur repère, un nid ou un tas de graines). En direct, l'acide "
                      "tombe tout de suite. Sinon, il tombera après 3 s à la prochaine génération")
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        ids = _salles_selectionnees(context)
        if not ids:
            self.report({"WARNING"}, "Sélectionne d'abord une salle : clique sur le cercle de son repère")
            return {"CANCELLED"}
        if DIRECT is not None:
            nombre = DIRECT.verser_acide(ids)
            self.report({"INFO"}, f"Acide versé sur {nombre} salle(s)")
            _redessiner()
            return {"FINISHED"}
        scene = context.scene
        choisies = salles_acides_choisies(scene)
        scene["fourmiliere_acide"] = choisies + [i for i in ids if i not in choisies]
        self.report({"INFO"}, f"{len(scene['fourmiliere_acide'])} salle(s) recevront de l'acide : "
                              "clique sur Générer ou Reconstruire")
        return {"FINISHED"}


class FOURMILIERE_OT_acide_effacer(bpy.types.Operator):
    bl_idname = "fourmiliere.acide_effacer"
    bl_label = "Oublier les salles choisies"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        context.scene["fourmiliere_acide"] = []
        return {"FINISHED"}


class FOURMILIERE_OT_direct(bpy.types.Operator):
    bl_idname = "fourmiliere.direct"
    bl_label = "Lancer la simulation en direct"
    bl_description = ("Le MoteurSimulation du projet tourne dans Blender : les fourmis bougent en "
                      "temps réel. Échap ou le même bouton pour arrêter")

    _minuteur = None
    _dernier = 0.0

    def invoke(self, context, event):
        global DIRECT
        if DIRECT is not None:
            arreter_direct()
            _redessiner()
            return {"FINISHED"}
        scene = context.scene
        reglages = scene.fourmiliere
        chemin = scene.get("fourmiliere_json")
        if not chemin or not os.path.exists(chemin) or not any(
                o.name.startswith("FM_Fourmi_") for o in scene.objects):
            self.report({"WARNING"}, "Génère d'abord la fourmilière")
            return {"CANCELLED"}
        _preparer_imports()
        from rendu_3d.direct import SimulationDirecte

        with open(chemin, encoding="utf-8") as fichier:
            donnees = json.load(fichier)
        if context.screen is not None and context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        try:
            DIRECT = SimulationDirecte(
                chemin, donnees, (reglages.exploratrices, reglages.pompiers, reglages.guerrieres),
                reglages.vitesse, reglages.sources_acide, salles_acides_choisies(scene),
                scene.get("fourmiliere_qualite", reglages.qualite),
                scene.get("fourmiliere_graine", reglages.graine))
        except Exception as erreur:
            traceback.print_exc()
            self.report({"ERROR"}, f"Échec : {erreur}")
            return {"CANCELLED"}
        if len(DIRECT.fourmis_sim) != len(DIRECT.fourmis_3d):
            self.report({"WARNING"}, "Le nombre de fourmis a changé : régénère pour toutes les voir")
        gestionnaire = context.window_manager
        self._minuteur = gestionnaire.event_timer_add(1 / 30, window=context.window)
        self._dernier = time.perf_counter()
        gestionnaire.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if DIRECT is None or event.type == "ESC":
            arreter_direct()
            context.window_manager.event_timer_remove(self._minuteur)
            _redessiner()
            return {"CANCELLED"}
        if event.type == "TIMER":
            maintenant = time.perf_counter()
            ecoule = min(maintenant - self._dernier, 0.1)
            self._dernier = maintenant
            try:
                DIRECT.avancer(ecoule)
            except Exception:
                traceback.print_exc()
                arreter_direct()
            _redessiner()
        return {"PASS_THROUGH"}


class FOURMILIERE_PT_panneau(bpy.types.Panel):
    bl_label = "Fourmilière"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Fourmilière"

    def draw(self, context):
        r = context.scene.fourmiliere
        layout = self.layout

        boite = layout.box()
        boite.label(text="Graphe", icon="OUTLINER_DATA_EMPTY")
        boite.prop(r, "fichier")
        boite.operator("fourmiliere.generer", icon="FILE_REFRESH").source = "json"

        boite = layout.box()
        boite.label(text="Modifier à la main", icon="HAND")
        boite.label(text="Déplace, duplique (Maj+D) ou supprime")
        boite.label(text="les repères, puis reconstruis.")
        ligne = boite.row(align=True)
        ligne.prop(r, "type_salle", text="")
        ligne.operator("fourmiliere.ajouter_salle", text="", icon="ADD")
        operateur = boite.operator("fourmiliere.generer", text="Reconstruire depuis les repères",
                                   icon="MOD_BUILD")
        operateur.source = "reperes"
        boite.operator("fourmiliere.enregistrer", icon="EXPORT")

        boite = layout.box()
        boite.label(text="Acide", icon="OUTLINER_OB_FORCE_FIELD")
        boite.operator("fourmiliere.acide", icon="ADD")
        choisies = len(salles_acides_choisies(context.scene))
        if choisies:
            ligne = boite.row()
            ligne.label(text=f"{choisies} salle(s) choisie(s)")
            ligne.operator("fourmiliere.acide_effacer", text="", icon="X")
        boite.prop(r, "sources_acide")

        boite = layout.box()
        en_direct = DIRECT is not None
        boite.label(text="Simulation", icon="TIME")
        boite.operator("fourmiliere.direct", icon="PAUSE" if en_direct else "PLAY",
                       text="Arrêter le direct" if en_direct else "Lancer la simulation en direct",
                       depress=en_direct)
        colonne = boite.column(align=True)
        for nom in ("exploratrices", "pompiers", "guerrieres"):
            colonne.prop(r, nom)
        colonne = boite.column(align=True)
        for nom in ("duree", "vitesse", "images_par_seconde", "graine", "qualite"):
            colonne.prop(r, nom)
        boite.prop(r, "prairie")
        boite.prop(r, "infos_dans_vue")
        boite.prop(r, "infos_sur_rendu")
        boite.prop(r, "dossier_projet")

        if r.rapport:
            boite = layout.box()
            for morceau in r.rapport.split(" | "):
                boite.label(text=morceau[:90])


CLASSES = (FourmiliereReglages, FOURMILIERE_OT_generer, FOURMILIERE_OT_ajouter_salle,
           FOURMILIERE_OT_enregistrer, FOURMILIERE_OT_acide, FOURMILIERE_OT_acide_effacer,
           FOURMILIERE_OT_direct, FOURMILIERE_PT_panneau)

_DESSIN = []


def enregistrer_panneau():
    for cls in reversed(CLASSES):
        ancienne = getattr(bpy.types, cls.__name__, None)
        if ancienne is not None:
            try:
                bpy.utils.unregister_class(ancienne)
            except RuntimeError:
                pass
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.fourmiliere = bpy.props.PointerProperty(type=FourmiliereReglages)

    # Une seule copie des fonctions d'affichage, même si le script est relancé
    for liste in (bpy.app.handlers.frame_change_pre, bpy.app.handlers.render_pre):
        for fonction in list(liste):
            if getattr(fonction, "__name__", "") == "fourmiliere_changement_image":
                liste.remove(fonction)
        liste.append(fourmiliere_changement_image)
    ancien = bpy.app.driver_namespace.get("fourmiliere_dessin")
    if ancien is not None:
        try:
            bpy.types.SpaceView3D.draw_handler_remove(ancien, "WINDOW")
        except (ValueError, RuntimeError):
            pass
    bpy.app.driver_namespace["fourmiliere_dessin"] = bpy.types.SpaceView3D.draw_handler_add(
        fourmiliere_dessiner_infos, (), "WINDOW", "POST_PIXEL")

    reglages = bpy.context.scene.fourmiliere
    if not reglages.dossier_projet:
        try:
            reglages.dossier_projet = str(dossier_projet())
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    enregistrer_panneau()
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--generer" in arguments:
        print(generer("json"))
