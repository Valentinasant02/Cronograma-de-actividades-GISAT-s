"""Cronograma Congreso GISATs 2027 — app Streamlit.

Datos: data/tareas.json (semilla). En Streamlit Cloud los cambios se guardan
en el repositorio de GitHub, en una rama aparte ("datos"), para que cada
cambio no reinicie la app. Sin credenciales, guarda en el archivo local.
"""
import base64
import datetime as dt
import html
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import streamlit as st

st.set_page_config(page_title="Congreso GISATs 2027", page_icon="🌱", layout="wide")

LOCAL_FILE = Path(__file__).parent / "data" / "tareas.json"
TZ = ZoneInfo("America/Guayaquil")
FECHA_CONGRESO = dt.date(2027, 6, 3)
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

FASES = {
    1: ("Planificación inicial", "oct – dic 2026"),
    2: ("Convocatoria y difusión", "ene – mar 2027"),
    3: ("Evaluación científica y programa", "mar – abr 2027"),
    4: ("Preparación logística final", "may 2027"),
    5: ("Evento y cierre", "jun – jul 2027"),
}
COMITES = {
    "G": {"nombre": "General y Científico", "icono": "🧭", "color": "#1d6a4d", "lider": "Comité General",
          "miembros": "General: Javier, Oswaldo, Jady, Marco, Alicia, Pablo (UDLA). Científico: Oswaldo, Javier, "
                      "Nasser, Carolina (AgroRed), Lucía Toledo (UDLA), Helena España, Cristina Romero (USFQ). "
                      "Propuestos: Fabricio, Paulo Jaramillo."},
    "L": {"nombre": "Logístico–Administrativo", "icono": "📦", "color": "#9a5f0e", "lider": "Michael",
          "miembros": "Oswaldo, Michael, Erick, Amanda, Marco"},
    "C": {"nombre": "Comunicación y Difusión", "icono": "📣", "color": "#3a5a9e", "lider": "Gabriel",
          "miembros": "Javi, Gabriel, Yadira, Amanda"},
}

PROGRAMA = {
    "Día 1 · Jueves 3 de junio": [
        ("08:30 – 09:00", "", "Registro de participantes"),
        ("09:00 – 09:15", "", "Acto inaugural"),
        ("09:15 – 10:15", "Eje 1", "Conferencia magistral 1"),
        ("10:15 – 10:30", "", "Coffee break"),
        ("10:30 – 11:45", "Eje 1", "Foro 1 · Gestión integrada y análisis sistémico (3 ponencias)"),
        ("11:45 – 13:00", "Eje 2", "Foro 2 · Transiciones socioecológicas, territoriales y organizativas (3 ponencias)"),
        ("13:00 – 14:00", "", "Receso"),
        ("14:00 – 15:00", "Eje 2", "Conferencia magistral 2"),
        ("15:00 – 16:15", "Eje 1", "Foro 3 · Gestión integrada y análisis sistémico (3 ponencias)"),
        ("16:15 – 17:30", "Eje 2", "Foro 4 · Transiciones socioecológicas, territoriales y organizativas (3 ponencias)"),
    ],
    "Día 2 · Viernes 4 de junio (mañana)": [
        ("09:00 – 10:00", "Eje 3", "Conferencia magistral 3"),
        ("10:00 – 10:15", "", "Coffee break"),
        ("10:15 – 11:30", "Eje 2", "Foro 5 · Transiciones socioecológicas, territoriales y organizativas (3 ponencias)"),
        ("11:30 – 13:00", "Eje 3", "Foro 6 · Políticas públicas, seguridad y soberanía alimentaria (4 ponencias)"),
        ("13:00 – 13:15", "", "Clausura"),
    ],
}
HITOS = [("15 mar 2027", "Envío de ponencias y pósteres"), ("20 abr 2027", "Notificación de aceptación"),
         ("14 may 2027", "Registro de participantes"), ("3 y 4 jun 2027", "Congreso · Hemiciclo Politécnico")]


def secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


# ---------------- Almacenamiento ----------------
class ConflictError(Exception):
    pass


