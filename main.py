import fitz  # PyMuPDF
import os
import base64
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

# Definimos la estructura de los datos que va a recibir la API
class PDFInput(BaseModel):
    base64_string: str
    dpi: int = 120  # Si no mandan DPI, por defecto usa 120

def comprimir_forzado_pdf_bytes(pdf_bytes, dpi=120):
    """
    Recibe los bytes de un PDF, lo procesa usando el directorio /tmp,
    y devuelve los bytes del PDF optimizado.
    """
    # Abrimos el PDF desde los bytes en memoria
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    nuevo_doc = fitz.open()
    archivos_temporales = []
    
    # En Render y entornos Linux, /tmp es la carpeta segura para escribir archivos temporales
    carpeta_temporal = "/tmp"
    if not os.path.exists(carpeta_temporal):
        carpeta_temporal = "."  # Respaldo por si lo pruebas localmente en Windows

    for numero_pagina in range(len(doc)):
        pagina = doc[numero_pagina]
        matriz = fitz.Matrix(dpi / 72, dpi / 72)
        pixmap = pagina.get_pixmap(matrix=matriz)
        
        # Ruta del archivo temporal
        nombre_temporal = os.path.join(carpeta_temporal, f"temp_pag_{numero_pagina}.jpg")
        pixmap.save(nombre_temporal)
        archivos_temporales.append(nombre_temporal)
        
        img_doc = fitz.open(nombre_temporal)
        pdf_bytes_img = img_doc.convert_to_pdf()
        img_doc.close()
        
        temp_pdf = fitz.open("pdf", pdf_bytes_img)
        nuevo_doc.insert_pdf(temp_pdf)
        temp_pdf.close()

    # Guardamos el nuevo documento en los bytes de memoria en lugar de un archivo en disco
    pdf_optimizado_bytes = nuevo_doc.tobytes(garbage=4, deflate=True)
    
    nuevo_doc.close()
    doc.close()
    
    # Limpieza estricta de imágenes
    for archivo in archivos_temporales:
        if os.path.exists(archivo):
            os.remove(archivo)
            
    return pdf_optimizado_bytes


@app.post("/comprimir-pdf")
def comprimir_pdf_endpoint(data: PDFInput):
    try:
        # 1. Decodificar el string base64 que envió el usuario a bytes
        # Removemos posibles encabezados como 'data:application/pdf;base64,' si vienen incluidos
        pure_base64 = data.base64_string.split(",")[-1]
        pdf_original_bytes = base64.b64decode(pure_base64)
    except Exception:
        raise HTTPException(status_code=400, detail="La cadena Base64 proporcionada no es válida.")

    try:
        # 2. Procesar y optimizar el PDF
        pdf_comprimido_bytes = comprimir_forzado_pdf_bytes(pdf_original_bytes, dpi=data.dpi)
        
        # 3. Volver a codificar el resultado en Base64 string para responder
        base64_resultado = base64.b64encode(pdf_comprimido_bytes).decode("utf-8")
        
        return {
            "status": "success",
            "message": "PDF optimizado correctamente",
            "base64_resultado": base64_resultado
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error procesando el PDF: {str(e)}")

@app.get("/")
def index():
    return {"status": "online", "message": "Compresor de PDF activo"}