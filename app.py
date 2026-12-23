import os
import json
import re
import random
import numpy as np
import tensorflow as tf
from flask import Flask, jsonify, request
from flask_cors import CORS
from llm_service import generar_respuesta_llm

app = Flask(__name__)
CORS(app)

# Probabilidad mínima requerida para aceptar una intención predicha
UMBRAL_CONFIANZA = 0.60

# Intenciones cortas o rutinarias que coinciden con las etiquetas de intent.json
INTENTS_RUTINARIOS = {"Saludo", "Despedida"}

# Etiquetas que deben activar el aviso de crisis en el frontend
INTENTS_CRISIS = {"crisis", "suicidio", "autolesion"}

# Leer el dataset (con UTF-8 para conservar tildes, ñ y signos en español)
with open('intent.json', encoding='utf-8') as file:
    data = json.load(file)


# Función para preprocesar el texto
def preprocesar_texto(texto):
    texto = texto.lower()
    texto = re.sub(r"[^a-záéíóúñü0-9\s]", ' ', texto)
    texto = re.sub(r'[ ]+', ' ', texto)
    return texto.strip()


# Procesar los datos de entrada y salida
inputs, targets = [], []
intent_doc = {}

for intent in data.get('intents', []):
    intent_name = intent['intention']
    intent_doc[intent_name] = intent.get('responses', [])
    for text in intent.get('text', []):
        inputs.append(preprocesar_texto(text))
        targets.append(intent_name)

# Tokenizar los datos de entrada
tokenizer = tf.keras.preprocessing.text.Tokenizer(filters='', oov_token='<unk>')
tokenizer.fit_on_texts(inputs)
input_sequences = tokenizer.texts_to_sequences(inputs)
max_seq_length = max((len(seq) for seq in input_sequences), default=1)
padded_inputs = tf.keras.preprocessing.sequence.pad_sequences(
    input_sequences, maxlen=max_seq_length, padding='pre'
)

# Crear los datos de salida categóricos
sorted_intents = sorted(set(targets))
word_to_index = {word: idx for idx, word in enumerate(sorted_intents)}
index_to_word = {idx: word for word, idx in word_to_index.items()}
num_classes = len(word_to_index)
categorical_targets = tf.keras.utils.to_categorical(
    [word_to_index[target] for target in targets], num_classes=num_classes
)

# Definir la arquitectura del modelo
model = tf.keras.Sequential([
    tf.keras.layers.Embedding(len(tokenizer.word_index) + 1, 512),
    tf.keras.layers.Bidirectional(tf.keras.layers.LSTM(128, dropout=0.2)),
    tf.keras.layers.Dense(128, activation='relu'),
    tf.keras.layers.Dropout(0.5),
    tf.keras.layers.Dense(num_classes, activation='softmax')
])

# Compilar y entrenar el modelo (se mantiene intacto para no alterar tu flujo actual)
model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])
model.summary()
model.fit(padded_inputs, categorical_targets, epochs=20)


# Definir la función de respuesta local (Bi-LSTM + coincidencias de intent.json)
def responder(sentence):
    limpia = preprocesar_texto(sentence)
    if not limpia:
        return "Escribe un mensaje para poder ayudarte.", "vacio", 0.0

    for intent in data.get('intents', []):
        if limpia in [preprocesar_texto(text) for text in intent.get('text', [])] and intent.get('responses'):
            return random.choice(intent['responses']), intent['intention'], 1.0

    tokens = [tokenizer.word_index.get(word, tokenizer.word_index['<unk>']) for word in limpia.split()]
    padded_tokens = tf.keras.preprocessing.sequence.pad_sequences([tokens], maxlen=max_seq_length, padding='pre')
    prediction = model.predict(padded_tokens, verbose=0)[0]
    predicted_class_idx = int(np.argmax(prediction))
    confianza = float(prediction[predicted_class_idx])
    predicted_intent = index_to_word[predicted_class_idx]

    if confianza < UMBRAL_CONFIANZA:
        return (
            "No estoy seguro de haber entendido bien. ¿Puedes contarme un poco más o decirlo de otra forma?",
            "baja_confianza",
            confianza,
        )

    if not intent_doc.get(predicted_intent):
        return "Aún no tengo respuestas configuradas para esa intención.", predicted_intent, confianza

    return random.choice(intent_doc[predicted_intent]), predicted_intent, confianza


def debe_usar_llm(mensaje, intent_tag, confianza, history):
    texto_limpio = mensaje.strip()
    palabras = len(texto_limpio.split())

    # Resolver saludos o despedidas breves directo con la Bi-LSTM cuando la confianza es suficiente
    if intent_tag in INTENTS_RUTINARIOS and palabras <= 6 and confianza >= UMBRAL_CONFIANZA:
        return False

    # Mensajes más largos o preguntas abiertas aprovechan mejor el LLM
    if palabras >= 10 or texto_limpio.endswith("?"):
        return True

    # Si ya hay historial previo, mantener continuidad conversacional con el LLM
    if len(history) >= 2:
        return True

    # Si la Bi-LSTM tuvo baja confianza o no encontró intención clara, delegar al LLM
    if intent_tag == "baja_confianza" or confianza < UMBRAL_CONFIANZA:
        return True

    return False


# Ruta para recibir las solicitudes POST
@app.route('/bot', methods=['POST'])
def chatbot_response():
    payload = request.get_json(silent=True) or {}
    user_input = payload.get('message', '')
    if not isinstance(user_input, str):
        return jsonify({'error': "El campo 'message' debe ser texto."}), 400

    history = payload.get('history')
    if not isinstance(history, list):
        history = []

    is_mood_checkin = bool(payload.get('is_mood_checkin', False))

    respuesta_local, intent, confianza = responder(user_input)
    crisis_alert = intent.lower() in INTENTS_CRISIS

    if intent == "vacio":
        return jsonify({
            'response': respuesta_local,
            'source': 'local',
            'intent': intent,
            'confidence': round(confianza, 3),
            'crisis_alert': False,
        })

    if is_mood_checkin or debe_usar_llm(user_input, intent, confianza, history):
        respuesta_llm, source = generar_respuesta_llm(
            message=user_input,
            history=history,
            fallback_text=respuesta_local,
        )
        return jsonify({
            'response': respuesta_llm,
            'source': source,
            'intent': intent,
            'confidence': round(confianza, 3),
            'crisis_alert': crisis_alert,
        })

    return jsonify({
        'response': respuesta_local,
        'source': 'bilstm',
        'intent': intent,
        'confidence': round(confianza, 3),
        'crisis_alert': crisis_alert,
    })


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