class Store:
    def __init__(self):
        self.token = secret("GITHUB_TOKEN")
        self.repo = secret("GITHUB_REPO")
        self.branch = secret("GITHUB_BRANCH", "datos")
        self.base_branch = secret("GITHUB_BASE_BRANCH", "main")
        self.path = secret("DATA_PATH", "data/tareas_v3.json")
        self.remote = bool(self.token and self.repo)

    @property
    def _h(self):
        return {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"}

    def _api(self, p):
        return f"https://api.github.com/repos/{self.repo}/{p}"

    def _ensure_branch(self):
        if requests.get(self._api(f"git/ref/heads/{self.branch}"), headers=self._h, timeout=15).status_code == 200:
            return
        base = requests.get(self._api(f"git/ref/heads/{self.base_branch}"), headers=self._h, timeout=15)
        base.raise_for_status()
        requests.post(self._api("git/refs"), headers=self._h, timeout=15,
                      json={"ref": f"refs/heads/{self.branch}", "sha": base.json()["object"]["sha"]}).raise_for_status()

    def load(self):
        if not self.remote:
            return json.loads(LOCAL_FILE.read_text(encoding="utf-8")), None
        self._ensure_branch()
        r = requests.get(self._api(f"contents/{self.path}"), headers=self._h, params={"ref": self.branch}, timeout=15)
        if r.status_code == 404:
            data = json.loads(LOCAL_FILE.read_text(encoding="utf-8"))
            return data, self.save(data, None, "Datos iniciales del cronograma")
        r.raise_for_status()
        j = r.json()
        return json.loads(base64.b64decode(j["content"]).decode("utf-8")), j["sha"]

    def save(self, data, sha, msg):
        text = json.dumps(data, ensure_ascii=False, indent=1)
        if not self.remote:
            LOCAL_FILE.write_text(text, encoding="utf-8")
            return None
        body = {"message": msg, "branch": self.branch, "content": base64.b64encode(text.encode()).decode()}
        if sha:
            body["sha"] = sha
        r = requests.put(self._api(f"contents/{self.path}"), headers=self._h, json=body, timeout=20)
        if r.status_code in (409, 422):
            raise ConflictError()
        r.raise_for_status()
        return r.json()["content"]["sha"]


store = Store()


@st.cache_data(ttl=30, show_spinner=False)
def cargar():
    return store.load()


def guardar(mutar, mensaje):
    """Recarga lo último, aplica el cambio y guarda, para no pisar cambios de otra persona."""
    cargar.clear()
    try:
        data, sha = store.load()
        mutar(data)
        store.save(data, sha, mensaje)
        st.session_state["aviso"] = ("ok", "Cambios guardados")
    except ConflictError:
        st.session_state["aviso"] = ("err", "Otra persona guardó al mismo tiempo. Repite el cambio.")
    except Exception as e:
        st.session_state["aviso"] = ("err", f"No se pudo guardar: {e}")
    cargar.clear()


def buscar(data, tid):
    return next((t for t in data["tasks"] if t["id"] == tid), None)


def hoy():
    return dt.datetime.now(TZ).date()


def fecha_corta(s):
    f = dt.date.fromisoformat(s)
    return f"{f.day} {MESES[f.month - 1]} {f.year}"


def estado(t):
    if t["done"]:
        return "ok", "✔ Hecho"
    diff = (dt.date.fromisoformat(t["d"]) - hoy()).days
    if diff < 0:
        return "late", f"Atrasado {-diff} d"
    if diff <= 7:
        return "soon", "Vence hoy" if diff == 0 else f"Vence en {diff} d"
    return "none", "Pendiente"


# ---------------- Callbacks ----------------
def cb_check(tid):
    val = st.session_state[f"c-{tid}"]
    guardar(lambda d: buscar(d, tid) and buscar(d, tid).update(done=val), f"{'Hecho' if val else 'Pendiente'}: {tid}")


def cb_editar(tid):
    g = st.session_state
    cambios = {"t": g[f"et-{tid}"].strip(), "w": g[f"ew-{tid}"].strip(), "n": g[f"en-{tid}"].strip(),
               "r": g[f"er-{tid}"], "f": g[f"ef-{tid}"], "d": g[f"ed-{tid}"].isoformat(), "p": g[f"ep-{tid}"]}
    if not cambios["t"]:
        st.session_state["aviso"] = ("err", "La actividad no puede quedar vacía.")
        return
    guardar(lambda d: buscar(d, tid) and buscar(d, tid).update(cambios), f"Editar {tid}")


def cb_borrar(tid):
    if not st.session_state.get(f"ok-{tid}"):
        st.session_state["aviso"] = ("err", "Marca la casilla de confirmación para eliminar.")
        return
    guardar(lambda d: d.update(tasks=[t for t in d["tasks"] if t["id"] != tid]), f"Eliminar {tid}")


def cb_comite(k):
    st.session_state["comite"] = k


# ---------------- Estilos ----------------
st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800&family=Public+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{--ink:#16221c;--muted:#5a6a61;--line:#d8e0da;--soft:#e9efea;--accent:#1d6a4d;--navy:#14263b;--sun:#f2b632;
--late:#b23d2a;--late-bg:#fbe9e5;--soon:#8a5a00;--soon-bg:#fdf0d2;--ok:#2b7a54;--ok-bg:#e2f2e8}
html,body,.stApp,.stMarkdown,p,label,input,textarea{font-family:"Public Sans",system-ui,sans-serif}
.block-container{max-width:1120px;padding-top:1.4rem}
h1,h2,h3{font-family:"Bricolage Grotesque",system-ui,sans-serif!important;letter-spacing:-.01em}
.hero{background:var(--navy);color:#fff;border-radius:16px;padding:26px 28px;display:flex;gap:24px;flex-wrap:wrap;align-items:flex-end;justify-content:space-between}
.hero .k{font-size:.74rem;letter-spacing:.12em;text-transform:uppercase;color:#a9c2b4;font-weight:600}
.hero h1{color:#fff;font-size:clamp(1.5rem,3vw,2.3rem);line-height:1.1;margin:.3rem 0 .4rem;padding:0}
.hero .s{color:#d6e2db;font-size:.95rem}
.hero>div:first-child{flex:1 1 520px}.hero .cd{text-align:right;margin-left:auto}.hero .cd b{display:block;font-family:"Bricolage Grotesque",sans-serif;font-size:3.4rem;line-height:1;color:var(--sun)}
.hero .cd span{font-size:.85rem;color:#d6e2db}
.bar{height:12px;background:var(--soft);border-radius:99px;overflow:hidden;margin:.2rem 0 .5rem}
.bar i{display:block;height:100%;background:var(--accent);border-radius:99px}
.stats{display:flex;flex-wrap:wrap;gap:6px 26px;font-size:.95rem;color:var(--muted)}
.stats b{color:var(--ink);font-size:1.05rem}.stats .lt b{color:var(--late)}
.step{font-weight:700;font-size:.8rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:1.1rem 0 .4rem}
/* Botones de comité grandes */
.st-key-comites button{min-height:88px;border-radius:14px;border:2px solid var(--line);box-shadow:0 1px 2px rgba(0,0,0,.06)}
.st-key-comites button p{white-space:pre-line;font-size:1.02rem;font-weight:700;line-height:1.35}
.st-key-comites button:hover{border-color:var(--accent)}
.ccard{border:1px solid var(--line);border-left:6px solid var(--c);border-radius:12px;padding:14px 18px;background:#fff;margin:.6rem 0 .2rem}
.ccard h3{margin:0 0 .2rem;font-size:1.25rem}.ccard p{margin:.15rem 0;color:var(--muted);font-size:.9rem}
.phase{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;border-bottom:2px solid var(--ink);padding-bottom:4px;margin:1.5rem 0 .4rem}
.phase h4{margin:0;font-family:"Bricolage Grotesque",sans-serif;font-size:1.1rem}.phase .w{color:var(--muted);font-size:.85rem}.phase .pc{margin-left:auto;color:var(--muted);font-size:.85rem}
.t{font-weight:600;line-height:1.35;font-size:1rem}.t.done{color:var(--muted);text-decoration:line-through}
.n{font-size:.84rem;color:var(--muted);margin-top:2px}
.tag{display:inline-block;font-size:.72rem;font-weight:700;padding:1px 8px;border-radius:5px;border:1px solid currentColor;margin:5px 6px 0 0}
.tag.alta{color:var(--late);border-style:dashed}.tag.who{color:var(--ink);background:var(--soft);border-color:var(--soft)}
.pill{display:inline-block;font-size:.78rem;font-weight:700;padding:4px 11px;border-radius:99px;white-space:nowrap}
.pill.late{background:var(--late-bg);color:var(--late)}.pill.soon{background:var(--soon-bg);color:var(--soon)}
.pill.ok{background:var(--ok-bg);color:var(--ok)}.pill.none{background:var(--soft);color:var(--muted)}
.fecha{font-size:.85rem;color:var(--muted);margin-top:4px;font-variant-numeric:tabular-nums}
hr.row{margin:.25rem 0;border:0;border-top:1px solid var(--line)}
.prog td{padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top;font-size:.92rem}
.prog td:first-child{white-space:nowrap;font-variant-numeric:tabular-nums;font-weight:600}
.eje{display:inline-block;background:var(--sun);color:var(--navy);font-weight:700;font-size:.7rem;border-radius:4px;padding:1px 6px;margin-right:6px}
.hito{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:#fff}
.hito small{color:var(--muted);text-transform:uppercase;font-size:.7rem;letter-spacing:.06em;font-weight:700}.hito b{display:block;font-size:1.05rem}
</style>""", unsafe_allow_html=True)

# ---------------- Modo edición ----------------
pwd = secret("EDIT_PASSWORD")
with st.sidebar:
    st.markdown("### 🔑 Modo edición")
    if st.session_state.get("editor"):
        st.success("Puedes editar")
        if st.button("Salir del modo edición", use_container_width=True):
            st.session_state["editor"] = False
            st.rerun()
    elif pwd:
        clave = st.text_input("Clave de edición", type="password")
        if clave:
            if clave == pwd:
                st.session_state["editor"] = True
                st.rerun()
            st.error("Clave incorrecta")
        st.caption("Sin clave puedes ver el avance, pero no modificarlo.")
    else:
        st.info("Sin clave configurada: edición abierta (modo local).")
        st.session_state["editor"] = True
    st.divider()
    if st.button("🔄 Actualizar datos", use_container_width=True):
        cargar.clear()
        st.rerun()

editor = bool(st.session_state.get("editor"))
try:
    data, _ = cargar()
except Exception as e:
    st.error(f"No se pudieron cargar los datos: {e}")
    st.stop()
T = data["tasks"]

aviso = st.session_state.pop("aviso", None)
if aviso:
    (st.toast if aviso[0] == "ok" else st.error)(aviso[1])

# ---------------- Encabezado ----------------
st.markdown(f"""<div class="hero"><div><div class="k">EPN · GISATs · UDLA · Hemiciclo Politécnico</div>
<h1>Transiciones y sustentabilidad de los sistemas alimentarios</h1>
<div class="s">Cronograma de organización del congreso · 3 y 4 de junio de 2027</div></div>
<div class="cd"><b>{max(0, (FECHA_CONGRESO - hoy()).days)}</b><span>días para el congreso</span></div></div>""",
            unsafe_allow_html=True)

hechas = sum(t["done"] for t in T)
pct = round(hechas * 100 / len(T)) if T else 0
atras = sum(estado(t)[0] == "late" for t in T)
pronto = sum(estado(t)[0] == "soon" for t in T)
st.markdown(f"""<div style="margin-top:1rem"><div class="bar"><i style="width:{pct}%"></i></div>
<div class="stats"><span><b>{pct}%</b> completado</span><span><b>{hechas}</b> de {len(T)} actividades</span>
<span class="lt"><b>{atras}</b> atrasadas</span><span><b>{pronto}</b> vencen esta semana</span></div></div>""",
            unsafe_allow_html=True)
if not editor:
    st.info("👀 Vista de solo lectura. Para marcar o editar actividades, ingresa la clave en el panel lateral (›).")

tab_act, tab_prog, tab_add = st.tabs(["📋  Actividades por comité", "🗓️  Programa y fechas clave", "➕  Agregar actividad"])

# ---------------- Actividades ----------------
with tab_act:
    st.markdown('<div class="step">1 · Elige un comité</div>', unsafe_allow_html=True)
    sel = st.session_state.setdefault("comite", "Todos")
    cols = st.container(key="comites").columns(4)
    opciones = [("Todos", "🗂️", "Todos los comités")] + [(k, v["icono"], v["nombre"]) for k, v in COMITES.items()]
    for col, (k, ic, nom) in zip(cols, opciones):
        sub = T if k == "Todos" else [t for t in T if t["r"] == k]
        pend = sum(not t["done"] for t in sub)
        col.button(f"{ic}  {nom}\n{pend} pendientes · {len(sub) - pend} hechas", key=f"btn-{k}",
                   type="primary" if sel == k else "secondary", use_container_width=True,
                   on_click=cb_comite, args=(k,))

    if sel in COMITES:
        c = COMITES[sel]
        st.markdown(f'<div class="ccard" style="--c:{c["color"]}"><h3>{c["icono"]} Comité {c["nombre"]}</h3>'
                    f'<p><b>Líder:</b> {c["lider"]}</p><p><b>Integrantes:</b> {c["miembros"]}</p></div>',
                    unsafe_allow_html=True)

    st.markdown('<div class="step">2 · Filtra por estado</div>', unsafe_allow_html=True)
    f1, f2 = st.columns([3, 2])
    fs = f1.segmented_control("Estado", ["Pendientes", "Atrasadas", "Esta semana", "Hechas", "Todas"],
                              default="Pendientes", key="fs", label_visibility="collapsed") or "Todas"
    q = f2.text_input("Buscar", placeholder="🔎 Buscar actividad o responsable", label_visibility="collapsed")

    def visible(t):
        if sel in COMITES and t["r"] != sel:
            return False
        e = estado(t)[0]
        if fs == "Pendientes" and t["done"]: return False
        if fs == "Hechas" and not t["done"]: return False
        if fs == "Atrasadas" and e != "late": return False
        if fs == "Esta semana" and e != "soon": return False
        if q and q.lower() not in (t["t"] + " " + t.get("w", "") + " " + t.get("n", "")).lower(): return False
        return True

    mostradas = 0
    for f, (nombre, cuando) in FASES.items():
        todas = [t for t in T if t["f"] == f and (sel not in COMITES or t["r"] == sel)]
        lista = sorted(filter(visible, todas), key=lambda t: t["d"])
        if not lista:
            continue
        mostradas += len(lista)
        st.markdown(f'<div class="phase"><h4>{nombre}</h4><span class="w">{cuando}</span>'
                    f'<span class="pc">{sum(t["done"] for t in todas)} / {len(todas)} hechas</span></div>',
                    unsafe_allow_html=True)
        for t in lista:
            tid = t["id"]
            cls, txt = estado(t)
            com = COMITES[t["r"]]
            a, b, c3, d = st.columns([1.1, 6.4, 1.8, 1.4], vertical_alignment="center")
            a.checkbox("Hecho", value=t["done"], key=f"c-{tid}", disabled=not editor,
                       on_change=cb_check, args=(tid,))
            tags = f'<span class="tag" style="color:{com["color"]}">{com["icono"]} {com["nombre"]}</span>'
            tags += f'<span class="tag who">👤 {html.escape(t.get("w") or "Por asignar")}</span>'
            if t.get("p") == "alta" and not t["done"]:
                tags += '<span class="tag alta">Prioridad alta</span>'
            nota = f'<div class="n">{html.escape(t["n"])}</div>' if t.get("n") else ""
            b.markdown(f'<div class="t{" done" if t["done"] else ""}">{html.escape(t["t"])}</div>{nota}{tags}',
                       unsafe_allow_html=True)
            c3.markdown(f'<span class="pill {cls}">{txt}</span><div class="fecha">📅 {fecha_corta(t["d"])}</div>',
                        unsafe_allow_html=True)
            if editor:
                with d.popover("✏️ Editar", use_container_width=True):
                    st.text_input("Actividad", t["t"], key=f"et-{tid}")
                    st.text_input("Responsable", t.get("w", ""), key=f"ew-{tid}")
                    x1, x2 = st.columns(2)
                    x1.selectbox("Comité", list(COMITES), index=list(COMITES).index(t["r"]), key=f"er-{tid}",
                                 format_func=lambda k: COMITES[k]["nombre"])
                    x2.selectbox("Fase", list(FASES), index=t["f"] - 1, key=f"ef-{tid}",
                                 format_func=lambda k: FASES[k][0])
                    y1, y2 = st.columns(2)
                    y1.date_input("Fecha límite", dt.date.fromisoformat(t["d"]), key=f"ed-{tid}", format="DD/MM/YYYY")
                    y2.selectbox("Prioridad", ["alta", "media"], index=0 if t.get("p") == "alta" else 1, key=f"ep-{tid}")
                    st.text_area("Nota", t.get("n", ""), key=f"en-{tid}", height=70)
                    st.button("💾 Guardar cambios", key=f"sv-{tid}", type="primary", use_container_width=True,
                              on_click=cb_editar, args=(tid,))
                    st.divider()
                    st.checkbox("Confirmo que quiero eliminar esta actividad", key=f"ok-{tid}")
                    st.button("🗑️ Eliminar", key=f"del-{tid}", use_container_width=True, on_click=cb_borrar, args=(tid,))
            st.markdown('<hr class="row">', unsafe_allow_html=True)
    if not mostradas:
        st.success("No hay actividades con este filtro. 🎉" if fs != "Todas" else "Este comité aún no tiene actividades.")

# ---------------- Programa ----------------
with tab_prog:
    st.markdown("### Fechas clave")
    hc = st.columns(len(HITOS))
    for col, (f, n) in zip(hc, HITOS):
        col.markdown(f'<div class="hito"><small>{n}</small><b>{f}</b></div>', unsafe_allow_html=True)
    st.markdown("### Agenda general (preliminar)")
    dcols = st.columns(2)
    for col, (dia, filas) in zip(dcols, PROGRAMA.items()):
        rows = "".join(f'<tr><td>{h}</td><td>{f"<span class=eje>{e}</span>" if e else ""}{a}</td></tr>'
                       for h, e, a in filas)
        col.markdown(f"#### {dia}<table class='prog' style='width:100%;border-collapse:collapse'>{rows}</table>",
                     unsafe_allow_html=True)
    st.caption("Hemiciclo Politécnico · EPN · Av. Ladrón de Guevara E11-253 y Andalucía, Quito. "
               "Pendiente: ajustar el cierre del día 1 (la agenda termina 17:30 y el hemiciclo está reservado hasta las 17:00).")

# ---------------- Agregar ----------------
with tab_add:
    if not editor:
        st.warning("Ingresa la clave de edición en el panel lateral para agregar actividades.")
    else:
        with st.form("nueva", clear_on_submit=True):
            texto = st.text_input("Actividad", placeholder="Ej. Cotizar impresión de roll-up")
            x1, x2, x3 = st.columns(3)
            com = x1.selectbox("Comité", list(COMITES), format_func=lambda k: COMITES[k]["nombre"])
            fase = x2.selectbox("Fase", list(FASES), format_func=lambda k: FASES[k][0])
            fecha = x3.date_input("Fecha límite", value=hoy(), format="DD/MM/YYYY")
            y1, y2 = st.columns([2, 1])
            quien = y1.text_input("Responsable", placeholder="Nombre de la persona")
            prio = y2.selectbox("Prioridad", ["media", "alta"])
            nota = st.text_area("Nota (opcional)", height=70)
            if st.form_submit_button("➕ Agregar actividad", type="primary", use_container_width=True):
                if not texto.strip():
                    st.error("Escribe la actividad.")
                else:
                    def m(d):
                        n = max([int(t["id"][1:]) for t in d["tasks"]] + [0]) + 1
                        d["tasks"].append({"id": f"t{n}", "f": fase, "t": texto.strip(), "r": com,
                                           "d": fecha.isoformat(), "p": prio, "n": nota.strip(),
                                           "w": quien.strip(), "done": False})
                    guardar(m, f"Nueva actividad: {texto.strip()[:50]}")
                    st.rerun()
