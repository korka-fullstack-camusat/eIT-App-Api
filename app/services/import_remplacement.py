"""
Import « remplacement » du parc informatique depuis un fichier Excel au format
de l'export Matériels (Type, Marque, Modèle, N° Série, Adresse MAC, Référence,
N° PO, Statut, Date Acquisition, Assigné à, Business Line, Commentaire).

Le fichier devient la référence :
  - un matériel dont la Référence existe déjà est mis à jour (son historique
    d'attributions est conservé) ;
  - un matériel absent du fichier est supprimé (avec ses attributions et
    pièces jointes) ;
  - une ligne dont la Référence est inconnue crée un matériel.

Une attribution active est clôturée si le fichier indique un autre statut
qu'« Attribué » ou un autre bénéficiaire.
"""
import io
import re
import unicodedata
from datetime import date, datetime

from fastapi import HTTPException
from openpyxl import load_workbook
from sqlalchemy.orm import Session, joinedload

from ..models.attribution import Attribution, StatutAttribution, MotifRestitution
from ..models.licence import LicenceAttribution
from ..models.materiel import Materiel, TypeMateriel, StatutMateriel, EtatMateriel
from .file_storage import delete_upload


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]", "", s.upper())


TYPES = {
    "PCPORTABLE": "ORDINATEUR_PORTABLE", "LAPTOP": "ORDINATEUR_PORTABLE", "ORDINATEURPORTABLE": "ORDINATEUR_PORTABLE",
    "PCFIXE": "ORDINATEUR_FIXE", "PCBUREAU": "ORDINATEUR_FIXE", "DESKTOP": "ORDINATEUR_FIXE", "ORDINATEURFIXE": "ORDINATEUR_FIXE",
    "ECRAN": "ECRAN", "SOURIS": "SOURIS", "CLAVIER": "CLAVIER", "TELEPHONE": "TELEPHONE",
    "TABLETTE": "TABLETTE", "IMPRIMANTE": "IMPRIMANTE", "SWITCH": "SWITCH", "ROUTEUR": "ROUTEUR",
    "ONDULEUR": "ONDULEUR", "AP": "AP", "POINTDACCES": "AP", "SERVEUR": "SERVEUR",
    "PAREFEU": "PARE_FEU", "FIREWALL": "PARE_FEU", "CASQUE": "CASQUE", "AUTRE": "AUTRE",
}
STATUTS = {
    "DISPONIBLE": "DISPONIBLE", "ENSTOCK": "DISPONIBLE",
    "ATTRIBUE": "ATTRIBUE", "ENSERVICE": "ATTRIBUE",
    "MAINTENANCE": "MAINTENANCE", "ENMAINTENANCE": "MAINTENANCE",
    "ENPANNE": "EN_PANNE", "PANNE": "EN_PANNE",
    "REFORME": "REFORME", "HORSSERVICE": "HORS_SERVICE", "HS": "HORS_SERVICE",
    "VOLE": "VOLE", "PERDU": "VOLE",
}
COLONNES = {
    "TYPE": "type", "MARQUE": "marque", "MODELE": "modele", "NSERIE": "serie", "NUMEROSERIE": "serie",
    "ADRESSEMAC": "mac", "REFERENCE": "reference", "NPO": "po", "PO": "po", "STATUT": "statut",
    "DATEACQUISITION": "date", "ASSIGNEA": "assigne", "BUSINESSLINE": "bl", "COMMENTAIRE": "commentaire",
}
VALEURS_VIDES = {"", "NA", "NONE", "NAN", "N", "-"}


