const BOT_ENDPOINT = document.body.dataset.apiUrl || "http://127.0.0.1:5000/bot";
const MAX_HISTORY = 8;

const INITIAL_CHIPS = [
  "Necesito desahogarme",
  "Me cuesta concentrarme",
  "Busco una pausa breve",
  "Solo quiero platicar"
];

const FOLLOWUP_CHIPS = [
  "Seguir hablando de esto",
  "Probar una pausa de respiración",
  "Cambiar de tema"
];

const chatStream = document.getElementById("chatStream");
const checkinStrip = document.querySelector(".checkin-strip");
const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const btnSend = document.getElementById("btnSend");
const btnReset = document.getElementById("btnReset");
const btnHelp = document.getElementById("btnHelp");
const helpBanner = document.getElementById("helpBanner");

const chatHistory = [];
let isBusy = false;

function nowTime() {
  return new Date().toLocaleTimeString("es-MX", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function pushHistory(role, text) {
  const clean = (text || "").trim();
  if (!clean) return;
  chatHistory.push({ role, text: clean });
  if (chatHistory.length > MAX_HISTORY) {
    chatHistory.splice(0, chatHistory.length - MAX_HISTORY);
  }
}

function scrollToBottom() {
  chatStream.scrollTop = chatStream.scrollHeight;
}

function clearChips() {
  chatStream.querySelectorAll(".chips-wrap").forEach((el) => el.remove());
}

function hideCheckinBar() {
  if (checkinStrip) {
    checkinStrip.hidden = true;
  }
}

function showCheckinBar() {
  if (checkinStrip) {
    checkinStrip.hidden = false;
  }
}

function appendMessage(role, text, { isError = false, retryText = "", isMoodCheckin = false } = {}) {
  const article = document.createElement("article");
  article.className = `msg-article ${role === "user" ? "user" : "bot"}`;

  const bubble = document.createElement("div");
  bubble.className = isError ? "bubble is-error" : "bubble";
  bubble.textContent = text;
  article.appendChild(bubble);

  const time = document.createElement("span");
  time.className = "msg-time";
  time.textContent = nowTime();
  article.appendChild(time);

  if (isError && retryText) {
    const retryBtn = document.createElement("button");
    retryBtn.type = "button";
    retryBtn.className = "retry-btn";
    retryBtn.textContent = "Reintentar";
    retryBtn.addEventListener("click", () => {
      article.remove();
      sendMessage(retryText, { isRetry: true, isMoodCheckin });
    });
    article.appendChild(retryBtn);
  }

  chatStream.appendChild(article);
  scrollToBottom();
}

function appendChips(items) {
  clearChips();
  if (!items || !items.length) return;

  const wrap = document.createElement("div");
  wrap.className = "chips-wrap";
  wrap.setAttribute("role", "group");
  wrap.setAttribute("aria-label", "Sugerencias de respuesta");

  items.forEach((label) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip-btn";
    btn.textContent = label;
    btn.addEventListener("click", () => {
      if (isBusy) return;
      sendMessage(label);
    });
    wrap.appendChild(btn);
  });

  chatStream.appendChild(wrap);
  scrollToBottom();
}

function showTyping() {
  const article = document.createElement("article");
  article.className = "msg-article bot";
  article.id = "typingIndicator";

  const box = document.createElement("div");
  box.className = "typing-row";
  box.setAttribute("role", "status");

  const text = document.createElement("span");
  text.textContent = "Escribiendo...";

  const dots = document.createElement("span");
  dots.className = "dots";
  dots.setAttribute("aria-hidden", "true");
  dots.innerHTML = "<span></span><span></span><span></span>";

  box.appendChild(text);
  box.appendChild(dots);
  article.appendChild(box);
  chatStream.appendChild(article);
  scrollToBottom();
}

function hideTyping() {
  const el = document.getElementById("typingIndicator");
  if (el) el.remove();
}

function setBusy(busy) {
  isBusy = busy;
  btnSend.disabled = busy;
  messageInput.disabled = busy;
  chatStream.querySelectorAll(".chip-btn").forEach((chip) => {
    chip.disabled = busy;
  });
  if (!busy) {
    messageInput.focus();
  }
}

async function sendMessage(rawText, { isRetry = false, isMoodCheckin = false } = {}) {
  const text = (rawText || "").trim();
  if (!text || isBusy) return;

  hideCheckinBar();
  clearChips();

  if (!isRetry) {
    appendMessage("user", text);
    pushHistory("user", text);
  }

  setBusy(true);
  showTyping();

  try {
    const response = await fetch(BOT_ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: text,
        history: chatHistory.slice(0, -1),
        is_mood_checkin: Boolean(isMoodCheckin),
      }),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    const reply = (data.response || "").trim() || "Aquí estoy para escucharte. ¿Quieres contarme un poco más?";

    hideTyping();
    pushHistory("model", reply);
    appendMessage("bot", reply);

    if (data.crisis_alert) {
      helpBanner.hidden = false;
      btnHelp.setAttribute("aria-expanded", "true");
    }

    appendChips(FOLLOWUP_CHIPS);
  } catch (err) {
    console.error("Error al conectar con /bot:", err);
    hideTyping();
    appendMessage(
      "bot",
      "No pude conectar con el servidor en este momento. Puedes intentarlo de nuevo.",
      { isError: true, retryText: text, isMoodCheckin }
    );
  } finally {
    setBusy(false);
  }
}

function startSession(isReset = false) {
  chatHistory.length = 0;
  chatStream.innerHTML = "";
  showCheckinBar();

  document.querySelectorAll(".mood-pill").forEach((btn) => {
    btn.setAttribute("aria-pressed", "false");
  });

  const greeting = isReset
    ? "Iniciamos de nuevo. ¿Qué te gustaría conversar ahora?"
    : "Hola, qué bueno tener este espacio contigo. ¿Cómo está tu día o qué te gustaría platicar?";

  appendMessage("bot", greeting);
  appendChips(INITIAL_CHIPS);
}

document.querySelectorAll(".mood-pill").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (isBusy) return;
    document.querySelectorAll(".mood-pill").forEach((b) => b.setAttribute("aria-pressed", "false"));
    btn.setAttribute("aria-pressed", "true");
    hideCheckinBar();
    sendMessage(btn.dataset.prompt, { isMoodCheckin: true });
  });
});

btnHelp.addEventListener("click", () => {
  const expanded = btnHelp.getAttribute("aria-expanded") === "true";
  btnHelp.setAttribute("aria-expanded", String(!expanded));
  helpBanner.hidden = expanded;
});

btnReset.addEventListener("click", () => {
  if (isBusy) return;
  startSession(true);
});

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = messageInput.value;
  messageInput.value = "";
  sendMessage(text);
});

startSession(false);
