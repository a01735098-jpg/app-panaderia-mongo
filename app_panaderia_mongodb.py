import os
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st
from bson.objectid import ObjectId
from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient
from pymongo.errors import DuplicateKeyError

# =========================================================
# ===== BUSCAR: CONFIGURACIÓN GENERAL
# =========================================================
load_dotenv()

APP_TITLE = os.getenv("app_panaderia", "Panadería Cristy")

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🍞",
    layout="centered"
)

# =========================================================
# ===== BUSCAR: ESTILO VISUAL
# =========================================================
st.markdown("""
<style>

/* Fondo general */
.stApp {
    background-color: #f5e6c8;
}

/* Texto general */
html, body, [class*="css"] {
    color: #4b2e2b;
}

h1, h2, h3, h4, h5, h6, p, label, span, div, small {
    color: #4b2e2b !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: #efe0c2;
}

/* Botones */
div.stButton > button {
    background-color: #8b5a2b !important;
    border-radius: 8px !important;
    border: none !important;
    color: white !important;
    min-height: 48px !important;
    width: 100% !important;
}

/* Texto dentro del botón */
div.stButton > button p,
div.stButton > button span,
div.stButton > button div {
    color: white !important;
    font-weight: 600 !important;
}

/* Hover */
div.stButton > button:hover {
    background-color: #6f451f !important;
    color: white !important;
}

/* Inputs texto */
.stTextInput input,
.stTextArea textarea {
    background-color: #fff8e7 !important;
    color: #4b2e2b !important;
    -webkit-text-fill-color: #4b2e2b !important;
    border: 1px solid #8b5a2b !important;
}

/* Placeholder */
.stTextInput input::placeholder,
.stTextArea textarea::placeholder {
    color: #7a5a46 !important;
    opacity: 1 !important;
}

/* Number input */
.stNumberInput input {
    background-color: #fff8e7 !important;
    color: #4b2e2b !important;
    -webkit-text-fill-color: #4b2e2b !important;
    border: 1px solid #8b5a2b !important;
}

/* Date input */
.stDateInput input {
    background-color: #fff8e7 !important;
    color: #4b2e2b !important;
    -webkit-text-fill-color: #4b2e2b !important;
    border: 1px solid #8b5a2b !important;
}

/* Selectbox */
.stSelectbox div[data-baseweb="select"] > div {
    background-color: #fff8e7 !important;
    color: #4b2e2b !important;
    border: 1px solid #8b5a2b !important;
}

/* Texto seleccionado dentro del selectbox */
.stSelectbox div[data-baseweb="select"] span,
.stSelectbox div[data-baseweb="select"] div {
    color: #4b2e2b !important;
    -webkit-text-fill-color: #4b2e2b !important;
}

/* Opciones desplegables */
div[role="listbox"] ul li,
div[role="option"] {
    color: #4b2e2b !important;
    background-color: #fff8e7 !important;
}

/* Checkbox */
.stCheckbox label,
.stCheckbox span,
.stCheckbox div {
    color: #4b2e2b !important;
}

/* Labels de widgets */
label, .stMarkdown, .stCaption {
    color: #4b2e2b !important;
}

/* Dataframes */
[data-testid="stDataFrame"] {
    border: 1px solid #8b5a2b !important;
    border-radius: 10px !important;
    overflow: hidden !important;
}

/* Cards visuales */
.bloque-pan {
    background-color: #fff8e7;
    border: 2px solid #8b5a2b;
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 10px;
}

.bloque-resumen {
    background-color: #efe0c2;
    border: 2px solid #8b5a2b;
    border-radius: 12px;
    padding: 12px;
    margin-bottom: 12px;
}

.bloque-cierre {
    background-color: #8b5a2b;
    color: white !important;
    border-radius: 14px;
    padding: 18px;
    text-align: center;
    margin-bottom: 15px;
    font-size: 24px;
    font-weight: 700;
}

.bloque-cierre * {
    color: white !important;
}

</style>
""", unsafe_allow_html=True)

# =========================================================
# ===== BUSCAR: CONEXIÓN Y BASE DE DATOS MONGODB
# =========================================================
def _get_secret(name, default=None):
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.getenv(name, default)

MONGO_URI = _get_secret("MONGO_URI")
MONGO_DB_NAME = _get_secret("MONGO_DB_NAME", "panaderia_cristy")

@st.cache_resource
def get_mongo_client():
    if not MONGO_URI:
        raise ValueError(
            "Falta configurar MONGO_URI. Agrégalo en variables de entorno o en st.secrets."
        )
    return MongoClient(MONGO_URI)


def get_db():
    return get_mongo_client()[MONGO_DB_NAME]


def init_db():
    db = get_db()

    db.catalogo_panes.create_index([("id", ASCENDING)], unique=True)
    db.catalogo_panes.create_index([("nombre", ASCENDING)], unique=True)

    db.catalogo_sabores.create_index([("id", ASCENDING)], unique=True)
    db.catalogo_sabores.create_index([("nombre", ASCENDING)], unique=True)

    db.catalogo_clientes.create_index([("id", ASCENDING)], unique=True)
    db.catalogo_clientes.create_index([("nombre", ASCENDING)], unique=True)

    db.pedidos.create_index([("id", ASCENDING)], unique=True)
    db.pedidos.create_index([("fecha_entrega", ASCENDING)])
    db.pedidos.create_index([("cliente", ASCENDING)])

    db.jornadas.create_index([("id", ASCENDING)], unique=True)
    db.jornadas.create_index([("fecha", ASCENDING)], unique=True)