def _txt(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return None if _norm(s) in VALEURS_VIDES and len(s) <= 4 else s


def _po(v) -> str | None:
    s = _txt(v)
    if s is None:
        return None
    try:
        f = float(s)
        return str(int(f)) if f == int(f) else s
    except ValueError:
        return s


def _date(v) -> tuple[date | None, bool]:
    """Retourne (date, valide). Une valeur non vide illisible renvoie (None, False)."""
    if v is None or str(v).strip() == "":
        return None, True
    if isinstance(v, datetime):
        return v.date(), True
    if isinstance(v, date):
        return v, True
    s = str(v).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date(), True
        except ValueError:
            pass
    return None, False


def _split_nom(full: str | None) -> tuple[str | None, str | None]:
    """« Prénom(s) NOM » → (prénom, nom). « Warehouse Warehouse » → (Warehouse, Warehouse)."""
    if not full:
        return None, None
    mots = full.split()
    if len(mots) == 1:
        return None, mots[0]
    moitie = len(mots) // 2
    if len(mots) % 2 == 0 and mots[:moitie] == mots[moitie:]:
        part = " ".join(mots[:moitie])
        return part, part
    # NOM = derniers mots tout en majuscules ; sinon le dernier mot
    i = len(mots)
    while i > 1 and mots[i - 1].isupper() and any(c.isalpha() for c in mots[i - 1]):
        i -= 1
    if i == len(mots):
        i = len(mots) - 1
    return " ".join(mots[:i]), " ".join(mots[i:])


def _same_person(a: Attribution, prenom: str | None, nom: str | None) -> bool:
    return _norm(f"{a.employee_prenom or ''}{a.employee_nom or ''}") == _norm(f"{prenom or ''}{nom or ''}")


def parse_fichier(content: bytes) -> tuple[list[dict], list[dict], list[dict]]:
    """Retourne (lignes, erreurs bloquantes, avertissements)."""
    try:
        ws = load_workbook(io.BytesIO(content), data_only=True).active
    except Exception:
        raise HTTPException(400, "Fichier Excel illisible.")

    header_row, cols = None, {}
    for r_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=15, values_only=True), start=1):
        mapped = {COLONNES[_norm(v)]: i for i, v in enumerate(row) if v is not None and _norm(v) in COLONNES}
        if "reference" in mapped and "type" in mapped:
            header_row, cols = r_idx, mapped
            break
    if header_row is None:
        raise HTTPException(400, "En-têtes introuvables : le fichier doit contenir au moins les colonnes « Type » et « Référence ».")

    lignes, erreurs, avertissements = [], [], []
    vus_ref, vus_serie = {}, {}
    for n, row in enumerate(ws.iter_rows(min_row=header_row + 1, values_only=True), start=header_row + 1):
        get = lambda k: row[cols[k]] if k in cols and cols[k] < len(row) else None  # noqa: E731
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        ref = _txt(get("reference"))
        type_val = TYPES.get(_norm(get("type")))
        statut_raw = get("statut")
        statut_val = STATUTS.get(_norm(statut_raw)) if _txt(statut_raw) else "DISPONIBLE"
        marque = _txt(get("marque"))
        if not ref:
            erreurs.append({"ligne": n, "message": "Référence manquante"}); continue
        if ref.upper() in vus_ref:
            erreurs.append({"ligne": n, "message": f"Référence {ref} en double (déjà ligne {vus_ref[ref.upper()]})"}); continue
        vus_ref[ref.upper()] = n
        if not type_val:
            erreurs.append({"ligne": n, "message": f"Type inconnu : « {get('type')} »"}); continue
        if not statut_val:
            erreurs.append({"ligne": n, "message": f"Statut inconnu : « {statut_raw} »"}); continue
        if not marque:
            erreurs.append({"ligne": n, "message": "Marque manquante"}); continue
        serie = _txt(get("serie"))
        if serie:
            if serie.upper() in vus_serie:
                erreurs.append({"ligne": n, "message": f"N° de série {serie} en double (déjà ligne {vus_serie[serie.upper()]})"}); continue
            vus_serie[serie.upper()] = n
        d, ok = _date(get("date"))
        if not ok:
            avertissements.append({"ligne": n, "message": f"{ref} : date d'acquisition illisible « {get('date')} », laissée vide"})
        assigne = _txt(get("assigne"))
        prenom, nom = _split_nom(assigne)
        if assigne and statut_val not in ("ATTRIBUE", "EN_PANNE", "MAINTENANCE"):
            avertissements.append({"ligne": n, "message": f"{ref} : statut « {statut_raw} » mais assigné à {assigne} (bénéficiaire conservé)"})
        lignes.append({
            "ligne": n, "reference": ref, "type_materiel": type_val, "marque": marque,
            "modele": _txt(get("modele")) or "", "numero_serie": serie, "adresse_mac": _txt(get("mac")),
            "numero_bon_cmd": _po(get("po")), "statut": statut_val, "date_acquisition": d,
            "beneficiaire_prenom": prenom, "beneficiaire_nom": nom,
            "business_line": _txt(get("bl")), "commentaire": _txt(get("commentaire")),
        })
    return lignes, erreurs, avertissements


