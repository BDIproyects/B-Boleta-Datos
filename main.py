# backend/main.py
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import httpx
from dotenv import load_dotenv
import os

load_dotenv()

API_TOKEN = os.getenv("API_TOKEN")
if not API_TOKEN:
    raise RuntimeError("API_TOKEN no encontrado en .env")

API_BASE_URL = "https://dniruc.apisperu.com/api/v1"

app = FastAPI(title="Validador RUC/DNI - Unificado")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://f-boleta-datos.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/validate")
async def validate_document(numero: str = Query(..., min_length=8, max_length=11)):
    numero = numero.strip()
    
    if not numero.isdigit():
        raise HTTPException(status_code=400, detail="El número debe contener solo dígitos.")

    if len(numero) == 8:
        # Es DNI
        url = f"{API_BASE_URL}/dni/{numero}"
        tipo = "DNI"
    elif len(numero) == 11:
        # Es RUC
        url = f"{API_BASE_URL}/ruc/{numero}"
        tipo = "RUC"
    else:
        raise HTTPException(status_code=400, detail="El número debe tener 8 dígitos (DNI) o 11 dígitos (RUC).")

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params={"token": API_TOKEN}, timeout=10.0)

        if response.status_code == 200:
            data = response.json()
            if tipo == "DNI":
                nombre_completo = f"{data.get('nombres', '')} {data.get('apellidoPaterno', '')} {data.get('apellidoMaterno', '')}".strip()
                return {
                    "valid": True,
                    "type": "DNI",
                    "numero": numero,
                    "nombre": nombre_completo,
                    "estado": "Activo"  # RENIEC no devuelve estado, asumimos Activo
                }
            else:  # RUC
                return {
                    "valid": True,
                    "type": "RUC",
                    "numero": numero,
                    "nombre": data.get("razonSocial", "").strip(),
                    "estado": data.get("estado", "Desconocido")
                }
        elif response.status_code == 404:
            return {
                "valid": False,
                "type": tipo,
                "numero": numero,
                "nombre": "",
                "estado": "No encontrado"
            }
        else:
            print(f"[{tipo}] Error {response.status_code}: {response.text}")
            raise HTTPException(status_code=502, detail=f"Error {response.status_code} en API externa")
    except httpx.RequestError as e:
        raise HTTPException(status_code=500, detail=f"Error de conexión: {str(e)}")