import json
from pathlib import Path
from typing import List, Literal

import joblib
import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BASE = Path(__file__).parent / "artefactos"
modelo = joblib.load(BASE / "modelo_nutricion.joblib")
meta = json.load(open(BASE / "metadata.json", encoding="utf-8"))
menus = pd.read_csv(BASE / "menus.csv")

app = FastAPI(title="NutriBot API")
# Demostración: cualquiera puede llamar la API. En producción, limita allow_origins a la URL de tu sitio.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class Perfil(BaseModel):
    edad: int = Field(ge=18, le=79)
    peso: float = Field(ge=48, le=119)
    altura: float = Field(ge=150, le=200)
    genero: Literal["Female", "Male"]
    nivel_actividad: Literal["Sedentary", "Lightly Active", "Moderately Active", "Very Active", "Extremely Active"]
    preferencia_dietetica: Literal["Omnivore", "Vegan", "Vegetarian", "Pescatarian"]
    condiciones: List[Literal["Diabetes", "Acne", "Hypertension", "Heart Disease", "Kidney Disease", "Weight Gain"]] = []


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


def buscar_menu(p: Perfil) -> dict:
    m = menus[menus["dietary_preference"] == p.preferencia_dietetica]
    if m.empty:
        m = menus
    act = set(p.condiciones)

    def puntos(r):
        enf = {x.strip() for x in str(r["disease"]).split(",")}
        return -len(enf ^ act) + 0.5 * (r["gender"] == p.genero) + 0.5 * (r["activity_level"] == p.nivel_actividad)

    r = m.loc[m.apply(puntos, axis=1).idxmax()]
    return {"desayuno": r.get("breakfast_suggestion"), "almuerzo": r.get("lunch_suggestion"),
            "cena": r.get("dinner_suggestion"), "snack": r.get("snack_suggestion")}


@app.get("/")
def inicio():
    return {"estado": "ok", "servicio": "NutriBot API", "modelo": meta["modelo"]}


@app.post("/predecir")
def predecir(p: Perfil):
    return {"metas": calcular(p), "menu": buscar_menu(p)}
