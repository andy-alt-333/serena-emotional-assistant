import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Cargar variables desde .env si existe
load_dotenv()

SYSTEM_PROMPT = """
Eres un acompañante empático y tranquilo dentro de un espacio de apoyo emocional.
- Escucha sin juzgar, valida lo que siente la persona y responde con calidez y claridad.
- Mantén respuestas breves o moderadas (no abrumes con muros de texto) y haz preguntas abiertas suaves cuando ayude a reflexionar.
- No des diagnósticos médicos ni psicológicos; si percibes señales de crisis o peligro grave, anima con calma a buscar apoyo profesional o redes cercanas.
- Responde siempre en español natural.
""".strip()

# Modelo rápido y adecuado para conversación en el nivel gratuito
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def _construir_contents(history: list[dict] | None, current_message: str) -> list[types.Content]:
    """Convierte el historial reciente + mensaje actual al formato del SDK google-genai."""
    contents: list[types.Content] = []

    if isinstance(history, list):
        # Limitamos a los últimos 10 turnos para mantener contexto sin inflar tokens
        for item in history[-10:]:
            if not isinstance(item, dict):
                continue
            role = "model" if item.get("role") in ("model", "assistant", "bot") else "user"
            text = (item.get("text") or "").strip()
            if text:
                contents.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=text)],
                    )
                )

    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=current_message.strip())],
        )
    )
    return contents


def generar_respuesta_llm(
    message: str,
    history: list[dict] | None = None,
    fallback_text: str | None = None,
) -> tuple[str, str]:
    """
    Devuelve una tupla: (respuesta, source)
    donde source es 'llm' si respondió el modelo, o 'fallback' si hubo respaldo.
    """
    respaldo = fallback_text or (
        "Te escucho. Ahora mismo no pude conectar con el servicio de conversación, "
        "pero cuéntame un poco más de cómo te sientes y seguimos desde aquí."
    )

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return respaldo, "fallback"

    try:
        client = genai.Client(api_key=api_key)
        contents = _construir_contents(history, message)

        response = client.models.generate_content(
            model=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL),
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.7,
                max_output_tokens=300,
            ),
        )

        texto_respuesta = (response.text or "").strip()
        if not texto_respuesta:
            return respaldo, "fallback"

        return texto_respuesta, "llm"

    except Exception as exc:
        print(f"[llm_service] Error al llamar a Gemini: {exc}")
        return respaldo, "fallback"