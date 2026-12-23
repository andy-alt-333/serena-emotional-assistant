# Serena — Chatbot híbrido de apoyo emocional

Asistente conversacional de bienestar emocional diario con interfaz web limpia, botones de check-in de ánimo, chips de seguimiento, banner de ayuda y detección de alertas de crisis.

## Arquitectura
- **Clasificación local (Bi-LSTM + `intent.json`):** Atiende intenciones base y check-ins (`Saludo`, `Despedida`, `SolicitudUsuarioAyudaEmocional`, `EstadoAnimoPositivo`, `EstadoAnimoCansancio`, `EstadoAnimoCargaMental`).
- **Generación empática (Gemini):** `llm_service.py` complementa el diálogo manteniendo contexto reciente.
- **Respaldo seguro:** Si el LLM no está disponible o falla la red, el backend responde con un fallback coherente sin romper el flujo.
- **Frontend desacoplado:** `index.html`, `styles.css` y `app.js` consumen el endpoint `POST /bot` (enviando `message`, `history` y `is_mood_checkin`).

## Estructura del proyecto
```text
chatbot/
├── app.py
├── llm_service.py
├── intent.json
├── index.html
├── styles.css
├── app.js
├── .env.example
└── .gitignore
