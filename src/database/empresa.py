# src/database/empresa.py
from django.db.models import Q
import pandas as pd

EMPRESAS_SUCURSAL = ["Chargon", "DLG", "DHG"]
EMPRESAS_CATEGORIA = ["Chargon", "DLG", "DHG", "Todas"]

_EMPRESAS_CANONICAS = {e.lower(): e for e in EMPRESAS_SUCURSAL}


def inferir_empresa_por_nombre(nombre_sucursal: str) -> str:
    nombre = str(nombre_sucursal or "").strip().lower()
    if "dlg" in nombre:
        return "DLG"
    if "dhg" in nombre:
        return "DHG"
    return "Chargon"


def normalizar_empresa(valor, nombre_sucursal: str = "") -> str:
    txt = str(valor or "").strip().lower()
    if txt in _EMPRESAS_CANONICAS:
        return _EMPRESAS_CANONICAS[txt]
    return inferir_empresa_por_nombre(nombre_sucursal)


def obtener_empresa_sucursal(id_sucursal=None, nombre_sucursal: str = "") -> str:
    from comercial.models import Sucursal

    suc = None
    if id_sucursal not in (None, "", 0, "0"):
        try:
            suc = Sucursal.objects.filter(id_sucursal=int(float(id_sucursal))).first()
        except (TypeError, ValueError):
            suc = None
    if suc is None and str(nombre_sucursal or "").strip():
        suc = Sucursal.objects.filter(nombre_sucursal__iexact=str(nombre_sucursal).strip()).first()

    if suc is not None:
        return normalizar_empresa(suc.empresa, suc.nombre_sucursal)
    return inferir_empresa_por_nombre(nombre_sucursal)


def obtener_empresa_usuario(id_usuario) -> str:
    from comercial.models import UserProfile

    if id_usuario in (None, "", 0, "0"):
        return "Chargon"
    try:
        profile = UserProfile.objects.filter(id_usuario=int(float(id_usuario))).first()
    except (TypeError, ValueError):
        profile = None

    if profile is not None and profile.id_sucursal:
        return obtener_empresa_sucursal(id_sucursal=profile.id_sucursal)
    return "Chargon"


def mapa_nombre_sucursal_a_empresa() -> dict:
    from comercial.models import Sucursal

    return {
        str(s.nombre_sucursal or "").strip().lower(): normalizar_empresa(s.empresa, s.nombre_sucursal)
        for s in Sucursal.objects.all()
    }


def mapa_id_sucursal_a_empresa() -> dict:
    from comercial.models import Sucursal

    return {
        int(s.id_sucursal): normalizar_empresa(s.empresa, s.nombre_sucursal)
        for s in Sucursal.objects.all()
    }


def empresa_tiene_concursos(empresa: str) -> bool:
    return normalizar_empresa(empresa) != "DLG"


def empresa_tiene_rebanadoras(empresa: str) -> bool:
    return normalizar_empresa(empresa) != "DLG"


def obtener_sku_campos_empresa(empresa: str) -> list:
    emp = normalizar_empresa(empresa)
    if emp == "DLG":
        return [
            ("Clts_Con_1_SKU", "¿Promedio de SKUs activados en Coca Cola?"),
            ("Clts_Con_2_SKU", "¿Promedio de SKUs activados en Queso?"),
            ("Clts_Con_Mas_3_SKU", "¿Promedio de SKUs activados en Aceites?"),
            ("Clts_Con_4_SKU", "¿Promedio de SKUs activados en Chardeli?"),
        ]
    if emp == "DHG":
        return [
            ("Clts_Con_1_SKU", "¿Promedio de SKUs activados en Lucha?"),
            ("Clts_Con_2_SKU", "¿Promedio de SKUs activados en Mortadela?"),
            ("Clts_Con_Mas_3_SKU", "¿Promedio de SKUs activados en Queso?"),
            ("Clts_Con_4_SKU", "¿Promedio de SKUs activados en Coca Cola?"),
        ]
    return [
        ("Clts_Con_1_SKU", "¿Promedio de SKUs activados en Lucha?"),
        ("Clts_Con_2_SKU", "¿Promedio de SKUs activados en Mortadela?"),
        ("Clts_Con_Mas_3_SKU", "¿Promedio de SKUs activados en Queso?"),
    ]


def filtrar_categorias_por_empresa(qs, empresa: str):
    emp = normalizar_empresa(empresa)
    if emp == "DLG":
        return qs.filter(Q(empresa__iexact="DLG") | Q(empresa__iexact="Todas"))
    if emp == "DHG":
        return qs.filter(
            Q(empresa__in=["Chargon", "DHG", "Todas", ""])
            | Q(empresa__isnull=True)
            | (Q(empresa__iexact="DLG") & Q(nombre_categoria__icontains="coca"))
        )
    return qs.filter(Q(empresa__in=["Chargon", "Todas", ""]) | Q(empresa__isnull=True))


def mapear_empresa_en_df(df: pd.DataFrame, df_sucursales=None, col_sucursal: str = "Sucursal") -> pd.DataFrame:
    df_out = df.copy()
    if df_out.empty:
        if "Empresa" not in df_out.columns:
            df_out["Empresa"] = pd.Series(dtype="object")
        return df_out

    mapa = {}
    if df_sucursales is not None and not df_sucursales.empty and "Nombre_Sucursal" in df_sucursales.columns:
        for _, row in df_sucursales.iterrows():
            nom = str(row.get("Nombre_Sucursal", "")).strip().lower()
            if nom:
                mapa[nom] = normalizar_empresa(row.get("Empresa", ""), nom)

    if col_sucursal in df_out.columns:
        def _resolver(nom_suc):
            nom_clean = str(nom_suc or "").strip().lower()
            if nom_clean in mapa:
                return mapa[nom_clean]
            return inferir_empresa_por_nombre(nom_clean)

        df_out["Empresa"] = df_out[col_sucursal].apply(_resolver)
    elif "Empresa" in df_out.columns:
        df_out["Empresa"] = df_out["Empresa"].apply(normalizar_empresa)
    else:
        df_out["Empresa"] = "Chargon"
    return df_out
