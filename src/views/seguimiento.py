# src/views/seguimiento.py
import streamlit as st
import pandas as pd

def show_seguimiento():
    from comercial.models import Asesor, Categoria, AsesorCategoria, UserProfile, SeguimientoDiario, RegistroDiario
    from src.database.empresa import (
        empresa_tiene_rebanadoras,
        filtrar_asesores_por_sucursal,
        filtrar_categorias_por_empresa,
        obtener_empresa_asesor,
        obtener_empresas_usuario,
        obtener_region_asesor,
    )

    st.title("📈 Seguimiento Asesores")
    st.markdown("<p style='color: #A0AAB2;'>Monitoreo en tiempo real de cuotas, coberturas y ejecución</p>", unsafe_allow_html=True)
    st.write("---")
        
    id_usuario_actual = st.session_state.get("id_usuario_actual", None)
    rol_actual = str(st.session_state.get("rol_actual", "")).lower().strip()
    
    # Declarar variable globalmente para evitar UnboundLocalError
    bloquear_edicion = False
    supervisor_seleccionado = id_usuario_actual

    import datetime
    hoy = datetime.date.today()
    meses_es = {
        1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
        7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
    }
    anos = [hoy.year - 1, hoy.year, hoy.year + 1]

    # Mapeo de filtros en la pantalla principal
    if rol_actual in ["admin", "1", "coordinador", "2"]:
        # Obtener lista de supervisores
        if rol_actual in ["coordinador", "2"]:
            # Obtener región del usuario actual (0 = Todas las regiones)
            try:
                user_prof = UserProfile.objects.get(id_usuario=id_usuario_actual)
                id_region_usuario = user_prof.id_region
            except Exception:
                id_region_usuario = 0
            if id_region_usuario == 0:
                sups = UserProfile.objects.filter(id_rol=3)
            else:
                sups = UserProfile.objects.filter(id_rol=3, id_region=id_region_usuario)
        else:
            sups = UserProfile.objects.filter(id_rol=3) # 3 es supervisor
            
        if not sups.exists():
            sups = UserProfile.objects.all()

        sups_lista = list(sups)
        empresas_set = set()
        for s in sups_lista:
            empresas_set.update(obtener_empresas_usuario(s.id_usuario))
        empresas_disp = ["Todas"] + sorted(empresas_set)

        filtros_box = st.container(border=True)
        with filtros_box:
            col_emp, col_sup, col_asesor = st.columns(3)
            with col_emp:
                emp_filtro_seg = st.selectbox("🏷️ Empresa:", empresas_disp, key="sb_emp_seg")
            if emp_filtro_seg != "Todas":
                ids_sups_emp = [s.id_usuario for s in sups_lista if emp_filtro_seg in obtener_empresas_usuario(s.id_usuario)]
                sups = sups.filter(id_usuario__in=ids_sups_emp)

            lista_sups = [f"{s.id_usuario} - {s.nombre}" for s in sups]
            with col_sup:
                opciones_sups = ["Todos"] + [f"{s.id_usuario} - {s.nombre}" for s in sups]
                sup_box = st.selectbox("👤 Supervisor:", opciones_sups)
                if sup_box != "Todos":
                    id_sup_filtro = int(sup_box.split(" - ")[0].strip())
                    supervisor_seleccionado = id_sup_filtro
                else:
                    supervisor_seleccionado = "Todos"
            col_mes, col_ano = st.columns(2)

        bloquear_edicion = True
    else:
        if not id_usuario_actual:
            st.error("No se encontró sesión de usuario activa.")
            return
        emp_filtro_seg = "Todas"
        supervisor_seleccionado = id_usuario_actual
        filtros_box = st.container(border=True)
        with filtros_box:
            col_asesor, col_mes, col_ano = st.columns(3)

    # Obtener los asesores del supervisor seleccionado o de todos los permitidos
    if rol_actual not in ["admin", "1", "coordinador", "2"]:
        asesores_qs = filtrar_asesores_por_sucursal(
            Asesor.objects.filter(id_usuario=id_usuario_actual),
            id_usuario_actual,
            st.session_state.get("id_sucursal_actual", 0),
        )
    elif supervisor_seleccionado == "Todos":
        if rol_actual in ["coordinador", "2"]:
            ids_sups = sups.values_list('id_usuario', flat=True)
            asesores_qs = Asesor.objects.filter(id_usuario__in=ids_sups)
        else:
            asesores_qs = Asesor.objects.all()
    else:
        asesores_qs = Asesor.objects.filter(id_usuario=supervisor_seleccionado)

    if emp_filtro_seg != "Todas" and asesores_qs.exists():
        ids_ase_emp = [a.id_asesor for a in asesores_qs if obtener_empresa_asesor(a) == emp_filtro_seg]
        asesores_qs = asesores_qs.filter(id_asesor__in=ids_ase_emp)
    
    if not asesores_qs.exists():
        st.info("No se encontraron asesores vinculados para el supervisor seleccionado.")
        return

    lista_asesores = [f"{a.id_asesor} - {a.nombre_asesor}" for a in asesores_qs]
    
    with col_asesor:
        asesor_sel = st.selectbox("🏃 Asesor Comercial:", lista_asesores)

    with col_mes:
        mes_sel_idx = list(meses_es.keys()).index(hoy.month)
        mes_nombre = st.selectbox("📅 Mes de Evaluación:", list(meses_es.values()), index=mes_sel_idx)
        mes_num = [k for k, v in meses_es.items() if v == mes_nombre][0]

    with col_ano:
        ano_sel = st.selectbox("🗓️ Año de Evaluación:", anos, index=1)

    # Bloquear edición si el mes/año de evaluación seleccionado no es el actual
    es_mes_actual = (ano_sel == hoy.year and mes_num == hoy.month)
    if not es_mes_actual:
        bloquear_edicion = True
    
    id_asesor_fn = asesor_sel.split(" - ")[0].strip()
    asesor_obj = Asesor.objects.get(id_asesor=id_asesor_fn)
    
    try:
        clientes_maestra = float(asesor_obj.maestra) if asesor_obj.maestra else 125.0
    except:
        clientes_maestra = 125.0

    try:
        maestra_rebanadoras = float(asesor_obj.maestra_rebanadoras) if asesor_obj.maestra_rebanadoras else 40.0
    except:
        maestra_rebanadoras = 40.0

    st.info(f"📋 **Ruta:** {id_asesor_fn} | **Asesor:** {asesor_obj.nombre_asesor} | **Universo Maestra:** {int(clientes_maestra)} clientes")

    from django.db.models import Q
    empresa_asesor = obtener_empresa_asesor(asesor_obj)
    tiene_rebanadoras = empresa_tiene_rebanadoras(empresa_asesor)
    id_region_asesor = obtener_region_asesor(asesor_obj)

    mes_actual_nombre = meses_es[hoy.month]
    if mes_nombre.strip().lower() == mes_actual_nombre.lower():
        # Para el mes actual, mostrar categorías de este mes o sin mes definido (compatibilidad)
        cat_qs = Categoria.objects.filter(
            Q(mes__iexact=mes_nombre.strip()) | Q(mes__isnull=True) | Q(mes='')
        )
    else:
        # Para otros meses, mostrar estrictamente las categorías de ese mes
        cat_qs = Categoria.objects.filter(mes__iexact=mes_nombre.strip())

    cat_qs = filtrar_categorias_por_empresa(cat_qs, empresa_asesor)
    if id_region_asesor != 0:
        cat_qs = cat_qs.filter(Q(id_region=0) | Q(id_region=id_region_asesor))
    categorias = list(cat_qs)
        
    if not categorias:
        st.warning(f"No hay categorías foco configuradas para el mes de {mes_nombre}.")
        return

    # Clase auxiliar para emular la estructura de SeguimientoDiario y mantener compatibilidad
    class MockSeguimiento:
        def __init__(self, act=0.0, vol=0.0, prof=0.0):
            self.act_lleva = act
            self.vol_lleva = vol
            self.prof_lleva = prof

    # Pre-cargar datos del asesor en memoria para evitar el problema de N+1 consultas (O(1) lookups)
    # Obtenemos los registros acumulados de la base de datos RegistroDiario para el mes y año seleccionados
    reg_list = list(RegistroDiario.objects.filter(
        id_asesor=id_asesor_fn,
        fecha__year=ano_sel,
        fecha__month=mes_num
    ))
    
    # Agrupamos y sumamos por id_categoria
    seg_dict = {}
    for r in reg_list:
        if r.id_categoria not in seg_dict:
            seg_dict[r.id_categoria] = MockSeguimiento()
        seg_dict[r.id_categoria].act_lleva += float(r.act_dia)
        seg_dict[r.id_categoria].vol_lleva += float(r.vol_dia)
        seg_dict[r.id_categoria].prof_lleva += float(r.prof_dia)
    
    rel_list = list(AsesorCategoria.objects.filter(id_asesor=id_asesor_fn))
    rel_dict = {r.id_categoria: r for r in rel_list}

    tab_activacion, tab_volumen, tab_profundidad = st.tabs([
        "🎯 Activación", "📦 Volumen", "🧬 Profundidad de Línea"
    ])

    with tab_activacion:
        st.markdown("##### Evaluación de Activación de Clientes")
        data_act = []
        for cat in categorias:
            seg = seg_dict.get(cat.id_categoria)
            lleva = float(seg.act_lleva) if seg else 0.0

            nombre_cat = cat.nombre_categoria.lower()
            if tiene_rebanadoras and ("cocidos" in nombre_cat or "reban" in nombre_cat or "jamon" in nombre_cat or "jamón" in nombre_cat):
                universo_actual = maestra_rebanadoras
                tag_universo = f"{int(maestra_rebanadoras)} (Rebanadoras)"
            else:
                universo_actual = clientes_maestra
                tag_universo = f"{int(clientes_maestra)} (General)"

            is_percentage = str(cat.tipo_obj_activacion).lower().strip() == "porcentaje"
            meta_val = float(cat.obj_activacion) if cat.obj_activacion else 0.0

            if is_percentage:
                meta_config = f"{int(meta_val)}%"
                req = (meta_val / 100.0) * universo_actual
            else:
                meta_config = f"{int(meta_val)}"
                req = meta_val

            if req > universo_actual:
                req = universo_actual

            req = int(req + 0.5)
            porc = (lleva / req * 100) if req > 0 else 0.0

            data_act.append({
                "ID_Categoria": cat.id_categoria,
                "Categoria": cat.nombre_categoria,
                "Maestra": tag_universo,
                "Meta Categoria": meta_config,
                "Meta Asesor": req,
                "Avance": lleva,
                "Activación del Día": 0.0,
                "% Cumplimiento": f"{round(porc, 1)}%"
            })
        
        df_act = pd.DataFrame(data_act)
        if df_act.empty:
            df_act = pd.DataFrame(columns=["Categoria", "Maestra", "Meta Categoria", "Meta Asesor", "Avance", "Activación del Día", "% Cumplimiento"] + ["ID_Categoria"])
        
        cols_act = ["Categoria", "Maestra", "Meta Categoria", "Meta Asesor", "Avance", "Activación del Día", "% Cumplimiento"]
        if bloquear_edicion:
            cols_act.remove("Activación del Día")
        
        editor_act = st.data_editor(
            df_act[cols_act + ["ID_Categoria"]],
            hide_index=True,
            use_container_width=True,
            disabled=["Categoria", "Maestra", "Meta Categoria", "Meta Asesor", "Avance", "% Cumplimiento"] if not bloquear_edicion else cols_act,
            column_order=cols_act,
            key=f"edit_act_{id_asesor_fn}"
        )

    with tab_volumen:
        st.markdown("##### Evaluación de Volumen de Ventas")
        data_vol = []
        for cat in categorias:
            rel = rel_dict.get(cat.id_categoria)
            meta_config = float(rel.obj_volumen) if rel else 0.0
            
            seg = seg_dict.get(cat.id_categoria)
            lleva = float(seg.vol_lleva) if seg else 0.0
            
            if meta_config > 0.0:
                # Si la categoría no tiene meta de volumen asignada, usar 100% por defecto
                pct_vol = float(cat.obj_volumen) if cat.obj_volumen else 100.0
                # Calcular la meta para el asesor y redondear al entero más cercano (arriba si >0.5)
                debe_meta = meta_config * (pct_vol / 100.0)
                debe_meta_val = int(debe_meta + 0.5)
                porc = (lleva / debe_meta_val * 100) if debe_meta_val > 0 else 0.0
                meta_pct_str = f"{int(pct_vol)}%"
                cumplimiento_str = f"{round(porc, 1)}%"
            else:
                meta_pct_str = ""
                debe_meta_val = ""
                cumplimiento_str = ""

            data_vol.append({
                "ID_Categoria": cat.id_categoria,
                "Categoria": cat.nombre_categoria,
                "Tipo Medida": cat.tipo_medida,
                "Obj Volumen": meta_config,
                "Meta Categoria": meta_pct_str,
                "Meta Asesor": debe_meta_val,
                "Avance": lleva,
                "Venta del Día": 0.0,
                "% Cumplimiento": cumplimiento_str
            })
        
        df_vol = pd.DataFrame(data_vol)
        if df_vol.empty:
            df_vol = pd.DataFrame(columns=["Categoria", "Tipo Medida", "Obj Volumen", "Meta Categoria", "Meta Asesor", "Avance", "Venta del Día", "% Cumplimiento"] + ["ID_Categoria"])
        
        cols_vol = ["Categoria", "Tipo Medida", "Obj Volumen", "Meta Categoria", "Meta Asesor", "Avance", "Venta del Día", "% Cumplimiento"]
        if bloquear_edicion:
            cols_vol.remove("Venta del Día")
        
        editor_vol = st.data_editor(
            df_vol[cols_vol + ["ID_Categoria"]],
            hide_index=True,
            use_container_width=True,
            disabled=["Categoria", "Tipo Medida", "Obj Volumen", "Meta Categoria", "Meta Asesor", "Avance", "% Cumplimiento"] if not bloquear_edicion else cols_vol,
            column_order=cols_vol,
            key=f"edit_vol_{id_asesor_fn}"
        )

    with tab_profundidad:
        st.markdown("##### Evaluación de Profundidad de Línea")
        # Reusar el asesor_obj ya cargado anteriormente
        maestra_val = getattr(asesor_obj, "maestra", "") if asesor_obj else ""
        maestra_rebanadora_val = getattr(asesor_obj, "maestra_rebanadoras", "") if asesor_obj else ""
        data_prof = []
        for cat in categorias:
            seg = seg_dict.get(cat.id_categoria)
            lleva_prof = float(seg.prof_lleva) if seg else 0.0
            meta_prof = float(cat.obj_profundidad) if cat.obj_profundidad else 0.0
            # Meta SKU should display the depth objective (obj_profundidad)
            meta_sku = float(cat.obj_profundidad) if cat.obj_profundidad else 0.0
            # Seleccionar maestra adecuada: jamón usa maestra_rebanadora solo si la empresa tiene rebanadoras
            if tiene_rebanadoras and "jamon" in cat.nombre_categoria.lower():
                maestra_usada = maestra_rebanadora_val
            else:
                maestra_usada = maestra_val
            porc_prof = (lleva_prof / meta_prof * 100) if meta_prof > 0 else 0.0
            data_prof.append({
                "ID_Categoria": cat.id_categoria,
                "Categoria": cat.nombre_categoria,
                "Maestra": maestra_usada,
                "Total de SKUs activos por cliente": int(meta_sku),
                "Avance": lleva_prof,
                "Carga Diaria": 0.0,
                "% Cumplimiento": f"{round(porc_prof, 1)}%",
            })
        df_prof = pd.DataFrame(data_prof)
        cols_prof = ["Categoria", "Maestra", "Total de SKUs activos por cliente", "Avance", "Carga Diaria", "% Cumplimiento"]
        if bloquear_edicion:
            cols_prof.remove("Carga Diaria")
        editor_prof = st.data_editor(
            df_prof[cols_prof + ["ID_Categoria"]],
            hide_index=True,
            use_container_width=True,
            disabled=["Categoria", "Maestra", "Total de SKUs activos por cliente", "Avance"] if not bloquear_edicion else cols_prof,
            column_order=cols_prof,
            key=f"edit_prof_{id_asesor_fn}"
        )

    if not bloquear_edicion:
        st.write("---")
        if st.button(f"💾 Guardar Reporte Diario de la Ruta {id_asesor_fn}", type="primary", use_container_width=True):
            with st.spinner("Guardando métricas de control diario en la Base de Datos..."):
                try:
                    from django.utils import timezone
                    hoy_dt = timezone.localdate()
                    for cat in categorias:
                        cid = cat.id_categoria
                        
                        # Obtener los valores acumulados actuales en el mes en curso en la base de datos RegistroDiario
                        registros_mes = RegistroDiario.objects.filter(
                            id_asesor=id_asesor_fn,
                            id_categoria=cid,
                            fecha__year=hoy_dt.year,
                            fecha__month=hoy_dt.month
                        )
                        orig_act = sum(float(r.act_dia) for r in registros_mes)
                        orig_vol = sum(float(r.vol_dia) for r in registros_mes)
                        orig_prof = sum(float(r.prof_dia) for r in registros_mes)

                        # Obtener los valores diarios ingresados por el usuario
                        row_act = editor_act[editor_act["ID_Categoria"] == cid]
                        daily_act = float(row_act.iloc[0]["Activación del Día"]) if not row_act.empty else 0.0

                        row_vol = editor_vol[editor_vol["ID_Categoria"] == cid]
                        daily_vol = float(row_vol.iloc[0]["Venta del Día"]) if not row_vol.empty else 0.0

                        row_prof = editor_prof[editor_prof["ID_Categoria"] == cid]
                        daily_prof = float(row_prof.iloc[0]["Carga Diaria"]) if not row_prof.empty else 0.0
                        
                        # Sumar el diario al acumulado
                        val_act = orig_act + daily_act
                        val_vol = orig_vol + daily_vol
                        val_prof = orig_prof + daily_prof
                        
                        # Actualizar/crear en SeguimientoDiario para que actúe como caché del mes actual
                        SeguimientoDiario.objects.update_or_create(
                            id_asesor=id_asesor_fn,
                            id_categoria=cid,
                            defaults={
                                "act_lleva": val_act,
                                "vol_lleva": val_vol,
                                "prof_lleva": val_prof
                            }
                        )

                        # Guardar registro diario en el historial si tiene movimientos
                        if daily_act > 0 or daily_vol > 0 or daily_prof > 0:
                            RegistroDiario.objects.create(
                                fecha=hoy_dt,
                                id_asesor=id_asesor_fn,
                                id_categoria=cid,
                                act_dia=daily_act,
                                vol_dia=daily_vol,
                                prof_dia=daily_prof
                            )
                    
                    st.success(f"🎯 ¡Seguimiento diario de la ruta {id_asesor_fn} guardado y sumado con éxito!")
                    import time
                    time.sleep(2)
                    st.rerun()
                except Exception as e:
                    st.error(f"Error crítico al guardar seguimiento: {e}")
    else:
        if not es_mes_actual:
            st.info("ℹ️ Estás visualizando un mes diferente al actual. La carga de datos diarios está deshabilitada.")
        else:
            st.info("ℹ️ Estás visualizando este reporte en modo de consulta (Lectura). Los cambios en la cuadrícula no se guardarán.")