CHAMPS = ["type_materiel", "marque", "modele", "numero_serie", "adresse_mac", "numero_bon_cmd",
          "statut", "date_acquisition", "beneficiaire_prenom", "beneficiaire_nom", "business_line", "commentaire"]


def appliquer(db: Session, lignes: list[dict], dry_run: bool) -> dict:
    existants = db.query(Materiel).options(joinedload(Materiel.attributions)).all()
    par_ref = {(m.reference or "").strip().upper(): m for m in existants if m.reference}
    refs_fichier = {l["reference"].upper() for l in lignes}
    a_supprimer = [m for m in existants if (m.reference or "").strip().upper() not in refs_fichier]
    a_maj = [par_ref[l["reference"].upper()] for l in lignes if l["reference"].upper() in par_ref]

    rapport = {
        "total_fichier": len(lignes), "crees": 0, "mis_a_jour": 0, "supprimes": len(a_supprimer),
        "attributions_supprimees": sum(len(m.attributions) for m in a_supprimer),
        "attributions_cloturees": 0, "dry_run": dry_run,
        "supprimes_apercu": [f"{m.reference or '(sans réf.)'} — {m.marque} {m.modele or ''}".strip() for m in a_supprimer[:30]],
    }
    fichiers_a_effacer: list[tuple[str, str]] = []

    # 1. Suppression des matériels absents du fichier
    for m in a_supprimer:
        for a in m.attributions:
            if a.fichier_decharge:
                fichiers_a_effacer.append((a.fichier_decharge, "decharges"))
            db.delete(a)
        for champ, kind in (("fichier_rebut", "rebut"), ("fichier_perte", "perte")):
            if getattr(m, champ):
                fichiers_a_effacer.append((getattr(m, champ), kind))
        db.query(LicenceAttribution).filter(LicenceAttribution.materiel_id == m.id).update({"materiel_id": None})
        db.delete(m)
    db.flush()

    # 2. Libère les n° de série (contrainte d'unicité) avant de les réaffecter
    for m in a_maj:
        m.numero_serie = None
    db.flush()

    # 3. Mise à jour / création
    today = date.today()
    for l in lignes:
        m = par_ref.get(l["reference"].upper())
        if m is None:
            m = Materiel(reference=l["reference"], etat=EtatMateriel.BON)
            db.add(m)
            rapport["crees"] += 1
        else:
            rapport["mis_a_jour"] += 1
            for a in m.attributions:
                if a.statut != StatutAttribution.ACTIVE:
                    continue
                if l["statut"] != "ATTRIBUE" or not _same_person(a, l["beneficiaire_prenom"], l["beneficiaire_nom"]):
                    a.statut = StatutAttribution.CLOTUREE
                    a.date_restitution = today
                    a.motif_restitution = MotifRestitution.AUTRE
                    a.notes_restitution = "Clôturée par l'import de remplacement du parc"
                    rapport["attributions_cloturees"] += 1
        for champ in CHAMPS:
            val = l[champ]
            if champ == "type_materiel":
                val = TypeMateriel(val)
            elif champ == "statut":
                val = StatutMateriel(val)
            setattr(m, champ, val)
    db.flush()

    if dry_run:
        db.rollback()
    else:
        db.commit()
        for stored, kind in fichiers_a_effacer:
            delete_upload(stored, kind)
    return rapport
