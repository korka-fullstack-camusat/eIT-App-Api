from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional
from ..models.materiel import TypeMateriel, EtatMateriel, StatutMateriel


class MaterielBase(BaseModel):
    type_materiel:    TypeMateriel
    marque:           str
    modele:           Optional[str] = ""
    numero_serie:     Optional[str] = None
    adresse_mac:      Optional[str] = None
    reference:        Optional[str] = None
    numero_bon_cmd:   Optional[str] = None
    projet:           Optional[str] = None
    beneficiaire_matricule: Optional[str] = None
    beneficiaire_nom:       Optional[str] = None
    beneficiaire_prenom:    Optional[str] = None
    etat:             EtatMateriel = EtatMateriel.BON
    date_acquisition: Optional[date] = None
    description:      Optional[str] = None
    commentaire:      Optional[str] = None
    business_line:    Optional[str] = None


class MaterielCreate(MaterielBase):
    pass


class MaterielUpdate(BaseModel):
    type_materiel:    Optional[TypeMateriel] = None
    marque:           Optional[str] = None
    modele:           Optional[str] = None
    numero_serie:     Optional[str] = None
    adresse_mac:      Optional[str] = None
    reference:        Optional[str] = None
    numero_bon_cmd:   Optional[str] = None
    projet:           Optional[str] = None
    beneficiaire_matricule: Optional[str] = None
    beneficiaire_nom:       Optional[str] = None
    beneficiaire_prenom:    Optional[str] = None
    etat:             Optional[EtatMateriel] = None
    statut:           Optional[StatutMateriel] = None
    date_acquisition: Optional[date] = None
    description:      Optional[str] = None
    commentaire:      Optional[str] = None
    business_line:    Optional[str] = None


class AttributionActiveInfo(BaseModel):
    employee_nom:       str
    employee_prenom:    Optional[str] = None
    employee_matricule: Optional[str] = None
    employee_service:   Optional[str] = None
    employee_poste:     Optional[str] = None
    employee_business_line: Optional[str] = None

    class Config:
        from_attributes = True


class MaterielOut(MaterielBase):
    id:                 int
    statut:             StatutMateriel
    created_at:         datetime
    adresse_mac:        Optional[str] = None
    attribution_active: Optional[AttributionActiveInfo] = None
    fichier_rebut_nom:  Optional[str] = None
    fichier_perte_nom:  Optional[str] = None

    class Config:
        from_attributes = True