def _next_id(sequence_name: str) -> int:
    db = get_db()
    doc = db.counters.find_one_and_update(
        {"_id": sequence_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=True,
    )
    return int(doc["seq"])


def _docs_to_df(docs, drop_mongo_id=True):
    docs = list(docs)
    if not docs:
        return pd.DataFrame()
    df = pd.DataFrame(docs)
    if drop_mongo_id and "_id" in df.columns:
        df = df.drop(columns=["_id"])
    return df


init_db()

# =========================================================
# ===== BUSCAR: NAVEGACIÓN
# =========================================================
def ir_a(pagina):
    st.session_state.pagina = pagina
    st.rerun()

# =========================================================
# ===== BUSCAR: FUNCIONES DE JORNADA
# =========================================================
def iniciar_jornada(fecha_jornada):
    db = get_db()
    fecha_str = str(fecha_jornada)
    hora_inicio = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    existente = db.jornadas.find_one({"fecha": fecha_str}, {"id": 1, "hora_inicio": 1})
    if existente:
        return False, "La jornada de hoy ya había sido iniciada."

    db.jornadas.insert_one({
        "id": _next_id("jornadas"),
        "fecha": fecha_str,
        "hora_inicio": hora_inicio,
        "hora_cierre": None,
        "ventas_dia": 0.0,
    })
    return True, "Jornada iniciada correctamente."


def obtener_jornada_por_fecha(fecha_jornada):
    db = get_db()
    doc = db.jornadas.find_one(
        {"fecha": str(fecha_jornada)},
        {"_id": 0, "id": 1, "fecha": 1, "hora_inicio": 1, "hora_cierre": 1, "ventas_dia": 1},
    )
    return doc if doc else None


def cerrar_jornada(fecha_jornada):
    db = get_db()
    fecha_str = str(fecha_jornada)
    hora_cierre = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    pipeline = [
        {"$match": {"fecha_entrega": fecha_str, "entregado": 1}},
        {"$group": {"_id": None, "ventas_dia": {"$sum": "$total"}}},
    ]
    agg = list(db.pedidos.aggregate(pipeline))
    ventas_dia = float(agg[0]["ventas_dia"]) if agg else 0.0

    existente = db.jornadas.find_one({"fecha": fecha_str}, {"id": 1})
    if existente:
        db.jornadas.update_one(
            {"fecha": fecha_str},
            {"$set": {"hora_cierre": hora_cierre, "ventas_dia": ventas_dia}},
        )
    else:
        db.jornadas.insert_one({
            "id": _next_id("jornadas"),
            "fecha": fecha_str,
            "hora_inicio": None,
            "hora_cierre": hora_cierre,
            "ventas_dia": ventas_dia,
        })

# =========================================================
# ===== BUSCAR: FUNCIONES CATÁLOGO PANES
# =========================================================
def insertar_pan(nombre, precio, descripcion):
    db = get_db()
    try:
        db.catalogo_panes.insert_one({
            "id": _next_id("catalogo_panes"),
            "nombre": nombre.strip(),
            "precio": float(precio),
            "descripcion": descripcion.strip(),
            "activo": 1,
        })
        return True, "Pan agregado correctamente."
    except DuplicateKeyError:
        return False, "Ese pan ya existe en el catálogo."


def obtener_catalogo_panes(solo_activos=False):
    db = get_db()
    filtro = {"activo": 1} if solo_activos else {}
    docs = db.catalogo_panes.find(filtro, {"_id": 0}).sort("nombre", ASCENDING)
    return _docs_to_df(docs, drop_mongo_id=False)


def obtener_pan_por_id(pan_id):
    db = get_db()
    doc = db.catalogo_panes.find_one({"id": int(pan_id)}, {"_id": 0})
    return doc if doc else None


def eliminar_pan(pan_id):
    db = get_db()
    try:
        db.catalogo_panes.update_one({"id": int(pan_id)}, {"$set": {"activo": 0}})
        return True, "Pan desactivado correctamente."
    except Exception as e:
        return False, f"Error al desactivar pan: {e}"

# =========================================================
# ===== BUSCAR: FUNCIONES CATÁLOGO SABORES
# =========================================================
def insertar_sabor(nombre, descripcion):
    db = get_db()
    try:
        db.catalogo_sabores.insert_one({
            "id": _next_id("catalogo_sabores"),
            "nombre": nombre.strip(),
            "descripcion": descripcion.strip(),
            "activo": 1,
        })
        return True, "Sabor agregado correctamente."
    except DuplicateKeyError:
        return False, "Ese sabor ya existe en el catálogo."


def obtener_catalogo_sabores(solo_activos=False):
    db = get_db()
    filtro = {"activo": 1} if solo_activos else {}
    docs = db.catalogo_sabores.find(filtro, {"_id": 0}).sort("nombre", ASCENDING)
    return _docs_to_df(docs, drop_mongo_id=False)


def obtener_sabor_por_id(sabor_id):
    db = get_db()
    doc = db.catalogo_sabores.find_one({"id": int(sabor_id)}, {"_id": 0})
    return doc if doc else None


def eliminar_sabor(sabor_id):
    db = get_db()
    try:
        db.catalogo_sabores.update_one({"id": int(sabor_id)}, {"$set": {"activo": 0}})
        return True, "Sabor desactivado correctamente."
    except Exception as e:
        return False, f"Error al desactivar sabor: {e}"

# =========================================================
# ===== BUSCAR: FUNCIONES CATÁLOGO CLIENTES
# =========================================================
def insertar_cliente(nombre, telefono, notas):
    db = get_db()
    try:
        db.catalogo_clientes.insert_one({
            "id": _next_id("catalogo_clientes"),
            "nombre": nombre.strip(),
            "telefono": telefono.strip(),
            "notas": notas.strip(),
            "activo": 1,
        })
        return True, "Cliente agregado correctamente."
    except DuplicateKeyError:
        return False, "Ese cliente ya existe en el catálogo."


def obtener_catalogo_clientes(solo_activos=False):
    db = get_db()
    filtro = {"activo": 1} if solo_activos else {}
    docs = db.catalogo_clientes.find(filtro, {"_id": 0}).sort("nombre", ASCENDING)
    return _docs_to_df(docs, drop_mongo_id=False)


def obtener_cliente_por_id(cliente_id):
    db = get_db()
    doc = db.catalogo_clientes.find_one({"id": int(cliente_id)}, {"_id": 0})
    return doc if doc else None


def eliminar_cliente(cliente_id):
    db = get_db()
    try:
        db.catalogo_clientes.update_one({"id": int(cliente_id)}, {"$set": {"activo": 0}})
        return True, "Cliente desactivado correctamente."
    except Exception as e:
        return False, f"Error al desactivar cliente: {e}"

# =========================================================
# ===== BUSCAR: FUNCIONES PEDIDOS
# =========================================================
def insertar_pedido(fecha_entrega, cliente, pan_id, sabor_id, tipo_pan, sabor, cantidad, rebanado, pagado, precio_unitario):
    total = int(cantidad) * float(precio_unitario)
    db = get_db()

    db.pedidos.insert_one({
        "id": _next_id("pedidos"),
        "fecha_entrega": str(fecha_entrega),
        "cliente": cliente.strip(),
        "pan_id": int(pan_id),
        "sabor_id": int(sabor_id),
        "tipo_pan": tipo_pan,
        "sabor": sabor,
        "cantidad": int(cantidad),
        "rebanado": int(rebanado),
        "pagado": int(pagado),
        "entregado": 0,
        "precio_unitario": float(precio_unitario),
        "total": float(total),
        "fecha_registro": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })


def agregar_item_pedido_temporal(pan_id, sabor_id, cantidad, rebanado):
    if "pedido_items" not in st.session_state:
        st.session_state.pedido_items = []

    datos_pan = obtener_pan_por_id(pan_id)
    datos_sabor = obtener_sabor_por_id(sabor_id)

    if not datos_pan or not datos_sabor:
        return False, "No se encontró el pan o sabor seleccionado."

    item = {
        "pan_id": int(datos_pan["id"]),
        "sabor_id": int(datos_sabor["id"]),
        "tipo_pan": datos_pan["nombre"],
        "sabor": datos_sabor["nombre"],
        "cantidad": int(cantidad),
        "rebanado": 1 if rebanado else 0,
        "precio_unitario": float(datos_pan["precio"]),
        "total": int(cantidad) * float(datos_pan["precio"])
    }

    st.session_state.pedido_items.append(item)
    return True, "Pan agregado al pedido."


def eliminar_item_pedido_temporal(index):
    if "pedido_items" in st.session_state and 0 <= index < len(st.session_state.pedido_items):
        st.session_state.pedido_items.pop(index)


def guardar_pedido_multiple(fecha_entrega, cliente, pagado):
    if "pedido_items" not in st.session_state or not st.session_state.pedido_items:
        return False, "Primero agrega al menos un pan al pedido."

    for item in st.session_state.pedido_items:
        insertar_pedido(
            fecha_entrega=fecha_entrega,
            cliente=cliente,
            pan_id=item["pan_id"],
            sabor_id=item["sabor_id"],
            tipo_pan=item["tipo_pan"],
            sabor=item["sabor"],
            cantidad=item["cantidad"],
            rebanado=item["rebanado"],
            pagado=pagado,
            precio_unitario=item["precio_unitario"]
        )

    st.session_state.pedido_items = []
    return True, "Pedido guardado correctamente."


def obtener_todos_los_pedidos():
    db = get_db()
    docs = db.pedidos.find({}, {"_id": 0}).sort([("fecha_entrega", ASCENDING), ("id", -1)])
    df = _docs_to_df(docs, drop_mongo_id=False)

    if not df.empty:
        df["rebanado"] = df["rebanado"].map({1: "Sí", 0: "No"})
        df["pagado"] = df["pagado"].map({1: "Pagado", 0: "Pendiente"})
        df["entregado"] = df["entregado"].map({1: "Sí", 0: "No"})
        df["precio_unitario"] = df["precio_unitario"].round(2)
        df["total"] = df["total"].round(2)
    return df


def obtener_pedidos_por_fecha(fecha_obj):
    db = get_db()
    docs = db.pedidos.find(
        {"fecha_entrega": str(fecha_obj)},
        {"_id": 0, "id": 1, "fecha_entrega": 1, "cliente": 1, "tipo_pan": 1, "sabor": 1,
         "cantidad": 1, "rebanado": 1, "pagado": 1, "entregado": 1, "precio_unitario": 1,
         "total": 1, "fecha_registro": 1}
    ).sort("id", -1)
    return _docs_to_df(docs, drop_mongo_id=False)


def obtener_resumen_produccion(fecha_obj):
    db = get_db()
    pipeline = [
        {"$match": {"fecha_entrega": str(fecha_obj)}},
        {"$group": {"_id": {"tipo_pan": "$tipo_pan", "sabor": "$sabor"}, "total_piezas": {"$sum": "$cantidad"}}},
        {"$project": {"_id": 0, "tipo_pan": "$_id.tipo_pan", "sabor": "$_id.sabor", "total_piezas": 1}},
        {"$sort": {"tipo_pan": 1, "sabor": 1}},
    ]
    return _docs_to_df(db.pedidos.aggregate(pipeline), drop_mongo_id=False)


def obtener_resumen_entregas(fecha_obj):
    db = get_db()
    docs = db.pedidos.find(
        {"fecha_entrega": str(fecha_obj)},
        {"_id": 0, "id": 1, "cliente": 1, "tipo_pan": 1, "sabor": 1, "cantidad": 1,
         "rebanado": 1, "pagado": 1, "entregado": 1, "total": 1}
    ).sort([("entregado", ASCENDING), ("cliente", ASCENDING), ("id", -1)])
    return _docs_to_df(docs, drop_mongo_id=False)


def actualizar_pago(pedido_id, nuevo_estado):
    db = get_db()
    db.pedidos.update_one({"id": int(pedido_id)}, {"$set": {"pagado": int(nuevo_estado)}})


def actualizar_entrega(pedido_id, nuevo_estado):
    db = get_db()
    db.pedidos.update_one({"id": int(pedido_id)}, {"$set": {"entregado": int(nuevo_estado)}})


def eliminar_pedido(pedido_id):
    db = get_db()
    db.pedidos.delete_one({"id": int(pedido_id)})


def obtener_metricas_dia(fecha_obj):
    df = obtener_pedidos_por_fecha(fecha_obj)

    if df.empty:
        return {
            "pedidos": 0,
            "piezas": 0,
            "ventas": 0.0,
            "entregados": 0,
            "pendientes": 0
        }

    return {
        "pedidos": len(df),
        "piezas": int(pd.to_numeric(df["cantidad"], errors="coerce").fillna(0).sum()),
        "ventas": float(pd.to_numeric(df["total"], errors="coerce").fillna(0).sum()),
        "entregados": int((df["entregado"] == 1).sum()),
        "pendientes": int((df["entregado"] == 0).sum())
    }


def obtener_resumen_cierre(fecha_obj):
    fecha_base = pd.to_datetime(fecha_obj).date()
    fecha_manana = fecha_base + timedelta(days=1)
    fecha_pasado = fecha_base + timedelta(days=2)

    metricas_hoy = obtener_metricas_dia(fecha_base)
    df_manana = obtener_pedidos_por_fecha(fecha_manana)

    db = get_db()
    pipeline = [
        {"$match": {"fecha_entrega": {"$gte": str(fecha_pasado)}}},
        {"$group": {"_id": None, "pedidos_futuros": {"$sum": 1}, "piezas_futuras": {"$sum": "$cantidad"}, "ventas_futuras": {"$sum": "$total"}}},
    ]
    futuros = list(db.pedidos.aggregate(pipeline))
    futuros_doc = futuros[0] if futuros else {"pedidos_futuros": 0, "piezas_futuras": 0, "ventas_futuras": 0.0}

    if df_manana.empty:
        resumen_manana = {"pedidos": 0, "piezas": 0, "ventas": 0.0}
    else:
        resumen_manana = {
            "pedidos": len(df_manana),
            "piezas": int(pd.to_numeric(df_manana["cantidad"], errors="coerce").fillna(0).sum()),
            "ventas": float(pd.to_numeric(df_manana["total"], errors="coerce").fillna(0).sum())
        }

    return {
        "hoy": metricas_hoy,
        "manana": resumen_manana,
        "futuros": {
            "pedidos": int(futuros_doc["pedidos_futuros"]),
            "piezas": int(futuros_doc["piezas_futuras"]),
            "ventas": float(futuros_doc["ventas_futuras"])
        },
        "fecha_manana": fecha_manana
    }


# =========================================================
# ===== BUSCAR: TÍTULO PRINCIPAL
# =========================================================
st.title("🍞 Panadería Cristy")
st.markdown("Organización simple de pedidos, producción y entregas")

# =========================================================
# ===== BUSCAR: SESSION STATE
# =========================================================
if "pagina" not in st.session_state:
    st.session_state.pagina = "Inicio"

if "pedido_items" not in st.session_state:
    st.session_state.pedido_items = []

if "subcatalogo" not in st.session_state:
    st.session_state.subcatalogo = "Panes"

if "fecha_jornada" not in st.session_state:
    st.session_state.fecha_jornada = date.today()

menu = st.session_state.pagina

# =========================================================
# ===== BUSCAR: PANTALLA INICIO
# =========================================================
if menu == "Inicio":
    st.subheader("Inicio")

    RUTA_IMAGEN = os.path.join("env", "Tipos-de-pan-scaled.jpg")
    if os.path.exists(RUTA_IMAGEN):
        st.image(RUTA_IMAGEN, use_container_width=True)

    fecha_hoy = date.today()
    metricas = obtener_metricas_dia(fecha_hoy)
    jornada_hoy = obtener_jornada_por_fecha(fecha_hoy)

    st.markdown("### Resumen de hoy")
    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Pedidos", metricas["pedidos"])

    with col2:
        st.metric("Piezas", metricas["piezas"])

    with col3:
        st.metric("Ventas", f"${metricas['ventas']:,.2f}")

    col4, col5 = st.columns(2)
    with col4:
        st.metric("Entregados", metricas["entregados"])
    with col5:
        st.metric("Pendientes", metricas["pendientes"])

    if jornada_hoy:
        st.markdown(f"""
        <div class="bloque-resumen">
            <strong>Jornada de hoy iniciada</strong><br>
            Estado: {"Cerrada" if jornada_hoy["hora_cierre"] else "En proceso"}
        </div>
        """, unsafe_allow_html=True)

    st.markdown("### ¿Qué quieres hacer?")

    col_a, col_b = st.columns(2)

    with col_a:
        if st.button("▶️ Empezar jornada"):
            st.session_state.fecha_jornada = date.today()
            ir_a("Empezar jornada")

    with col_b:
        if st.button("📖 Consultar / administrar"):
            ir_a("Consultar")

# =========================================================
# ===== BUSCAR: PANTALLA EMPEZAR JORNADA
# =========================================================
elif menu == "Empezar jornada":
    st.subheader("▶️ Empezar jornada")

    fecha_jornada = st.date_input(
        "Fecha de la jornada",
        value=st.session_state.fecha_jornada,
        key="fecha_jornada_input"
    )
    st.session_state.fecha_jornada = fecha_jornada

    jornada = obtener_jornada_por_fecha(fecha_jornada)

    if jornada is None:
        if st.button("Iniciar jornada ahora"):
            ok, mensaje = iniciar_jornada(fecha_jornada)
            if ok:
                st.success(mensaje)
                st.rerun()
            else:
                st.warning(mensaje)
    else:
        st.success("La jornada ya está iniciada.")

    st.markdown("### Flujo de trabajo")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("➕ Registrar pedido"):
            ir_a("Registrar pedido")

    with col2:
        if st.button("🧾 Ver panes a hacer"):
            ir_a("Producción del día")

    col3, col4 = st.columns(2)
    with col3:
        if st.button("📦 Entregas y pagos"):
            ir_a("Entregas del día")

    with col4:
        if st.button("🏠 Volver al inicio"):
            ir_a("Inicio")

# =========================================================
# ===== BUSCAR: PANTALLA CONSULTAR / ADMINISTRAR
# =========================================================
elif menu == "Consultar":
    st.subheader("📖 Consultar / administrar")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("📚 Catálogo"):
            ir_a("Catálogo")

    with col2:
        if st.button("📋 Historial de pedidos"):
            ir_a("Historial pedidos")

    if st.button("🏠 Regresar al inicio"):
        ir_a("Inicio")

# =========================================================
# ===== BUSCAR: PANTALLA CATÁLOGO
# =========================================================
elif menu == "Catálogo":
    st.subheader("📚 Catálogo")

    col_nav1, col_nav2 = st.columns(2)
    with col_nav1:
        if st.button("⬅️ Volver a consultar"):
            ir_a("Consultar")
    with col_nav2:
        if st.button("🏠 Ir a inicio"):
            ir_a("Inicio")

    st.markdown("### Selecciona una sección")

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        if st.button("📖 Panes", use_container_width=True):
            st.session_state.subcatalogo = "Panes"
            st.rerun()
    with col_b:
        if st.button("🧁 Sabores", use_container_width=True):
            st.session_state.subcatalogo = "Sabores"
            st.rerun()
    with col_c:
        if st.button("👤 Clientes", use_container_width=True):
            st.session_state.subcatalogo = "Clientes"
            st.rerun()

    st.markdown("---")

    # ---------- Panes ----------
    if st.session_state.subcatalogo == "Panes":
        st.markdown("## Catálogo de panes")

        with st.form("form_pan"):
            nombre_pan = st.text_input("Nombre del pan")
            precio_pan = st.number_input("Precio", min_value=0.0, step=1.0, format="%.2f")
            descripcion_pan = st.text_area("Descripción del pan")
            guardar_pan = st.form_submit_button("Guardar pan")

            if guardar_pan:
                if not nombre_pan.strip():
                    st.error("Escribe el nombre del pan.")
                else:
                    ok, mensaje = insertar_pan(nombre_pan, precio_pan, descripcion_pan)
                    if ok:
                        st.success(mensaje)
                        st.rerun()
                    else:
                        st.warning(mensaje)

        st.markdown("### Panes registrados")
        df_panes = obtener_catalogo_panes()

        if df_panes.empty:
            st.info("Todavía no hay panes registrados.")
        else:
            df_panes_mostrar = df_panes.copy()
            df_panes_mostrar["precio"] = df_panes_mostrar["precio"].map(lambda x: f"${x:,.2f}")
            df_panes_mostrar["activo"] = df_panes_mostrar["activo"].map({1: "Activo", 0: "Inactivo"})
            st.dataframe(df_panes_mostrar, use_container_width=True)

            df_panes_activos = df_panes[df_panes["activo"] == 1]
            if not df_panes_activos.empty:
                opciones_pan = {
                    f"{row['nombre']} - ${row['precio']:.2f}": row["id"]
                    for _, row in df_panes_activos.iterrows()
                }
                pan_a_eliminar = st.selectbox("Desactivar pan", list(opciones_pan.keys()), key="eliminar_pan")
                if st.button("Desactivar pan"):
                    ok, mensaje = eliminar_pan(opciones_pan[pan_a_eliminar])
                    if ok:
                        st.success(mensaje)
                        st.rerun()
                    else:
                        st.warning(mensaje)

    # ---------- Sabores ----------
    elif st.session_state.subcatalogo == "Sabores":
        st.markdown("## Catálogo de sabores")

        with st.form("form_sabor"):
            nombre_sabor = st.text_input("Nombre del sabor")
            descripcion_sabor = st.text_area("Descripción del sabor")
            guardar_sabor = st.form_submit_button("Guardar sabor")

            if guardar_sabor:
                if not nombre_sabor.strip():
                    st.error("Escribe el nombre del sabor.")
                else:
                    ok, mensaje = insertar_sabor(nombre_sabor, descripcion_sabor)
                    if ok:
                        st.success(mensaje)
                        st.rerun()
                    else:
                        st.warning(mensaje)

        st.markdown("### Sabores registrados")
        df_sabores = obtener_catalogo_sabores()

        if df_sabores.empty:
            st.info("Todavía no hay sabores registrados.")
        else:
            df_sabores_mostrar = df_sabores.copy()
            df_sabores_mostrar["activo"] = df_sabores_mostrar["activo"].map({1: "Activo", 0: "Inactivo"})
            st.dataframe(df_sabores_mostrar, use_container_width=True)

            df_sabores_activos = df_sabores[df_sabores["activo"] == 1]
            if not df_sabores_activos.empty:
                opciones_sabor = {f"{row['nombre']}": row["id"] for _, row in df_sabores_activos.iterrows()}
                sabor_a_eliminar = st.selectbox("Desactivar sabor", list(opciones_sabor.keys()), key="eliminar_sabor")
                if st.button("Desactivar sabor"):
                    ok, mensaje = eliminar_sabor(opciones_sabor[sabor_a_eliminar])
                    if ok:
                        st.success(mensaje)
                        st.rerun()
                    else:
                        st.warning(mensaje)

    # ---------- Clientes ----------
    elif st.session_state.subcatalogo == "Clientes":
        st.markdown("## Catálogo de clientes")

        with st.form("form_cliente"):
            nombre_cliente = st.text_input("Nombre del cliente")
            telefono_cliente = st.text_input("Teléfono")
            notas_cliente = st.text_area("Notas")
            guardar_cliente = st.form_submit_button("Guardar cliente")

            if guardar_cliente:
                if not nombre_cliente.strip():
                    st.error("Escribe el nombre del cliente.")
                else:
                    ok, mensaje = insertar_cliente(nombre_cliente, telefono_cliente, notas_cliente)
                    if ok:
                        st.success(mensaje)
                        st.rerun()
                    else:
                        st.warning(mensaje)

        st.markdown("### Clientes registrados")
        df_clientes = obtener_catalogo_clientes()

        if df_clientes.empty:
            st.info("Todavía no hay clientes registrados.")
        else:
            df_clientes_mostrar = df_clientes.copy()
            df_clientes_mostrar["activo"] = df_clientes_mostrar["activo"].map({1: "Activo", 0: "Inactivo"})
            st.dataframe(df_clientes_mostrar, use_container_width=True)

            df_clientes_activos = df_clientes[df_clientes["activo"] == 1]
            if not df_clientes_activos.empty:
                opciones_cliente = {f"{row['nombre']}": row["id"] for _, row in df_clientes_activos.iterrows()}
                cliente_a_eliminar = st.selectbox("Desactivar cliente", list(opciones_cliente.keys()), key="eliminar_cliente")

                if st.button("Desactivar cliente"):
                    ok, mensaje = eliminar_cliente(opciones_cliente[cliente_a_eliminar])
                    if ok:
                        st.success(mensaje)
                        st.rerun()
                    else:
                        st.warning(mensaje)

# =========================================================
# ===== BUSCAR: PANTALLA REGISTRAR PEDIDO
# =========================================================
elif menu == "Registrar pedido":
    st.subheader("➕ Registrar pedido")

    col_nav1, col_nav2 = st.columns(2)
    with col_nav1:
        if st.button("⬅️ Regresar a jornada", key="volver_jornada_desde_registrar"):
            ir_a("Empezar jornada")
    with col_nav2:
        if st.button("➡️ Continuar a panes a hacer", key="continuar_a_produccion_desde_registrar"):
            ir_a("Producción del día")

    df_panes = obtener_catalogo_panes(solo_activos=True)
    df_sabores = obtener_catalogo_sabores(solo_activos=True)
    df_clientes = obtener_catalogo_clientes(solo_activos=True)

    if df_clientes.empty:
        st.warning("Primero agrega al menos un cliente activo en Catálogo.")
    elif df_panes.empty:
        st.warning("Primero agrega al menos un pan activo en Catálogo.")
    elif df_sabores.empty:
        st.warning("Primero agrega al menos un sabor activo en Catálogo.")
    else:
        st.markdown("### Datos generales del pedido")

        fecha_entrega = st.date_input(
            "Fecha de entrega",
            value=st.session_state.fecha_jornada,
            key="fecha_entrega_general"
        )

        cliente_id = st.selectbox(
            "Cliente",
            options=df_clientes["id"].tolist(),
            key="cliente_general",
            format_func=lambda x: f"{df_clientes.loc[df_clientes['id'] == x, 'nombre'].values[0]}"
        )

        datos_cliente = obtener_cliente_por_id(cliente_id)
        cliente = datos_cliente["nombre"] if datos_cliente else ""

        pagado_general = st.checkbox("¿Todo el pedido ya está pagado?", key="pagado_general")

        st.markdown("### Agregar pan al pedido")

        col1, col2 = st.columns(2)
        with col1:
            pan_id = st.selectbox(
                "Pan",
                options=df_panes["id"].tolist(),
                key="pan_actual",
                format_func=lambda x: f"{df_panes.loc[df_panes['id'] == x, 'nombre'].values[0]} - ${df_panes.loc[df_panes['id'] == x, 'precio'].values[0]:.2f}"
            )

        with col2:
            sabor_id = st.selectbox(
                "Sabor",
                options=df_sabores["id"].tolist(),
                key="sabor_actual",
                format_func=lambda x: f"{df_sabores.loc[df_sabores['id'] == x, 'nombre'].values[0]}"
            )

        col3, col4 = st.columns(2)
        with col3:
            cantidad = st.number_input("Cantidad", min_value=1, step=1, value=1, key="cantidad_actual")
        with col4:
            rebanado = st.checkbox("¿Va rebanado?", key="rebanado_actual")

        datos_pan = obtener_pan_por_id(pan_id)
        datos_sabor = obtener_sabor_por_id(sabor_id)

        if datos_pan:
            st.markdown(f"**Precio unitario:** ${float(datos_pan['precio']):.2f}")
            st.markdown(f"**Total estimado de este pan:** ${float(datos_pan['precio']) * int(cantidad):.2f}")
            if datos_pan["descripcion"]:
                st.caption(f"Descripción del pan: {datos_pan['descripcion']}")

        if datos_sabor and datos_sabor["descripcion"]:
            st.caption(f"Descripción del sabor: {datos_sabor['descripcion']}")

        if st.button("Añadir pan al pedido"):
            ok, mensaje = agregar_item_pedido_temporal(
                pan_id=pan_id,
                sabor_id=sabor_id,
                cantidad=cantidad,
                rebanado=rebanado
            )
            if ok:
                st.success(mensaje)
                st.rerun()
            else:
                st.warning(mensaje)

        st.markdown("### Panes agregados al pedido")

        if not st.session_state.pedido_items:
            st.info("Todavía no has agregado panes a este pedido.")
        else:
            total_general = 0

            for i, item in enumerate(st.session_state.pedido_items):
                total_general += float(item["total"])

                col_a, col_b = st.columns([5, 1])

                with col_a:
                    st.markdown(f"""
                    <div class="bloque-pan">
                        <strong>Pan:</strong> {item['tipo_pan']}<br>
                        <strong>Sabor:</strong> {item['sabor']}<br>
                        <strong>Cantidad:</strong> {item['cantidad']}<br>
                        <strong>Rebanado:</strong> {"Sí" if item['rebanado'] == 1 else "No"}<br>
                        <strong>Precio unitario:</strong> ${item['precio_unitario']:.2f}<br>
                        <strong>Total:</strong> ${item['total']:.2f}
                    </div>
                    """, unsafe_allow_html=True)

                with col_b:
                    if st.button("Quitar", key=f"quitar_item_{i}"):
                        eliminar_item_pedido_temporal(i)
                        st.rerun()

            st.metric("Total del pedido", f"${total_general:,.2f}")

        col_guardar, col_limpiar = st.columns(2)

        with col_guardar:
            if st.button("Guardar pedido completo"):
                if not cliente.strip():
                    st.error("Selecciona un cliente.")
                else:
                    ok, mensaje = guardar_pedido_multiple(
                        fecha_entrega=fecha_entrega,
                        cliente=cliente,
                        pagado=1 if pagado_general else 0
                    )
                    if ok:
                        st.success(mensaje)
                        st.rerun()
                    else:
                        st.warning(mensaje)

        with col_limpiar:
            if st.button("Vaciar pedido actual"):
                st.session_state.pedido_items = []
                st.rerun()

# =========================================================
# ===== BUSCAR: PANTALLA PRODUCCIÓN DEL DÍA
# =========================================================
elif menu == "Producción del día":
    st.subheader("🧾 Panes a hacer")

    col_nav1, col_nav2 = st.columns(2)
    with col_nav1:
        if st.button("⬅️ Regresar a registrar pedido", key="volver_registro_desde_produccion"):
            ir_a("Registrar pedido")
    with col_nav2:
        if st.button("➡️ Continuar a entregas", key="continuar_entregas_desde_produccion"):
            ir_a("Entregas del día")

    fecha_produccion = st.date_input(
        "Selecciona la fecha",
        value=st.session_state.fecha_jornada,
        key="fecha_produccion"
    )

    resumen = obtener_resumen_produccion(fecha_produccion)

    if resumen.empty:
        st.warning("No hay pedidos para esa fecha.")
    else:
        total_piezas = int(resumen["total_piezas"].sum())
        st.metric("Total de piezas a preparar", total_piezas)

        st.markdown("### Producción del día")
        for _, row in resumen.iterrows():
            st.markdown(f"""
            <div class="bloque-pan">
                <strong>{row['tipo_pan']} - {row['sabor']}</strong><br>
                {int(row['total_piezas'])} piezas
            </div>
            """, unsafe_allow_html=True)

# =========================================================
# ===== BUSCAR: PANTALLA ENTREGAS DEL DÍA
# =========================================================
elif menu == "Entregas del día":
    st.subheader("📦 Entregas y pagos")

    col_nav1, col_nav2 = st.columns(2)
    with col_nav1:
        if st.button("⬅️ Regresar a panes a hacer", key="volver_produccion_desde_entregas"):
            ir_a("Producción del día")
    with col_nav2:
        if st.button("✅ Cerrar jornada", key="cerrar_jornada_btn"):
            cerrar_jornada(st.session_state.fecha_jornada)
            ir_a("Cierre del día")

    fecha_entregas = st.date_input(
        "Selecciona la fecha",
        value=st.session_state.fecha_jornada,
        key="fecha_entregas"
    )

    df_entregas = obtener_resumen_entregas(fecha_entregas)

    if df_entregas.empty:
        st.warning("No hay pedidos para esa fecha.")
    else:
        total_entregado = float(df_entregas[df_entregas["entregado"] == 1]["total"].sum())
        st.metric("Total entregado del día", f"${total_entregado:,.2f}")

        st.markdown("### Pedidos del día")
        for _, row in df_entregas.iterrows():
            pedido_id = int(row["id"])
            cliente = row["cliente"]
            tipo_pan = row["tipo_pan"]
            sabor = row["sabor"]
            cantidad = int(row["cantidad"])
            rebanado = "Sí" if row["rebanado"] == 1 else "No"
            pagado = int(row["pagado"])
            entregado = int(row["entregado"])
            total = float(row["total"])

            st.markdown(f"""
            <div class="bloque-pan">
                <strong>Pedido #{pedido_id}</strong><br>
                <strong>Cliente:</strong> {cliente}<br>
                <strong>Pan:</strong> {tipo_pan}<br>
                <strong>Sabor:</strong> {sabor}<br>
                <strong>Cantidad:</strong> {cantidad}<br>
                <strong>Rebanado:</strong> {rebanado}<br>
                <strong>Total:</strong> ${total:.2f}<br>
                <strong>Entregado:</strong> {"Sí" if entregado == 1 else "No"}<br>
                <strong>Pagado:</strong> {"Sí" if pagado == 1 else "No"}
            </div>
            """, unsafe_allow_html=True)

            col1, col2 = st.columns(2)

            with col1:
                if entregado == 0:
                    if st.button("Marcar entregado", key=f"entregado_{pedido_id}"):
                        actualizar_entrega(pedido_id, 1)
                        st.rerun()
                else:
                    if st.button("Quitar entregado", key=f"quitar_entregado_{pedido_id}"):
                        actualizar_entrega(pedido_id, 0)
                        st.rerun()

            with col2:
                if pagado == 0:
                    if st.button("Marcar pagado", key=f"pagado_{pedido_id}"):
                        actualizar_pago(pedido_id, 1)
                        st.rerun()
                else:
                    if st.button("Quitar pagado", key=f"quitar_pagado_{pedido_id}"):
                        actualizar_pago(pedido_id, 0)
                        st.rerun()

            st.markdown("---")

# =========================================================
# ===== BUSCAR: PANTALLA CIERRE DEL DÍA
# =========================================================
elif menu == "Cierre del día":
    st.subheader("✅ Cierre del día")

    fecha_cierre = st.session_state.fecha_jornada
    resumen_cierre = obtener_resumen_cierre(fecha_cierre)

    st.markdown("""
    <div class="bloque-cierre">
        Día terminado
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### Resumen del día")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Pedidos de hoy", resumen_cierre["hoy"]["pedidos"])
    with col2:
        st.metric("Piezas de hoy", resumen_cierre["hoy"]["piezas"])
    with col3:
        st.metric("Ventas de hoy", f"${resumen_cierre['hoy']['ventas']:,.2f}")

    col4, col5 = st.columns(2)
    with col4:
        st.metric("Entregados", resumen_cierre["hoy"]["entregados"])
    with col5:
        st.metric("Pendientes", resumen_cierre["hoy"]["pendientes"])

    st.markdown("### Lo que sigue mañana")
    col6, col7, col8 = st.columns(3)
    with col6:
        st.metric("Pedidos mañana", resumen_cierre["manana"]["pedidos"])
    with col7:
        st.metric("Piezas mañana", resumen_cierre["manana"]["piezas"])
    with col8:
        st.metric("Ventas mañana", f"${resumen_cierre['manana']['ventas']:,.2f}")

    st.markdown("### Más adelante")
    col9, col10, col11 = st.columns(3)
    with col9:
        st.metric("Pedidos futuros", resumen_cierre["futuros"]["pedidos"])
    with col10:
        st.metric("Piezas futuras", resumen_cierre["futuros"]["piezas"])
    with col11:
        st.metric("Ventas futuras", f"${resumen_cierre['futuros']['ventas']:,.2f}")

    st.markdown(f"""
    <div class="bloque-resumen">
        <strong>Mensaje:</strong> Jornada terminada correctamente.<br>
        Revisa los pedidos de mañana ({resumen_cierre["fecha_manana"]}) para dejar listo el siguiente día.
    </div>
    """, unsafe_allow_html=True)

    if st.button("🏠 Volver al inicio"):
        ir_a("Inicio")

# =========================================================
# ===== BUSCAR: PANTALLA HISTORIAL PEDIDOS
# =========================================================
elif menu == "Historial pedidos":
    st.subheader("📋 Historial de pedidos")

    col_nav1, col_nav2 = st.columns(2)
    with col_nav1:
        if st.button("⬅️ Volver a consultar"):
            ir_a("Consultar")
    with col_nav2:
        if st.button("🏠 Ir a inicio"):
            ir_a("Inicio")

    fecha_consulta = st.date_input("Selecciona la fecha", value=date.today(), key="fecha_historial")
    df_fecha = obtener_pedidos_por_fecha(fecha_consulta)

    if df_fecha.empty:
        st.warning("No hay pedidos para esa fecha.")
    else:
        st.markdown("### Lista de pedidos")

        for _, row in df_fecha.iterrows():
            pedido_id = int(row["id"])
            cliente = row["cliente"]
            tipo_pan = row["tipo_pan"]
            sabor = row["sabor"]
            cantidad = int(row["cantidad"])
            rebanado = "Sí" if row["rebanado"] == 1 else "No"
            pagado = "Pagado" if row["pagado"] == 1 else "Pendiente"
            entregado = "Sí" if row["entregado"] == 1 else "No"
            precio_unitario = float(row["precio_unitario"])
            total = float(row["total"])

            st.markdown(f"""
            <div class="bloque-pan">
                <strong>Pedido #{pedido_id}</strong><br>
                <strong>Cliente:</strong> {cliente}<br>
                <strong>Pan:</strong> {tipo_pan}<br>
                <strong>Sabor:</strong> {sabor}<br>
                <strong>Cantidad:</strong> {cantidad}<br>
                <strong>Rebanado:</strong> {rebanado}<br>
                <strong>Precio unitario:</strong> ${precio_unitario:.2f}<br>
                <strong>Total:</strong> ${total:.2f}<br>
                <strong>Entregado:</strong> {entregado}<br>
                <strong>Estado de pago:</strong> {pagado}
            </div>
            """, unsafe_allow_html=True)

        st.markdown("### Eliminar pedido")
        ids_disponibles = df_fecha["id"].tolist()
        pedido_id_eliminar = st.selectbox("Pedido a eliminar", ids_disponibles, key="pedido_eliminar")

        if st.button("Eliminar pedido"):
            eliminar_pedido(pedido_id_eliminar)
            st.success("Pedido eliminado.")
            st.rerun()