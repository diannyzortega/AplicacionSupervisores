# src/views/configuracion.py
import streamlit as st
import pandas as pd
import plotly.express as px
from src.database.queries import cargar_tabla_cached, actualizar_tabla_excel
from src.database.empresa import (
    EMPRESAS_SUCURSAL,
    normalizar_empresa,
    obtener_sucursales_usuario,
    parsear_ids_sucursales,
)

def show_configuracion():
    st.title("⚙️ Control de Estructura Comercial")
    st.markdown("<p style='color: #A0AAB2;'></p>", unsafe_allow_html=True)
    st.write("---")

    # Cargar tablas de base de datos
    tb_sucursales = cargar_tabla_cached("T_Sucursales")
    tb_regiones = cargar_tabla_cached("T_Regiones")
    tb_usuarios = cargar_tabla_cached("T_Usuarios")
    tb_rol = cargar_tabla_cached("T_Rol")
    tb_asesores = cargar_tabla_cached("T_Asesores")
    tb_categorias = cargar_tabla_cached("T_Categorias")
    
    # Crear tb_sucursales_completa combinando sucursales y regiones
    if not tb_sucursales.empty and not tb_regiones.empty:
        tb_sucursales_completa = tb_sucursales.merge(tb_regiones, on="ID_Region", how="left")
    else:
        tb_sucursales_completa = tb_sucursales.copy()

    # =========================================================
    # SECCIÓN: "MENU DE CONFIGURACION DE ADMIN"
    # =========================================================
    # 1. CONTROL DE NAVEGACIÓN Y MENSAJES ENTRE RERUNS
    if "pestaña_activa" not in st.session_state:
        st.session_state["pestaña_activa"] = 0
    if "mensaje_exito" not in st.session_state:
        st.session_state["mensaje_exito"] = None

    # Guardar temporalmente el mensaje para renderizarlo localmente en la pestaña correcta
    mensaje_local = st.session_state.get("mensaje_exito")
    pestaña_activa_local = st.session_state.get("pestaña_activa", 0)

    # Inicializamos las pestañas
    pestana_config = st.tabs(
        ["🏢 Estructura Geográfica", "👤 Alta de Supervisores", "🏃 Alta de Personal y Categorías", "🔍 Visor y Edición de Datos"]
    )
    
    # ==========================================
    # PESTAÑA 0: SUCURSALES
    # ==========================================
    with pestana_config[0]:
        st.subheader("Registrar Nueva Sucursal")
        siguiente_id_sucursal = int(tb_sucursales["ID_Sucursal"].max() + 1) if not tb_sucursales.empty else 101
        
        with st.form("F_Suc", clear_on_submit=True):
            nom_s = st.text_input("Nombre Sucursal:")
            r_padre = st.selectbox("Región destino:", tb_regiones["Nombre_Region"].tolist() if not tb_regiones.empty else [])
            emp_s = st.selectbox("Empresa / Unidad de Negocio:", EMPRESAS_SUCURSAL)
            
            if st.form_submit_button("Guardar Sucursal"):
                if nom_s.strip() == "": 
                    st.error("❌ El nombre de la sucursal no puede estar vacío.")
                else:
                    id_r_sel = tb_regiones[tb_regiones["Nombre_Region"] == r_padre].iloc[0]["ID_Region"]
                    nueva_suc_df = pd.DataFrame([{"ID_Sucursal": siguiente_id_sucursal, "Nombre_Sucursal": nom_s.strip(), "ID_Region": id_r_sel, "Empresa": emp_s}])
                    
                    # Guardamos estados antes de actualizar (actualizar_tabla_excel hace rerun)
                    msg = f"🏢 ¡Excelente! Sucursal '{nom_s.strip()}' ({emp_s}) registrada correctamente."
                    st.session_state["mensaje_exito"] = msg
                    st.session_state["pestaña_activa"] = 0
                    st.toast(msg, icon="🏢")
                    actualizar_tabla_excel(pd.concat([tb_sucursales, nueva_suc_df], ignore_index=True), "T_Sucursales")
                    
        if mensaje_local and pestaña_activa_local == 0:
            st.success(mensaje_local)
            st.session_state["mensaje_exito"] = None

                    
    # ==========================================
    # PESTAÑA 1: SUPERVISORES
    # ==========================================
    with pestana_config[1]:
        st.subheader("Crear Cuenta para Coordinador o Supervisor")
        with st.form("Form_Sup", clear_on_submit=True):
            nombre_real = st.text_input("Nombre Completo:")
            username = st.text_input("Usuario:")
            password = st.text_input("Contraseña:", type="password")
            tipo_p = st.selectbox("Cargo:", ["Coordinador Regional", "Supervisor de Sucursal"])
            reg_asig = st.selectbox("Región Asignada:", ["Todas"] + tb_regiones["Nombre_Region"].tolist() if not tb_regiones.empty else ["Todas"])
            suc_asig = st.selectbox("Sucursal Principal (Solo Supervisores):", tb_sucursales_completa["Nombre_Sucursal"].tolist() if not tb_sucursales_completa.empty else [])
            opciones_extra_alta = [
                f"{int(r['ID_Sucursal'])} - {r['Nombre_Sucursal']} ({normalizar_empresa(r.get('Empresa', ''), r['Nombre_Sucursal'])})"
                for _, r in tb_sucursales_completa.iterrows()
            ] if not tb_sucursales_completa.empty else []
            sucs_extra_asig = st.multiselect(
                "Sucursales Adicionales (Opcional — si supervisa más de una):",
                options=opciones_extra_alta,
                key="ms_sucs_extra_alta",
            )
            st.caption("ℹ️ Los supervisores heredan automáticamente la Empresa (Chargon, DLG o DHG) configurada en su Sucursal activa.")
            
            if st.form_submit_button("Registrar Usuario"):
                if tipo_p == "Supervisor de Sucursal":
                    suc_match = tb_sucursales_completa[tb_sucursales_completa["Nombre_Sucursal"] == suc_asig]
                    id_s_sel = int(suc_match.iloc[0]["ID_Sucursal"]) if not suc_match.empty else 0
                    if reg_asig == "Todas":
                        id_r_sel = int(suc_match.iloc[0]["ID_Region"]) if not suc_match.empty else 0
                    else:
                        id_r_sel = int(tb_regiones[tb_regiones["Nombre_Region"] == reg_asig].iloc[0]["ID_Region"])
                    extra_ids = []
                    for opt in sucs_extra_asig:
                        try:
                            eid = int(opt.split(" - ")[0].strip())
                            if eid != id_s_sel and eid not in extra_ids:
                                extra_ids.append(eid)
                        except (TypeError, ValueError):
                            pass
                    sucs_extra_str = ",".join(str(x) for x in extra_ids)
                else:
                    id_s_sel = 0
                    sucs_extra_str = ""
                    id_r_sel = 0 if reg_asig == "Todas" else int(tb_regiones[tb_regiones["Nombre_Region"] == reg_asig].iloc[0]["ID_Region"])
                id_rol_sel = 3 if tipo_p == "Supervisor de Sucursal" else 2
                nuevo_id = int(tb_usuarios["ID_Usuario"].max() + 1) if not tb_usuarios.empty else 1
                nuevo_u = pd.DataFrame([{
                    "ID_Usuario": nuevo_id,
                    "Nombre": nombre_real,
                    "User": username,
                    "Clave": password,
                    "ID_Rol": id_rol_sel,
                    "ID_Region": id_r_sel,
                    "ID_Sucursal": id_s_sel,
                    "Sucursales_Extra": sucs_extra_str,
                }])
                
                # Guardamos estados antes de actualizar (actualizar_tabla_excel hace rerun)
                msg = f"👤 ¡Usuario '{username}' creado con éxito!"
                st.session_state["mensaje_exito"] = msg
                st.session_state["pestaña_activa"] = 1
                st.toast(msg, icon="👤")
                actualizar_tabla_excel(pd.concat([tb_usuarios, nuevo_u], ignore_index=True), "T_Usuarios")
                
        if mensaje_local and pestaña_activa_local == 1:
            st.success(mensaje_local)
            st.session_state["mensaje_exito"] = None

                
    # ==========================================
    # PESTAÑA 2: ALTA DE PERSONAL
    # ==========================================
    with pestana_config[2]:
        st.subheader("🏃 Vincular Asesor Comercial")
        tb_sups = tb_usuarios[tb_usuarios["ID_Rol"] == 3].copy()
        if not tb_sups.empty and not tb_sucursales_completa.empty:
            tb_sups = tb_sups.merge(tb_sucursales_completa, on="ID_Sucursal", how="left")
            tb_sups["Visualizacion"] = tb_sups["Nombre"] + " (" + tb_sups["Nombre_Sucursal"].fillna("Sin Sucursal") + ")"
            sup_asignado = st.selectbox("Supervisor Responsable:", tb_sups["Visualizacion"].tolist(), key="sb_sup_alta_ase")
            id_sup_sel = int(tb_sups[tb_sups["Visualizacion"] == sup_asignado].iloc[0]["ID_Usuario"])
            sucs_del_sup = obtener_sucursales_usuario(id_sup_sel)
            
            with st.form("Form_Asesores", clear_on_submit=True):
                id_asesor_nuevo = st.text_input("Código de Ruta / ID Asesor:", placeholder="Ej: R011, M005, 101").strip().upper()
                nom_asesor = st.text_input("Nombre del Asesor Comercial:").strip()
                if len(sucs_del_sup) > 1:
                    opciones_suc_ase = [f"{s['id_sucursal']} - {s['nombre_sucursal']} ({s['empresa']})" for s in sucs_del_sup]
                    suc_ase_sel = st.selectbox("Sucursal del Asesor:", opciones_suc_ase)
                    id_suc_ase_sel = int(suc_ase_sel.split(" - ")[0].strip())
                elif len(sucs_del_sup) == 1:
                    id_suc_ase_sel = int(sucs_del_sup[0]["id_sucursal"])
                    st.caption(f"📍 Sucursal asignada automáticamente: **{sucs_del_sup[0]['nombre_sucursal']} ({sucs_del_sup[0]['empresa']})**")
                else:
                    id_suc_ase_sel = None
                
                if st.form_submit_button("💾 Vincular Asesor"):
                    if id_asesor_nuevo == "" or nom_asesor == "":
                        st.error("⚠️ El Código de Ruta (ID_Asesor) y el Nombre son estrictamente obligatorios.")
                    elif not tb_asesores.empty and "ID_Asesor" in tb_asesores.columns and id_asesor_nuevo in tb_asesores["ID_Asesor"].astype(str).str.strip().str.upper().values:
                        st.error(f"❌ El código de ruta **{id_asesor_nuevo}** ya existe en el sistema. Intente con otra.")
                    else:
                        nuevo_a = pd.DataFrame([{
                            "ID_Asesor": id_asesor_nuevo, 
                            "Nombre_Asesor": nom_asesor, 
                            "ID_Usuario": id_sup_sel,
                            "ID_Sucursal": id_suc_ase_sel,
                        }])
                        
                        columnas_deseadas = ["ID_Asesor", "Nombre_Asesor", "ID_Usuario", "ID_Sucursal"]
                        if not tb_asesores.empty:
                            tb_asesores_filtrada = tb_asesores[[col for col in columnas_deseadas if col in tb_asesores.columns]]
                        else:
                            tb_asesores_filtrada = pd.DataFrame(columns=columnas_deseadas)
                        
                        df_final_asesores = pd.concat([tb_asesores_filtrada, nuevo_a], ignore_index=True)
                        df_final_asesores = df_final_asesores.reindex(columns=columnas_deseadas)
                        
                        st.session_state["mensaje_exito"] = f"🏃 ¡Asesor '{nom_asesor}' (Ruta: {id_asesor_nuevo}) vinculado con éxito!"
                        st.session_state["pestaña_activa"] = 2
                        st.cache_data.clear()
                        actualizar_tabla_excel(df_final_asesores, "T_Asesores")
        else:
            st.info("Debe dar de alta supervisores primero.")
            
        if mensaje_local and pestaña_activa_local == 2:
            st.success(mensaje_local)
            st.session_state["mensaje_exito"] = None
                            



    # ==========================================
    # PESTAÑA 3: VISOR Y EDICIÓN
    # ==========================================
    with pestana_config[3]:
        st.markdown("### 🔍 Panel de Modificación de Datos")
        sub_tabs = st.tabs(["🏢 Sucursales Registradas", "👤 Usuarios del Sistema", "🏃 Asesores por Supervisor"])
        
        with sub_tabs[0]:
            if not tb_sucursales_completa.empty:
                df_suc_visualizacion = tb_sucursales_completa.copy()
                if "Empresa" not in df_suc_visualizacion.columns:
                    df_suc_visualizacion["Empresa"] = df_suc_visualizacion["Nombre_Sucursal"].apply(lambda x: normalizar_empresa("", x))
                else:
                    df_suc_visualizacion["Empresa"] = df_suc_visualizacion.apply(
                        lambda r: normalizar_empresa(r.get("Empresa", ""), r.get("Nombre_Sucursal", "")), axis=1
                    )
                df_suc_visualizacion = df_suc_visualizacion[["ID_Sucursal", "Nombre_Sucursal", "Nombre_Region", "Empresa"]].copy()
            else:
                df_suc_visualizacion = pd.DataFrame()
            edicion_suc_visual = st.data_editor(
                df_suc_visualizacion, use_container_width=True, hide_index=True, key="editor_suc",
                column_config={
                    "Nombre_Region": st.column_config.SelectboxColumn("Región", options=tb_regiones["Nombre_Region"].tolist(), required=True),
                    "Empresa": st.column_config.SelectboxColumn("Empresa", options=EMPRESAS_SUCURSAL, required=True),
                }
            )
            if st.button("💾 Guardar Cambios en Sucursales"):
                maestro_regiones = cargar_tabla_cached("T_Regiones")
                maestro_usuarios_db = cargar_tabla_cached("T_Usuarios")
                df_final_sucursales = edicion_suc_visual.merge(maestro_regiones, on="Nombre_Region", how="left")[["ID_Sucursal", "Nombre_Sucursal", "ID_Region", "Empresa"]]
                df_final_sucursales["ID_Region"] = df_final_sucursales["ID_Region"].fillna(0).astype(int)
                df_final_sucursales["ID_Sucursal"] = df_final_sucursales["ID_Sucursal"].astype(int)
                df_final_sucursales["Empresa"] = df_final_sucursales.apply(
                    lambda r: normalizar_empresa(r.get("Empresa", ""), r.get("Nombre_Sucursal", "")), axis=1
                )
                
                mapeo_suc_a_region_nueva = dict(zip(df_final_sucursales["ID_Sucursal"], df_final_sucursales["ID_Region"]))
                df_usuarios_actualizar = maestro_usuarios_db.copy()
                for index, fila_user in df_usuarios_actualizar.iterrows():
                    id_suc_usuario = int(fila_user["ID_Sucursal"])
                    if id_suc_usuario in mapeo_suc_a_region_nueva and id_suc_usuario != 0:
                        df_usuarios_actualizar.at[index, "ID_Region"] = int(mapeo_suc_a_region_nueva[id_suc_usuario])

                df_usuarios_actualizar["ID_Region"] = df_usuarios_actualizar["ID_Region"].astype(int)
                df_usuarios_actualizar["ID_Sucursal"] = df_usuarios_actualizar["ID_Sucursal"].astype(int)
                
                st.session_state["mensaje_exito"] = "🏢 ¡Cambios en Sucursales aplicados con éxito!"
                st.session_state["pestaña_activa"] = 3
                actualizar_tabla_excel(df_final_sucursales, "T_Sucursales", rerun=False)
                actualizar_tabla_excel(df_usuarios_actualizar, "T_Usuarios")
                st.rerun()

                
        with sub_tabs[1]:
            df_user_merge = tb_usuarios.merge(tb_rol, on="ID_Rol", how="left").merge(tb_regiones, on="ID_Region", how="left").merge(tb_sucursales, on="ID_Sucursal", how="left")
            df_user_visual = df_user_merge[["ID_Usuario", "Nombre", "User", "Clave", "Nombre_Rol", "Nombre_Region", "Nombre_Sucursal"]].copy()
            df_user_visual["Nombre_Region"] = df_user_visual["Nombre_Region"].fillna("Todas")
            df_user_visual["Nombre_Sucursal"] = df_user_visual["Nombre_Sucursal"].fillna("Todas")
            opciones_regiones = ["Todas"] + tb_regiones["Nombre_Region"].tolist() if not tb_regiones.empty else ["Todas"]
            opciones_sucursales = ["Todas"] + tb_sucursales["Nombre_Sucursal"].tolist() if not tb_sucursales.empty else ["Todas"]

            edicion_user_visual = st.data_editor(
                df_user_visual, use_container_width=True, hide_index=True, key="editor_user",
                column_config={
                    "Nombre_Rol": st.column_config.SelectboxColumn("Rol / Cargo", options=tb_rol["Nombre_Rol"].tolist(), required=True),
                    "Nombre_Region": st.column_config.SelectboxColumn("Región Asignada", options=opciones_regiones, required=True),
                    "Nombre_Sucursal": st.column_config.SelectboxColumn("Sucursal Asignada", options=opciones_sucursales, required=True)
                }
            )
            if st.button("💾 Guardar Cambios en Usuarios"):
                mapa_roles = dict(zip(tb_rol["Nombre_Rol"], tb_rol["ID_Rol"])) if not tb_rol.empty else {}
                mapa_regiones = dict(zip(tb_regiones["Nombre_Region"], tb_regiones["ID_Region"])) if not tb_regiones.empty else {}
                mapa_sucursales = dict(zip(tb_sucursales["Nombre_Sucursal"], tb_sucursales["ID_Sucursal"])) if not tb_sucursales.empty else {}
                mapa_suc_region = dict(zip(tb_sucursales["ID_Sucursal"], tb_sucursales["ID_Region"])) if not tb_sucursales.empty else {}

                mapa_extra_orig = {}
                if "Sucursales_Extra" in tb_usuarios.columns:
                    mapa_extra_orig = {int(r["ID_Usuario"]): str(r["Sucursales_Extra"] or "") for _, r in tb_usuarios.iterrows()}

                filas_guardar = []
                for _, fila in edicion_user_visual.iterrows():
                    id_u_fila = int(fila["ID_Usuario"])
                    id_rol_nuevo = int(mapa_roles.get(fila["Nombre_Rol"], 3))
                    nom_reg = str(fila.get("Nombre_Region", "Todas")).strip()
                    nom_suc = str(fila.get("Nombre_Sucursal", "Todas")).strip()

                    if id_rol_nuevo == 1:
                        id_reg_nuevo = 0
                        id_suc_nuevo = 0
                    elif id_rol_nuevo == 2:
                        id_reg_nuevo = 0 if nom_reg in ["Todas", "", "nan", "None"] else int(mapa_regiones.get(nom_reg, 0))
                        id_suc_nuevo = 0
                    else:
                        id_suc_nuevo = 0 if nom_suc in ["Todas", "", "nan", "None"] else int(mapa_sucursales.get(nom_suc, 0))
                        if nom_reg not in ["Todas", "", "nan", "None"]:
                            id_reg_nuevo = int(mapa_regiones.get(nom_reg, 0))
                        else:
                            id_reg_nuevo = int(mapa_suc_region.get(id_suc_nuevo, 0))

                    extras_preservados = [
                        x for x in parsear_ids_sucursales(mapa_extra_orig.get(id_u_fila, ""))
                        if x != id_suc_nuevo
                    ]
                    filas_guardar.append({
                        "ID_Usuario": id_u_fila,
                        "Nombre": fila["Nombre"],
                        "User": fila["User"],
                        "Clave": fila["Clave"],
                        "ID_Rol": id_rol_nuevo,
                        "ID_Region": id_reg_nuevo,
                        "ID_Sucursal": id_suc_nuevo,
                        "Sucursales_Extra": ",".join(str(x) for x in extras_preservados),
                    })

                df_final_usuarios = pd.DataFrame(filas_guardar)
                st.session_state["mensaje_exito"] = "👤 ¡Estructura de Usuarios actualizada con éxito!"
                st.session_state["pestaña_activa"] = 3
                actualizar_tabla_excel(df_final_usuarios, "T_Usuarios")
                st.rerun()

            st.write("---")
            st.markdown("#### 🏢 Asignar Sucursales Adicionales a Supervisores")
            sups_multi = tb_usuarios[tb_usuarios["ID_Rol"] == 3].copy()
            if not sups_multi.empty and not tb_sucursales_completa.empty:
                opciones_sup_m = [f"{int(r['ID_Usuario'])} - {r['Nombre']}" for _, r in sups_multi.iterrows()]
                sup_m_sel = st.selectbox("Supervisor:", opciones_sup_m, key="sb_sup_multi_suc")
                id_sup_m = int(sup_m_sel.split(" - ")[0].strip())
                fila_sup_m = sups_multi[sups_multi["ID_Usuario"] == id_sup_m].iloc[0]
                id_suc_ppal = int(fila_sup_m["ID_Sucursal"] or 0)
                nom_suc_ppal_match = tb_sucursales_completa[tb_sucursales_completa["ID_Sucursal"] == id_suc_ppal]
                if not nom_suc_ppal_match.empty:
                    ppal_row = nom_suc_ppal_match.iloc[0]
                    emp_ppal = normalizar_empresa(ppal_row.get("Empresa", ""), ppal_row["Nombre_Sucursal"])
                    st.caption(f"Sucursal principal actual: **{ppal_row['Nombre_Sucursal']} ({emp_ppal})**")
                else:
                    st.caption("Sucursal principal actual: **No asignada**")

                opciones_suc_extra_edit = []
                id_a_label = {}
                for _, sr in tb_sucursales_completa.iterrows():
                    sid = int(sr["ID_Sucursal"])
                    if sid == id_suc_ppal:
                        continue
                    emp_sr = normalizar_empresa(sr.get("Empresa", ""), sr["Nombre_Sucursal"])
                    lbl = f"{sid} - {sr['Nombre_Sucursal']} ({emp_sr})"
                    opciones_suc_extra_edit.append(lbl)
                    id_a_label[sid] = lbl

                extras_actuales_ids = parsear_ids_sucursales(fila_sup_m.get("Sucursales_Extra", ""))
                defaults_extra = [id_a_label[eid] for eid in extras_actuales_ids if eid in id_a_label]

                extras_seleccionadas = st.multiselect(
                    "Sucursales adicionales asignadas:",
                    options=opciones_suc_extra_edit,
                    default=defaults_extra,
                    key=f"ms_extras_sup_{id_sup_m}",
                )
                if st.button("💾 Guardar Sucursales Adicionales", key=f"btn_save_extras_{id_sup_m}"):
                    from comercial.models import UserProfile

                    nuevos_ids_extra = []
                    for lbl in extras_seleccionadas:
                        try:
                            nid = int(lbl.split(" - ")[0].strip())
                            if nid != id_suc_ppal and nid not in nuevos_ids_extra:
                                nuevos_ids_extra.append(nid)
                        except (TypeError, ValueError):
                            pass
                    UserProfile.objects.filter(id_usuario=id_sup_m).update(
                        sucursales_extra=",".join(str(x) for x in nuevos_ids_extra)
                    )
                    st.cache_data.clear()
                    st.session_state["mensaje_exito"] = "🏢 ¡Sucursales adicionales actualizadas con éxito!"
                    st.session_state["pestaña_activa"] = 3
                    st.rerun()
            else:
                st.info("No hay supervisores o sucursales registradas.")

                
        with sub_tabs[2]:
            lista_supervisores = tb_usuarios[tb_usuarios["ID_Rol"] == 3].copy()
            if not lista_supervisores.empty:
                sup_elegido_nom = st.selectbox("Seleccione un Supervisor:", lista_supervisores["Nombre"].tolist())
                id_sup_elegido = int(lista_supervisores[lista_supervisores["Nombre"] == sup_elegido_nom].iloc[0]["ID_Usuario"])
                asesores_del_sup = tb_asesores[tb_asesores["ID_Usuario"] == id_sup_elegido].copy()
                if not asesores_del_sup.empty:
                    sucs_sup = obtener_sucursales_usuario(id_sup_elegido)
                    id_suc_a_nom = {int(s["id_sucursal"]): s["nombre_sucursal"] for s in sucs_sup}
                    nom_a_id_suc = {s["nombre_sucursal"]: int(s["id_sucursal"]) for s in sucs_sup}
                    id_ppal_sup = int(sucs_sup[0]["id_sucursal"]) if sucs_sup else 0
                    nom_ppal_sup = sucs_sup[0]["nombre_sucursal"] if sucs_sup else ""

                    if "ID_Sucursal" in asesores_del_sup.columns:
                        asesores_del_sup["Sucursal"] = asesores_del_sup["ID_Sucursal"].apply(
                            lambda v: id_suc_a_nom.get(int(float(v)), nom_ppal_sup) if pd.notna(v) and str(v).strip() not in ("", "0", "None", "nan") else nom_ppal_sup
                        )
                    else:
                        asesores_del_sup["Sucursal"] = nom_ppal_sup

                    opciones_suc_edit = list(nom_a_id_suc.keys()) if nom_a_id_suc else [nom_ppal_sup]
                    edicion_ase_parcial = st.data_editor(
                        asesores_del_sup[["ID_Asesor", "Nombre_Asesor", "Sucursal"]],
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "ID_Asesor": st.column_config.TextColumn("ID Asesor", disabled=True),
                            "Sucursal": st.column_config.SelectboxColumn("Sucursal", options=opciones_suc_edit, required=True) if len(opciones_suc_edit) > 1 else st.column_config.TextColumn("Sucursal", disabled=True),
                        },
                        key=f"editor_asesores_sup_{id_sup_elegido}",
                    )
                    if st.button("💾 Guardar Modificaciones de Asesores"):
                        tb_asesores_actualizada = tb_asesores.copy()
                        if "ID_Sucursal" not in tb_asesores_actualizada.columns:
                            tb_asesores_actualizada["ID_Sucursal"] = None
                        for _, fila in edicion_ase_parcial.iterrows():
                            mask = tb_asesores_actualizada["ID_Asesor"] == fila["ID_Asesor"]
                            tb_asesores_actualizada.loc[mask, "Nombre_Asesor"] = fila["Nombre_Asesor"]
                            nom_s_fila = str(fila.get("Sucursal", "")).strip()
                            id_s_fila = nom_a_id_suc.get(nom_s_fila, id_ppal_sup)
                            if id_s_fila:
                                tb_asesores_actualizada.loc[mask, "ID_Sucursal"] = int(id_s_fila)
                        st.session_state["mensaje_exito"] = "🏃 ¡Asesores actualizados con éxito!"
                        st.session_state["pestaña_activa"] = 3
                        actualizar_tabla_excel(tb_asesores_actualizada, "T_Asesores")

                else:
                    st.info("Este supervisor no tiene asesores asignados.")
            else:
                st.info("No hay supervisores en el sistema.")
                
        if mensaje_local and pestaña_activa_local == 3:
            st.success(mensaje_local)
            st.session_state["mensaje_exito"] = None
