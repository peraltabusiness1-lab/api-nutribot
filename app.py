import json
import os
import re
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import List, Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI, RateLimitError
from pydantic import BaseModel, Field, ValidationError

# ------------------------------------------------------------------ configuración
BASE = Path(__file__).parent / "artefactos"
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
MODELO_LLM = os.environ.get("AGENTE_MODELO", "openai/gpt-oss-120b")
AGENTE_ACTIVO = os.environ.get("AGENTE_ACTIVO", "true").lower() != "false"
DOCS_ACTIVAS = os.environ.get("DOCS_ACTIVAS", "true").lower() != "false"
ORIGENES = [o.strip() for o in os.environ.get("ORIGENES", "*").split(",") if o.strip()]
MAX_PASOS = 5
INSTRUCCIONES_BASE = ("Eres NutriBot, un asistente educativo de nutrición. Responde en español, en pocas frases y en texto plano. "
                      "Usa las herramientas para estimar y no inventes cifras. No diagnostiques ni recetes. "
                      "Solo hablas de nutrición, del sitio y del modelo.")


def _int(nombre, defecto):
    try:
        return int(os.environ.get(nombre, defecto))
    except ValueError:
        return defecto


# ------------------------------------------------------------------ límites de uso (en memoria)
class Limitador:
    def __init__(self, por_min, por_dia, global_dia):
        self.por_min, self.por_dia, self.global_dia = por_min, por_dia, global_dia
        self.lock = threading.Lock()
        self.minuto = defaultdict(deque)
        self.dia = {}
        self.total = [0, 0]  # [día, consultas]

    def permitir(self, ip):
        ahora = time.time()
        hoy = int(ahora // 86400)
        with self.lock:
            if self.total[0] != hoy:
                self.total, self.dia = [hoy, 0], {}
            if self.total[1] >= self.global_dia:
                return "global"
            q = self.minuto[ip]
            while q and ahora - q[0] > 60:
                q.popleft()
            if len(q) >= self.por_min or self.dia.get(ip, 0) >= self.por_dia:
                return "ip"
            q.append(ahora)
            self.dia[ip] = self.dia.get(ip, 0) + 1
            self.total[1] += 1
        return None


lim_agente = Limitador(_int("AGENTE_MAX_POR_MIN", 20), _int("AGENTE_MAX_POR_DIA", 100), _int("AGENTE_MAX_GLOBAL_DIA", 300))
lim_predecir = Limitador(_int("PREDECIR_MAX_POR_MIN", 30), _int("PREDECIR_MAX_POR_DIA", 500), _int("PREDECIR_MAX_GLOBAL_DIA", 3000))


def ip_de(request: Request) -> str:
    # Render agrega la IP real al final de X-Forwarded-For; las anteriores las puede falsificar el cliente
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[-1].strip()
    return request.client.host if request.client else "desconocida"


def controlar(limitador, request, mensaje_global):
    r = limitador.permitir(ip_de(request))
    if r == "ip":
        raise HTTPException(429, "Demasiados mensajes. Espera un momento e inténtalo de nuevo.")
    if r == "global":
        raise HTTPException(429, mensaje_global)


# ------------------------------------------------------------------ modelo y datos
modelo = joblib.load(BASE / "modelo_nutricion.joblib")
meta = json.load(open(BASE / "metadata.json", encoding="utf-8"))
menus = pd.read_csv(BASE / "menus.csv")
try:
    TRAD = json.load(open(BASE / "traducciones_menu.json", encoding="utf-8"))
except OSError:
    TRAD = {}

Genero = Literal["Female", "Male"]
Actividad = Literal["Sedentary", "Lightly Active", "Moderately Active", "Very Active", "Extremely Active"]
Dieta = Literal["Omnivore", "Vegan", "Vegetarian", "Pescatarian"]
Condicion = Literal["Diabetes", "Acne", "Hypertension", "Heart Disease", "Kidney Disease", "Weight Gain"]


class PerfilMenu(BaseModel):
    genero: Genero
    nivel_actividad: Actividad
    preferencia_dietetica: Dieta
    condiciones: List[Condicion] = Field(default_factory=list, max_length=6)


class Perfil(PerfilMenu):
    edad: int = Field(ge=18, le=79)
    peso: float = Field(ge=48, le=119)
    altura: float = Field(ge=150, le=200)


def calcular(p: Perfil) -> dict:
    activas = {c.lower() for c in p.condiciones}
    fila = {"ages": p.edad, "weight": p.peso, "height": p.altura, "gender": p.genero,
            "activity_level": p.nivel_actividad, "dietary_preference": p.preferencia_dietetica}
    for col in meta["features_num"]:
        if col.startswith("has_"):
            fila[col] = int(col[4:].replace("_", " ") in activas)
    X = pd.DataFrame([fila])[meta["features_num"] + meta["features_cat"]]
    res = {t: float(v) for t, v in zip(meta["targets"], modelo.predict(X)[0])}
    for t, (base, razon) in meta["derivados"].items():
        res[t] = res[base] * razon
    return {k: round(v, 1) for k, v in res.items()}


def buscar_menus(p: PerfilMenu, n: int = 1) -> list:
    m = menus[menus["dietary_preference"] == p.preferencia_dietetica]
    if m.empty:
        m = menus
    act = set(p.condiciones)

    def puntos(r):
        enf = {x.strip() for x in str(r["disease"]).split(",")}
        return -len(enf ^ act) + 0.5 * (r["gender"] == p.genero) + 0.5 * (r["activity_level"] == p.nivel_actividad)

    m = m.assign(_p=m.apply(puntos, axis=1)).sort_values("_p", ascending=False, kind="stable")
    m = m.drop_duplicates(subset=["lunch_suggestion", "dinner_suggestion"])
    cols = ["breakfast_suggestion", "lunch_suggestion", "dinner_suggestion", "snack_suggestion"]
    out = []
    for _, r in m.head(n).iterrows():
        v = [TRAD.get(r[c], r[c]) for c in cols]
        out.append({"desayuno": v[0], "almuerzo": v[1], "cena": v[2], "snack": v[3]})
    return out


def buscar_menu(p: PerfilMenu) -> dict:
    return buscar_menus(p, 1)[0]


# ------------------------------------------------------------------ API
app = FastAPI(title="NutriBot API", docs_url="/docs" if DOCS_ACTIVAS else None,
              redoc_url=None, openapi_url="/openapi.json" if DOCS_ACTIVAS else None)
app.add_middleware(CORSMiddleware, allow_origins=ORIGENES, allow_methods=["*"], allow_headers=["*"])


@app.get("/")
def inicio():
    return {"estado": "ok", "servicio": "NutriBot API", "modelo": meta["modelo"]}


@app.post("/predecir")
def predecir(p: Perfil, request: Request):
    controlar(lim_predecir, request, "El servicio alcanzó su límite diario. Vuelve mañana.")
    return {"metas": calcular(p), "menu": buscar_menu(p)}


# ------------------------------------------------------------------ agente
NOTA = ("Estimación orientativa. Error medio de la meta calórica en pruebas: unas 341 kcal. "
        "Sodio en mg por 100 g de alimento. Datos de entrenamiento sintéticos.")
EQ_GENERO = "Female = mujer, Male = hombre"
EQ_ACT = "Sedentary = sedentario, Lightly Active = ligero, Moderately Active = moderado, Very Active = alto, Extremely Active = muy alto"
EQ_DIETA = "Omnivore = omnívora, Vegetarian = vegetariana, Vegan = vegana, Pescatarian = pescetariana"
EQ_COND = ("Hypertension = hipertensión, Heart Disease = enfermedad cardíaca, Kidney Disease = enfermedad renal, "
           "Diabetes = diabetes, Acne = acné, Weight Gain = ganar peso. Lista vacía si no menciona ninguna.")


def _esquema(extra):
    props = {
        "genero": {"type": "string", "enum": ["Female", "Male"], "description": EQ_GENERO},
        "nivel_actividad": {"type": "string", "enum": ["Sedentary", "Lightly Active", "Moderately Active", "Very Active", "Extremely Active"], "description": EQ_ACT},
        "preferencia_dietetica": {"type": "string", "enum": ["Omnivore", "Vegetarian", "Vegan", "Pescatarian"], "description": EQ_DIETA},
        "condiciones": {"type": "array", "items": {"type": "string", "enum": ["Diabetes", "Acne", "Hypertension", "Heart Disease", "Kidney Disease", "Weight Gain"]}, "description": EQ_COND},
    }
    props.update(extra)
    return {"type": "object", "properties": props, "required": [k for k in props if k != "condiciones"]}


HERRAMIENTAS = [
    {"type": "function", "function": {
        "name": "estimar_nutricion",
        "description": "Estima la meta diaria de calorías y macronutrientes con el modelo entrenado. Solo lectura.",
        "parameters": _esquema({"edad": {"type": "integer", "description": "Años, de 18 a 79"},
                                "peso_kg": {"type": "number", "description": "Peso en kg, de 48 a 119"},
                                "altura_cm": {"type": "number", "description": "Altura en cm, de 150 a 200"}})}},
    {"type": "function", "function": {
        "name": "sugerir_menu",
        "description": "Devuelve un menú de ejemplo de un día (desayuno, almuerzo, cena y snack) del conjunto de datos. Solo lectura.",
        "parameters": _esquema({})}},
    {"type": "function", "function": {
        "name": "sugerir_menu_semanal",
        "description": "Devuelve hasta 7 menús de un día distintos del conjunto de datos, para armar un menú semanal de ejemplo. Solo lectura.",
        "parameters": _esquema({})}},
]


def ejecutar_herramienta(nombre, args):
    try:
        if nombre == "estimar_nutricion":
            p = Perfil(edad=args.get("edad"), peso=args.get("peso_kg"), altura=args.get("altura_cm"),
                       genero=args.get("genero"), nivel_actividad=args.get("nivel_actividad"),
                       preferencia_dietetica=args.get("preferencia_dietetica"), condiciones=args.get("condiciones", []))
            return {"metas": calcular(p), "nota": NOTA}
        if nombre in ("sugerir_menu", "sugerir_menu_semanal"):
            p = PerfilMenu(genero=args.get("genero"), nivel_actividad=args.get("nivel_actividad"),
                           preferencia_dietetica=args.get("preferencia_dietetica"), condiciones=args.get("condiciones", []))
            if nombre == "sugerir_menu":
                return {"menu": buscar_menu(p), "nota": "Menú de ejemplo ilustrativo, no es una prescripción."}
            dias = buscar_menus(p, 7)
            return {"menus_por_dia": dias, "cantidad": len(dias),
                    "nota": "Menús de ejemplo del conjunto de datos, no ajustados a las calorías ni a los macros de la persona. No son una prescripción."}
        return {"error": "Herramienta desconocida."}
    except ValidationError:
        return {"error": "Datos inválidos o fuera de rango (edad 18-79, peso 48-119 kg, altura 150-200 cm). Pide al usuario que los revise."}
    except Exception:
        return {"error": "No se pudo calcular. Pide al usuario que revise los datos."}


def limpiar(texto):
    # el sitio muestra texto plano: se quitan negritas, encabezados y viñetas de Markdown
    texto = re.sub(r"[*_`#]+", "", texto)
    texto = re.sub(r"(?m)^\s*[•·]\s*", "- ", texto)
    return texto.strip()


def leer_instrucciones():
    txt = os.environ.get("INSTRUCCIONES", "").strip()
    if not txt:
        try:
            txt = Path("/etc/secrets/instrucciones.txt").read_text(encoding="utf-8").strip()
        except OSError:
            txt = ""
    return txt or INSTRUCCIONES_BASE


class Mensaje(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class Consulta(BaseModel):
    mensajes: List[Mensaje] = Field(min_length=1, max_length=12)


@app.post("/agente")
def agente(consulta: Consulta, request: Request):
    if not AGENTE_ACTIVO:
        raise HTTPException(503, "El agente está temporalmente fuera de servicio.")
    if not GROQ_API_KEY:
        raise HTTPException(503, "El agente no está configurado.")
    if consulta.mensajes[-1].role != "user":
        raise HTTPException(422, "El último mensaje debe ser del usuario.")
    if any(m.role == "user" and len(m.content) > 500 for m in consulta.mensajes):
        raise HTTPException(422, "Cada mensaje del usuario puede tener hasta 500 caracteres.")
    controlar(lim_agente, request, "El agente alcanzó su límite diario. Vuelve mañana.")

    msgs = [{"role": "system", "content": leer_instrucciones()}] + [m.model_dump() for m in consulta.mensajes]
    extra = {"reasoning_effort": "low"} if "gpt-oss" in MODELO_LLM else {}
    try:
        cliente = OpenAI(api_key=GROQ_API_KEY, base_url="https://api.groq.com/openai/v1", timeout=30)
        for _ in range(MAX_PASOS):
            r = cliente.chat.completions.create(model=MODELO_LLM, messages=msgs, tools=HERRAMIENTAS,
                                                temperature=0.3, max_tokens=1500, extra_body=extra)
            m = r.choices[0].message
            if not m.tool_calls:
                texto = limpiar(m.content or "")
                return {"respuesta": texto or "No pude generar una respuesta. Intenta reformular tu pregunta."}
            msgs.append({"role": "assistant", "content": m.content or "", "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in m.tool_calls]})
            for c in m.tool_calls:
                try:
                    args = json.loads(c.function.arguments or "{}")
                except ValueError:
                    args = {}
                msgs.append({"role": "tool", "tool_call_id": c.id,
                             "content": json.dumps(ejecutar_herramienta(c.function.name, args), ensure_ascii=False)})
        return {"respuesta": "No logré completar la consulta. Intenta con una pregunta más sencilla."}
    except RateLimitError:
        raise HTTPException(503, "El agente está saturado. Espera unos minutos e inténtalo de nuevo.")
    except Exception as e:
        print("Error del agente:", type(e).__name__)  # no se registra el contenido de los mensajes
        raise HTTPException(502, "No fue posible consultar al agente.")
