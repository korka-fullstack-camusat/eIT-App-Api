"""
Édition manuelle du Suivi Licences (onglets Kaspersky, Microsoft 365, Adobe,
Power BI) : création, modification (dont dates d'expiration / renouvellement)
et suppression, en complément de l'import du fichier Excel.

Routes : POST   /api/licences/edition/{entite}
         PATCH  /api/licences/edition/{entite}/{id}
         DELETE /api/licences/edition/{entite}/{id}
"""
from datetime import date

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models.licence_fichier import (
    LicenceKaspersky, KasperskyMachine,
    LicenceM365Compte, LicenceM365Membre,
    LicenceAdobe, LicencePowerBI,
)
from ..models.user import User
from ..services.auth_service import require_editor

router = APIRouter(prefix="/api/licences/edition", tags=["Licences (édition)"])

# entité → (modèle, champs éditables {nom: type}, champs obligatoires, (champ parent, modèle parent))
ENTITES = {
    "kaspersky": (LicenceKaspersky, {
        "numero": int, "produit": str, "code_activation": str, "nb_machines": int,
        "date_debut": date, "date_expiration": date,
    }, ("produit", "code_activation"), None),
    "kaspersky-machines": (KasperskyMachine, {
        "numero": int, "machine": str, "code_activation": str, "date_expiration": date, "statut": str,
    }, ("machine", "code_activation"), ("code_activation", LicenceKaspersky)),
    "m365": (LicenceM365Compte, {
        "numero": int, "produit": str, "compte_organisateur": str, "email_organisateur": str,
        "nb_utilisateurs": int, "places_libres": int,
        "date_debut": date, "dernier_renouvellement": date, "date_expiration": date,
    }, ("produit", "compte_organisateur"), None),
    "m365-membres": (LicenceM365Membre, {
        "numero": int, "nom": str, "email": str, "role": str, "compte_organisateur": str,
    }, ("nom", "compte_organisateur"), ("compte_organisateur", LicenceM365Compte)),
    "adobe": (LicenceAdobe, {
        "numero": int, "produit": str, "utilisateur": str, "email_compte": str, "fournisseur": str,
        "date_activation": date, "dernier_renouvellement": date, "date_expiration": date,
    }, ("produit",), None),
    "powerbi": (LicencePowerBI, {
        "numero": int, "produit": str, "utilisateur": str, "compte_powerbi": str, "fournisseur": str,
        "date_activation": date, "dernier_renouvellement": date, "date_expiration": date,
    }, ("produit",), None),
}

LIBELLES = {
    "produit": "Produit", "code_activation": "Code d'activation", "machine": "Machine",
    "compte_organisateur": "Compte organisateur", "nom": "Nom",
}


def _entite(nom: str):
    if nom not in ENTITES:
        raise HTTPException(404, "Type de licence inconnu")
    return ENTITES[nom]


def _convertir(champs: dict, data: dict) -> dict:
    """Ne garde que les champs éditables et convertit les valeurs ('' → None)."""
    out = {}
    for k, v in data.items():
        if k not in champs:
            continue
        if v is None or (isinstance(v, str) and v.strip() == ""):
            out[k] = None
            continue
        typ = champs[k]
        try:
            if typ is int:
                out[k] = int(v)
            elif typ is date:
                out[k] = date.fromisoformat(str(v)[:10])
            else:
                out[k] = str(v).strip()
        except (ValueError, TypeError):
            raise HTTPException(400, f"Valeur invalide pour « {k} » : {v}")
    return out


def _verifier(db: Session, obj, obligatoires, parent):
    for k in obligatoires:
        if not getattr(obj, k):
            raise HTTPException(400, f"Le champ « {LIBELLES.get(k, k)} » est obligatoire")
    if parent:
        champ, modele = parent
        if not db.query(modele).filter(getattr(modele, champ) == getattr(obj, champ)).first():
            raise HTTPException(400, f"{LIBELLES.get(champ, champ)} inconnu : {getattr(obj, champ)}")


def _commit(db: Session):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "Cette valeur existe déjà (code d'activation ou compte organisateur en double)")


@router.post("/{entite}", status_code=201)
def creer(entite: str, data: dict = Body(...), db: Session = Depends(get_db), _: User = Depends(require_editor)):
    modele, champs, obligatoires, parent = _entite(entite)
    obj = modele(**_convertir(champs, data))
    _verifier(db, obj, obligatoires, parent)
    db.add(obj)
    _commit(db)
    db.refresh(obj)
    return obj


@router.patch("/{entite}/{obj_id}")
def modifier(entite: str, obj_id: int, data: dict = Body(...), db: Session = Depends(get_db), _: User = Depends(require_editor)):
    modele, champs, obligatoires, parent = _entite(entite)
    obj = db.query(modele).filter(modele.id == obj_id).first()
    if not obj:
        raise HTTPException(404, "Élément introuvable")
    valeurs = _convertir(champs, data)

    # Clé d'un parent (code d'activation / compte organisateur) : doit rester unique.
    # Les machines / membres suivent grâce aux clés étrangères ON UPDATE CASCADE.
    for cle in ("code_activation", "compte_organisateur"):
        if parent is None and cle in valeurs and valeurs[cle] and valeurs[cle] != getattr(obj, cle, None):
            if db.query(modele).filter(getattr(modele, cle) == valeurs[cle], modele.id != obj.id).first():
                raise HTTPException(400, f"{LIBELLES[cle]} « {valeurs[cle]} » déjà utilisé")

    for k, v in valeurs.items():
        setattr(obj, k, v)
    _verifier(db, obj, obligatoires, parent)
    _commit(db)
    db.refresh(obj)
    return obj


@router.delete("/{entite}/{obj_id}", status_code=204)
def supprimer(entite: str, obj_id: int, db: Session = Depends(get_db), _: User = Depends(require_editor)):
    modele, *_rest = _entite(entite)
    obj = db.query(modele).filter(modele.id == obj_id).first()
    if not obj:
        raise HTTPException(404, "Élément introuvable")
    db.delete(obj)  # machines / membres supprimés en cascade
    _commit(db)
