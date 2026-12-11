"""
Client HTTP vers l'API externe Camusat eRh.
Authentification par api_key en query param.
"""
import httpx
from typing import Optional
from ..config import settings


def _map_employee(raw: dict) -> dict:
    """Normalise un employé de l'API externe vers notre format interne."""
    return {
        "id":           raw.get("id", 0),
        "nom":          raw.get("nom", ""),
        "prenom":       raw.get("prenom", ""),
        "matricule":    str(raw.get("matricule", "")),
        "service":      raw.get("service"),
        "fonction":     raw.get("fonction"),
        "email":        raw.get("email"),
        "status":       raw.get("status"),
        "type_contrat": raw.get("type_contrat"),
        "business_line": raw.get("business_line"),
        "manager":      raw.get("manager"),
    }


class ErhClient:
    @property
    def _base(self) -> str:
        return settings.erh_external_api_url.rstrip("/") + "/"

    @property
    def _key(self) -> str:
        return settings.erh_api_key

    async def get_employees(
        self,
        search: str = "",
        status: str = "ACTIVE",
        service: str = "",
        page_size: int = 50,
    ) -> list[dict]:
        params: dict = {"api_key": self._key, "page_size": page_size}
        if search:
            params["search"] = search
        if status:
            params["status"] = status
        if service:
            params["service"] = service

        async with httpx.AsyncClient(timeout=15) as client:
            res = await client.get(self._base, params=params)
            res.raise_for_status()
            data = res.json()

        employees = data.get("results", data) if isinstance(data, dict) else data
        return [_map_employee(e) for e in employees]

    async def get_employee(self, employee_id: int) -> Optional[dict]:
        """Récupère un employé par son id Django (PK)."""
        url = f"{self._base}{employee_id}/"
        async with httpx.AsyncClient(timeout=15) as client:
            res = await client.get(url, params={"api_key": self._key})
            if res.status_code == 404:
                return None
            res.raise_for_status()
            return _map_employee(res.json())


erh_client = ErhClient()


def _norm_matricule(m) -> str:
    return str(m or "").strip().lstrip("0").upper()


def business_lines_par_matricule(max_pages: int = 40) -> dict[str, str]:
    """
    Récupère (synchrone) la Business Line de tous les employés eRh, indexée par
    matricule normalisé. En cas d'indisponibilité de l'API, retourne ce qui a
    pu être lu (éventuellement un dict vide) sans lever d'exception.
    """
    result: dict[str, str] = {}
    url = erh_client._base
    params: dict | None = {"api_key": settings.erh_api_key, "page_size": 500}
    try:
        with httpx.Client(timeout=20) as client:
            for _ in range(max_pages):
                res = client.get(url, params=params)
                res.raise_for_status()
                data = res.json()
                employees = data.get("results", []) if isinstance(data, dict) else data
                for e in employees:
                    bl = e.get("business_line")
                    mat = _norm_matricule(e.get("matricule"))
                    if mat and bl:
                        result[mat] = str(bl)
                nxt = data.get("next") if isinstance(data, dict) else None
                if not nxt:
                    break
                url, params = nxt, None  # l'URL "next" contient déjà les paramètres
                if "api_key=" not in url:
                    params = {"api_key": settings.erh_api_key}
    except Exception as e:  # API eRh indisponible : on exporte sans
        print(f"[WARN] Business Line eRh indisponible : {e}")
    return result
