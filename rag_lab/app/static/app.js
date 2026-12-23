const storeKey = "danon-chats";

const messagesEl = document.querySelector("#messages");
const historyEl = document.querySelector("#history");
const textEl = document.querySelector("#text");
const fileEl = document.querySelector("#file");
const pendingEl = document.querySelector("#pending");
const micBtn = document.querySelector("#mic");
const form = document.querySelector("#composer");
const modeButtons = document.querySelectorAll("[data-mode]");
const avatarVideo = document.querySelector("#avatar-video");
const avatarPanel = document.querySelector("#avatar-panel");
const chatMain = document.querySelector("#chat-main");
const xrayView = document.querySelector("#xray-view");
const xrayDrop = document.querySelector("#xray-drop");
const xrayFile = document.querySelector("#xray-file");
const xrayConf = document.querySelector("#xray-conf");
const xrayConfVal = document.querySelector("#xray-conf-val");
const xrayStatusEl = document.querySelector("#xray-status");
const xrayWrap = document.querySelector("#xray-wrap");
const xrayCanvas = document.querySelector("#xray-canvas");
const xrayList = document.querySelector("#xray-list");
const xraySummary = document.querySelector("#xray-summary");
const xrayVerdict = document.querySelector("#xray-verdict");
const xrayDetail = document.querySelector("#xray-detail");
const xrayCount = document.querySelector("#xray-count");
const xrayMs = document.querySelector("#xray-ms");
const xraySize = document.querySelector("#xray-size");
const toastEl = document.querySelector("#toast");
const settingsEl = document.querySelector("#settings");
const settingsOpen = document.querySelector("#settings-open");
const settingsClose = document.querySelector("#settings-close");
const voiceListEl = document.querySelector("#voice-list");
const voiceNameEl = document.querySelector("#voice-name");
const voiceFileEl = document.querySelector("#voice-file");
const voiceStatusEl = document.querySelector("#voice-status");
const snowCanvas = document.querySelector("#snow");
const snowToggle = document.querySelector("#snow-toggle");
const newyearToggle = document.querySelector("#newyear-toggle");
const garlandCanvas = document.querySelector("#garland");
const garlandUi = document.querySelector("#garland-ui");
const garlandModeBtn = document.querySelector("#garland-mode-btn");
const garlandModeLabel = document.querySelector("#garland-mode-label");
const garlandMenu = document.querySelector("#garland-menu");

let chats = loadChats();
let mode = "chat";
let currentId = chats.find((chat) => chat.mode === "chat")?.id || null;
let pendingFile = null;
let pendingUrl = "";
let avatarToken = 0;
let avatarWatchdog = null;
let avatarVisible = false;
let avatarIdle = false;

function loadChats() {
  try {
    return JSON.parse(localStorage.getItem(storeKey)) || [];
  } catch {
    return [];
  }
}

function saveChats() {
  try {
    const slim = chats.slice(0, 40).map((chat) => ({
      ...chat,
      messages: chat.messages.slice(-60).map((message) => {
        const copy = { ...message };
        if (copy.media?.url?.startsWith("blob:")) copy.media = null;
        if (copy.image?.startsWith("data:")) copy.image = null;
        if (copy.images?.length) copy.images = copy.images.filter((url) => !String(url).startsWith("data:"));
        return copy;
      }),
    }));
    localStorage.setItem(storeKey, JSON.stringify(slim));
  } catch {
    /* ignore quota */
  }
}

function uid() {
  return Math.random().toString(36).slice(2, 10);
}

function currentChat() {
  return chats.find((chat) => chat.id === currentId) || null;
}

function titleFor(chatMode) {
  return { chat: "Новый чат", avatar: "Аватар", photo: "Фото", cinema: "Кино", knitu: "КНИТУ" }[chatMode] || "Новый чат";
}

function makeChat(chatMode) {
  const chat = { id: uid(), mode: chatMode, title: titleFor(chatMode), messages: [] };
  chats.unshift(chat);
  currentId = chat.id;
  mode = chatMode;
  saveChats();
  render();
  return chat;
}

function deleteChat(id) {
  const index = chats.findIndex((chat) => chat.id === id);
  if (index === -1) return;
  const removingCurrent = currentId === id;
  chats.splice(index, 1);
  if (!chats.length) {
    makeChat("chat");
    return;
  }
  if (removingCurrent) {
    stopAvatar();
    const next = chats[Math.min(index, chats.length - 1)];
    currentId = next.id;
    mode = next.mode;
  }
  saveChats();
  render();
  toast("Чат удалён");
}

function openMode(nextMode) {
  stopAvatar();
  clearPending();
  mode = nextMode;
  if (nextMode === "xray") {
    render();
    return;
  }
  const existing = chats.find((chat) => chat.mode === nextMode);
  if (existing) currentId = existing.id;
  else makeChat(nextMode);
  render();
}

function toast(message) {
  toastEl.textContent = message;
  toastEl.hidden = false;
  clearTimeout(toastEl._timer);
  toastEl._timer = setTimeout(() => {
    toastEl.hidden = true;
  }, 3500);
}

function renderHistory() {
  historyEl.replaceChildren();
  chats.forEach((chat) => {
    const row = document.createElement("div");
    row.className = "chat-row";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "chat-link" + (mode !== "xray" && chat.id === currentId ? " is-active" : "");
    button.textContent = chat.title;
    button.title = chat.title;
    button.addEventListener("click", () => {
      stopAvatar();
      mode = chat.mode;
      currentId = chat.id;
      clearPending();
      render();
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "chat-delete";
    remove.title = "Удалить чат";
    remove.setAttribute("aria-label", "Удалить чат");
    remove.textContent = "×";
    remove.addEventListener("click", (event) => {
      event.stopPropagation();
      deleteChat(chat.id);
    });
    row.append(button, remove);
    historyEl.append(row);
  });
  modeButtons.forEach((button) => button.classList.toggle("is-active", button.dataset.mode === mode));
}

function renderMessages() {
  messagesEl.replaceChildren();
  const chat = currentChat();
  if (!chat) return;
  chat.messages.forEach((message) => {
    const article = document.createElement("article");
    article.className = `bubble ${message.role === "user" ? "user" : "assistant"}`;
    if (message.media?.url) {
      const media = document.createElement(message.media.kind === "video" ? "video" : "img");
      media.src = message.media.url;
      if (message.media.kind === "video") media.controls = true;
      article.append(media);
    }
    if (message.image) {
      const image = document.createElement("img");
      image.src = message.image;
      article.append(image);
    }
    (message.images || []).forEach((url) => {
      if (url === message.image) return;
      const image = document.createElement("img");
      image.src = url;
      article.append(image);
    });
    if (message.video) {
      const video = document.createElement("video");
      video.src = message.video;
      video.controls = true;
      video.playsInline = true;
      article.append(video);
    }
    if (message.content) {
      const text = document.createElement("div");
      text.textContent = message.content;
      article.append(text);
    }
    messagesEl.append(article);
  });
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function render() {
  document.body.dataset.mode = mode;
  const isXray = mode === "xray";
  chatMain.hidden = isXray;
  xrayView.hidden = !isXray;
  const showAvatar = mode === "avatar" || mode === "knitu";
  avatarPanel.hidden = !showAvatar;
  if (showAvatar !== avatarVisible) {
    avatarVisible = showAvatar;
    if (showAvatar) idleAvatar();
    else stopAvatar();
  }
  const placeholders = {
    chat: "Напиши вопрос",
    avatar: "Спроси аватара",
    photo: "Спроси про фото",
    cinema: "Что сказать в видео?",
    knitu: "Вопрос по КНИТУ",
  };
  textEl.placeholder = placeholders[mode] || "Напиши вопрос";
  const withFile = mode === "chat" || mode === "photo" || mode === "cinema";
  fileEl.disabled = !withFile;
  fileEl.accept = mode === "photo" || mode === "cinema" ? "image/*" : "image/*,video/*";
  micBtn.hidden = mode === "cinema" || isXray;
  document.querySelector("#attach-label").hidden = !withFile;
  renderHistory();
  renderMessages();
}

function clearPending() {
  if (pendingUrl) URL.revokeObjectURL(pendingUrl);
  pendingFile = null;
  pendingUrl = "";
  fileEl.value = "";
  pendingEl.hidden = true;
  pendingEl.replaceChildren();
}

fileEl.addEventListener("change", () => {
  const file = fileEl.files[0];
  if (!file) return;
  if (pendingUrl) URL.revokeObjectURL(pendingUrl);
  pendingFile = file;
  pendingUrl = URL.createObjectURL(file);
  pendingEl.hidden = false;
  pendingEl.replaceChildren();
  const media = file.type.startsWith("video/") ? document.createElement("video") : document.createElement("img");
  media.src = pendingUrl;
  const remove = document.createElement("button");
  remove.type = "button";
  remove.textContent = "×";
  remove.addEventListener("click", clearPending);
  pendingEl.append(media, remove);
});

function idleAvatar() {
  clearTimeout(avatarWatchdog);
  avatarWatchdog = null;
  avatarVideo.onerror = null;
  avatarVideo.onended = null;
  avatarVideo.muted = true;
  avatarVideo.loop = true;
  if (!avatarIdle) {
    avatarIdle = true;
    avatarVideo.src = "/api/avatar/idle?v=54";
  }
  avatarVideo.play().catch(() => {});
}

function stopAvatar() {
  avatarToken += 1;
  clearTimeout(avatarWatchdog);
  avatarWatchdog = null;
  avatarVideo.onended = null;
  avatarVideo.onerror = null;
  avatarVideo.pause();
  avatarVideo.removeAttribute("src");
  avatarVideo.load();
  avatarVisible = false;
  avatarIdle = false;
}

async function speakAvatar(text) {
  if (!text) return;
  const token = ++avatarToken;
  let fellBack = false;
  const fallback = () => {
    if (fellBack || token !== avatarToken) return;
    fellBack = true;
    speakAvatarFile(text, token);
  };
  avatarVideo.loop = false;
  avatarVideo.muted = false;
  avatarIdle = false;
  avatarVideo.onended = idleAvatar;
  avatarVideo.onerror = fallback;
  clearTimeout(avatarWatchdog);
  avatarWatchdog = setTimeout(() => {
    if (token === avatarToken) idleAvatar();
  }, Math.min(18000, Math.max(5000, text.length * 110 + 3000)));
  avatarVideo.src = `/api/avatar/stream?text=${encodeURIComponent(text)}&v=${Date.now()}`;
  try {
    await avatarVideo.play();
  } catch {
    fallback();
  }
}

async function speakAvatarFile(text, token) {
  try {
    const response = await fetch("/api/avatar/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "avatar");
    if (token !== avatarToken) return;
    avatarVideo.onerror = null;
    avatarVideo.loop = false;
    avatarVideo.muted = false;
    avatarIdle = false;
    avatarVideo.src = data.video;
    avatarVideo.onended = idleAvatar;
    await avatarVideo.play().catch(() => {});
  } catch (error) {
    if (token === avatarToken) idleAvatar();
  }
}

async function send() {
  const chat = currentChat();
  if (!chat) return;
  const content = textEl.value.trim();
  if (chat.mode === "cinema") {
    if (!pendingFile || !pendingFile.type.startsWith("image/")) {
      toast("Прикрепи фото");
      return;
    }
    if (!content) {
      toast("Напиши текст");
      return;
    }
  } else if (!content && !pendingFile) {
    return;
  } else if ((chat.mode === "chat" || chat.mode === "knitu") && !content) {
    return;
  }

  const media = pendingFile
    ? { kind: pendingFile.type.startsWith("video/") ? "video" : "image", url: pendingUrl, file: pendingFile }
    : null;
  chat.messages.push({ role: "user", content, media: media ? { kind: media.kind, url: media.url } : null });
  if (chat.title === titleFor(chat.mode) && content) chat.title = content.slice(0, 32);
  const sentFile = media?.file || null;
  const chatMode = chat.mode;
  textEl.value = "";
  pendingFile = null;
  pendingUrl = "";
  fileEl.value = "";
  pendingEl.hidden = true;
  pendingEl.replaceChildren();
  saveChats();
  render();

  const bubble = document.createElement("article");
  bubble.className = "bubble assistant";
  bubble.textContent = "…";
  messagesEl.append(bubble);
  messagesEl.scrollTop = messagesEl.scrollHeight;

  try {
    if (chatMode === "cinema") {
      const body = new FormData();
      body.append("image", sentFile, sentFile.name || "photo.jpg");
      body.append("text", content);
      const response = await fetch("/api/cinema", { method: "POST", body });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Ошибка");
      chat.messages.push({ role: "assistant", content: data.answer || "", video: data.video });
      saveChats();
      render();
      return;
    }

    let data;
    if (chatMode === "photo") {
      const body = new FormData();
      const history = chat.messages.map((message) => ({
        role: message.role === "user" ? "user" : "assistant",
        content: message.content || "",
      }));
      body.append("messages", JSON.stringify(history));
      body.append("mode", "photo");
      if (sentFile) body.append("file", sentFile);
      const response = await fetch("/api/chat", { method: "POST", body });
      data = await response.json();
      if (!response.ok) throw new Error(data.error || "Ошибка");
    } else {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: content, mode: chatMode }),
      });
      data = await response.json();
      if (!response.ok) throw new Error(data.error || "Ошибка");
    }

    chat.messages.push({ role: "assistant", content: data.answer || "" });
    saveChats();
    render();
    if (chatMode === "avatar" || chatMode === "knitu") speakAvatar(data.answer || "");
  } catch (error) {
    bubble.textContent = error.message || "Ошибка";
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  send();
});

modeButtons.forEach((button) => button.addEventListener("click", () => openMode(button.dataset.mode)));
document.querySelector("#new-chat").addEventListener("click", () => {
  stopAvatar();
  clearPending();
  makeChat(mode === "xray" ? "chat" : mode);
});

/* ----------------------------- голосовой ввод ----------------------------- */
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
let listening = false;

micBtn.addEventListener("click", () => {
  if (!SpeechRecognition) {
    toast("Браузер не умеет распознавать речь");
    return;
  }
  if (listening) {
    recognition?.stop();
    return;
  }
  recognition = new SpeechRecognition();
  recognition.lang = "ru-RU";
  recognition.interimResults = true;
  recognition.continuous = false;
  recognition.onstart = () => {
    listening = true;
    micBtn.classList.add("is-on");
  };
  recognition.onresult = (event) => {
    let text = "";
    for (let i = event.resultIndex; i < event.results.length; i += 1) {
      text += event.results[i][0].transcript;
    }
    textEl.value = text.trim();
  };
  recognition.onerror = (event) => {
    if (event.error === "not-allowed") toast("Дай доступ к микрофону");
  };
  recognition.onend = () => {
    listening = false;
    micBtn.classList.remove("is-on");
  };
  try {
    recognition.start();
  } catch {
    toast("Микрофон не запустился");
  }
});


/* ------------------------------- гирлянда ------------------------------- */
const GARLAND_COLORS = ["#ffb347", "#63d7e8", "#ff5d7a", "#56d6b0", "#9b7bff"];
const GARLAND_MODES = { smooth: "Плавно", wave: "Волна", twinkle: "Мигание", chase: "Бег" };
const garlandCtx = garlandCanvas.getContext("2d");
const garlandReduced = window.matchMedia("(prefers-reduced-motion: reduce)");
let garlandBulbs = [];
let garlandW = 0;
let garlandH = 0;
let garlandRaf = 0;
let garlandLast = 0;
let garlandMode = "wave";

function garlandPoint(t) {
  const x0 = -30, y0 = 16, cx = garlandW / 2, cy = garlandH * 0.94, x2 = garlandW + 30, y2 = 16;
  const u = 1 - t;
  return {
    x: u * u * x0 + 2 * u * t * cx + t * t * x2,
    y: u * u * y0 + 2 * u * t * cy + t * t * y2,
  };
}

function buildGarland() {
  garlandW = window.innerWidth;
  garlandH = 64;
  const ratio = Math.min(2, window.devicePixelRatio || 1);
  garlandCanvas.width = Math.floor(garlandW * ratio);
  garlandCanvas.height = Math.floor(garlandH * ratio);
  garlandCtx.setTransform(ratio, 0, 0, ratio, 0, 0);
  const count = Math.max(8, Math.min(17, Math.round(garlandW / 95)));
  garlandBulbs = [];
  for (let i = 0; i < count; i += 1) {
    const t = (i + 1) / (count + 1);
    garlandBulbs.push({
      ...garlandPoint(t),
      color: GARLAND_COLORS[i % GARLAND_COLORS.length],
      r: 3.2 + (i % 3) * 0.5,
      phase: i * 0.67,
    });
  }
}

function garlandBrightness(index, timestamp) {
  const n = garlandBulbs.length || 1;
  if (garlandReduced.matches) return 0.78;
  if (garlandMode === "smooth") return 0.62 + 0.38 * Math.sin(timestamp * 0.0018 + index * 0.72);
  if (garlandMode === "twinkle") return 0.28 + 0.72 * Math.pow(0.5 + 0.5 * Math.sin(timestamp * 0.006 + index * 2.17), 2);
  if (garlandMode === "chase") {
    const pos = (timestamp * 0.00045) % 1;
    const d = Math.abs(index / Math.max(1, n - 1) - pos);
    return 0.2 + 0.8 * Math.max(0, 1 - Math.min(d, 1 - d) * 5);
  }
  return 0.4 + 0.6 * (0.5 + 0.5 * Math.sin(timestamp * 0.004 - index * 0.66));
}

function drawGarland(timestamp) {
  if (!garlandBulbs.length) buildGarland();
  garlandCtx.clearRect(0, 0, garlandW, garlandH);
  garlandCtx.save();
  garlandCtx.strokeStyle = "rgba(110, 135, 150, 0.58)";
  garlandCtx.lineWidth = 1;
  garlandCtx.beginPath();
  garlandCtx.moveTo(-30, 16);
  garlandCtx.quadraticCurveTo(garlandW / 2, garlandH * 0.94, garlandW + 30, 16);
  garlandCtx.stroke();
  garlandCtx.restore();

  garlandBulbs.forEach((bulb, index) => {
    const b = Math.max(0, Math.min(1, garlandBrightness(index, timestamp)));
    const x = bulb.x;
    const y = bulb.y + 4;
    garlandCtx.save();
    garlandCtx.strokeStyle = "rgba(60, 68, 78, 0.8)";
    garlandCtx.lineWidth = 1;
    garlandCtx.beginPath();
    garlandCtx.moveTo(x, bulb.y);
    garlandCtx.lineTo(x, y - bulb.r);
    garlandCtx.stroke();

    garlandCtx.globalCompositeOperation = "lighter";
    garlandCtx.globalAlpha = 0.16 * b;
    garlandCtx.fillStyle = bulb.color;
    garlandCtx.beginPath();
    garlandCtx.arc(x, y, bulb.r * 4.8, 0, Math.PI * 2);
    garlandCtx.fill();
    garlandCtx.globalAlpha = 0.48 * b;
    garlandCtx.beginPath();
    garlandCtx.arc(x, y, bulb.r * 2.1, 0, Math.PI * 2);
    garlandCtx.fill();
    garlandCtx.globalAlpha = 0.92;
    garlandCtx.beginPath();
    garlandCtx.arc(x, y, bulb.r, 0, Math.PI * 2);
    garlandCtx.fill();
    garlandCtx.globalAlpha = 0.9 * b;
    garlandCtx.fillStyle = "#fff";
    garlandCtx.beginPath();
    garlandCtx.arc(x, y, bulb.r * 0.34, 0, Math.PI * 2);
    garlandCtx.fill();
    garlandCtx.restore();
  });
}

function garlandFrame(timestamp) {
  drawGarland(timestamp);
  garlandRaf = requestAnimationFrame(garlandFrame);
}

function startGarland() {
  cancelAnimationFrame(garlandRaf);
  garlandRaf = 0;
  buildGarland();
  drawGarland(0);
  if (!garlandReduced.matches) garlandRaf = requestAnimationFrame(garlandFrame);
}

function stopGarland() {
  cancelAnimationFrame(garlandRaf);
  garlandRaf = 0;
  garlandCtx.clearRect(0, 0, garlandW, garlandH);
}

function setGarlandMode(mode, persist = true) {
  if (!(mode in GARLAND_MODES)) mode = "wave";
  garlandMode = mode;
  garlandModeLabel.textContent = GARLAND_MODES[mode];
  garlandMenu.querySelectorAll("[data-garland-mode]").forEach((button) => {
    button.classList.toggle("is-active", button.dataset.garlandMode === mode);
    button.setAttribute("aria-checked", button.dataset.garlandMode === mode ? "true" : "false");
  });
  if (persist) localStorage.setItem("danon-garland-mode", mode);
}

function setNewYear(enabled, persist = true) {
  newyearToggle.checked = enabled;
  if (persist) localStorage.setItem("danon-newyear", enabled ? "1" : "0");
  document.body.classList.toggle("newyear", enabled);
  garlandCanvas.hidden = !enabled;
  garlandUi.hidden = !enabled;
  if (enabled) {
    setSnow(true, persist);
    startGarland();
  } else {
    setSnow(false, persist);
    stopGarland();
  }
}

garlandModeBtn.addEventListener("click", (event) => {
  event.stopPropagation();
  garlandMenu.hidden = !garlandMenu.hidden;
  garlandModeBtn.setAttribute("aria-expanded", garlandMenu.hidden ? "false" : "true");
});
garlandMenu.querySelectorAll("[data-garland-mode]").forEach((button) => {
  button.addEventListener("click", () => {
    setGarlandMode(button.dataset.garlandMode);
    garlandMenu.hidden = true;
    garlandModeBtn.setAttribute("aria-expanded", "false");
  });
});
document.addEventListener("click", (event) => {
  if (!garlandUi.contains(event.target)) {
    garlandMenu.hidden = true;
    garlandModeBtn.setAttribute("aria-expanded", "false");
  }
});
newyearToggle.addEventListener("change", () => setNewYear(newyearToggle.checked));
window.addEventListener("resize", () => {
  if (!garlandCanvas.hidden) startGarland();
});
document.addEventListener("visibilitychange", () => {
  if (garlandCanvas.hidden) return;
  if (document.hidden) stopGarland();
  else startGarland();
});

/* --------------------------------- снег -------------------------------- */
const snowCtx = snowCanvas.getContext("2d");
const snowReduced = window.matchMedia("(prefers-reduced-motion: reduce)");
let snowParticles = [];
let snowRaf = 0;
let snowLast = 0;
let snowWidth = 0;
let snowHeight = 0;
let snowSprite = null;
let snowGround = null;
let snowCursor = null;
const SNOW_GROUND_MAX = 24;

function makeSnowSprite() {
  const sprite = document.createElement("canvas");
  sprite.width = 64;
  sprite.height = 64;
  const context = sprite.getContext("2d");
  const gradient = context.createRadialGradient(32, 32, 0, 32, 32, 32);
  gradient.addColorStop(0, "rgba(255,255,255,1)");
  gradient.addColorStop(0.35, "rgba(255,255,255,0.8)");
  gradient.addColorStop(0.72, "rgba(255,255,255,0.24)");
  gradient.addColorStop(1, "rgba(255,255,255,0)");
  context.fillStyle = gradient;
  context.fillRect(0, 0, 64, 64);
  snowSprite = sprite;
}

function drawFlake(flake) {
  if (!snowSprite) makeSnowSprite();
  const size = flake.r * 4.4;
  snowCtx.globalAlpha = flake.alpha;
  snowCtx.drawImage(snowSprite, flake.x - size / 2, flake.y - size / 2, size, size);
  snowCtx.globalAlpha = 1;
}

function buildSnow() {
  snowWidth = window.innerWidth;
  snowHeight = window.innerHeight;
  const ratio = Math.min(2, window.devicePixelRatio || 1);
  snowCanvas.width = Math.floor(snowWidth * ratio);
  snowCanvas.height = Math.floor(snowHeight * ratio);
  snowCtx.setTransform(ratio, 0, 0, ratio, 0, 0);
  const count = Math.min(150, Math.max(45, Math.round((snowWidth * snowHeight) / 17000)));
  snowParticles = Array.from({ length: count }, () => ({
    x: Math.random() * snowWidth,
    y: Math.random() * snowHeight,
    r: 1.1 + Math.random() * 2.1,
    speed: 20 + Math.random() * 38,
    drift: -10 + Math.random() * 20,
    phase: Math.random() * Math.PI * 2,
    alpha: 0.3 + Math.random() * 0.55,
  }));
  snowGround = new Float32Array(Math.ceil(snowWidth) + 2);
  for (let x = 0; x < snowGround.length; x += 1) {
    snowGround[x] = 2.2 + 1.6 * Math.sin(x * 0.021) + 0.7 * Math.sin(x * 0.067 + 1.3);
  }
}

function addSnowToGround(x) {
  if (!snowGround) return;
  const center = Math.max(1, Math.min(snowGround.length - 2, Math.round(x)));
  for (let offset = -4; offset <= 4; offset += 1) {
    const index = center + offset;
    if (index < 0 || index >= snowGround.length) continue;
    const weight = 1 - Math.abs(offset) / 5;
    snowGround[index] = Math.min(SNOW_GROUND_MAX, snowGround[index] + 1.45 * weight);
  }
}

function drawSnowGround() {
  if (!snowGround || !snowWidth || !snowHeight) return;
  if (snowCursor && snowCursor.y > snowHeight - 140) {
    const cx = Math.round(snowCursor.x);
    for (let dx = -52; dx <= 52; dx += 1) {
      const index = cx + dx;
      if (index < 0 || index >= snowGround.length) continue;
      const weight = 1 - Math.abs(dx) / 52;
      snowGround[index] = Math.max(0, snowGround[index] - 0.12 * weight);
    }
  }
  snowCtx.beginPath();
  snowCtx.moveTo(0, snowHeight);
  for (let x = 0; x <= snowWidth; x += 3) {
    const index = Math.min(snowGround.length - 1, x);
    snowCtx.lineTo(x, snowHeight - snowGround[index]);
  }
  snowCtx.lineTo(snowWidth, snowHeight);
  snowCtx.closePath();
  const gradient = snowCtx.createLinearGradient(0, snowHeight - SNOW_GROUND_MAX, 0, snowHeight);
  gradient.addColorStop(0, "rgba(255,255,255,0.96)");
  gradient.addColorStop(0.55, "rgba(244,249,255,0.9)");
  gradient.addColorStop(1, "rgba(220,234,248,0.82)");
  snowCtx.fillStyle = gradient;
  snowCtx.fill();
  snowCtx.strokeStyle = "rgba(255,255,255,0.85)";
  snowCtx.lineWidth = 1;
  snowCtx.stroke();
}

function paintSnow() {
  if (!snowParticles.length) buildSnow();
  snowCtx.clearRect(0, 0, snowWidth, snowHeight);
  for (const flake of snowParticles) drawFlake(flake);
  drawSnowGround();
}

function snowFrame(timestamp) {
  if (!snowLast) snowLast = timestamp;
  const dt = Math.min(0.05, (timestamp - snowLast) / 1000);
  snowLast = timestamp;
  snowCtx.clearRect(0, 0, snowWidth, snowHeight);
  for (const flake of snowParticles) {
    flake.y += flake.speed * dt;
    flake.x += (flake.drift + Math.sin(flake.phase + timestamp * 0.00055) * 14) * dt;
    if (flake.x < -8) flake.x = snowWidth + 8;
    if (flake.x > snowWidth + 8) flake.x = -8;
    const groundX = Math.max(0, Math.min(snowGround.length - 1, Math.round(flake.x)));
    if (flake.y + flake.r >= snowHeight - snowGround[groundX]) {
      addSnowToGround(flake.x);
      flake.y = -6;
      flake.x = Math.random() * snowWidth;
    }
    drawFlake(flake);
  }
  drawSnowGround();
  snowRaf = requestAnimationFrame(snowFrame);
}

function startSnow() {
  cancelAnimationFrame(snowRaf);
  snowRaf = 0;
  snowLast = 0;
  buildSnow();
  if (snowReduced.matches) {
    paintSnow();
    return;
  }
  snowRaf = requestAnimationFrame(snowFrame);
}

function stopSnow() {
  cancelAnimationFrame(snowRaf);
  snowRaf = 0;
  snowCtx.clearRect(0, 0, snowWidth, snowHeight);
}

function setSnow(enabled, persist = true) {
  snowToggle.checked = enabled;
  if (persist) localStorage.setItem("danon-snow", enabled ? "1" : "0");
  if (!enabled) {
    snowCanvas.hidden = true;
    stopSnow();
    return;
  }
  snowCanvas.hidden = false;
  startSnow();
}

window.addEventListener("pointermove", (event) => {
  snowCursor = { x: event.clientX, y: event.clientY };
});
document.addEventListener("mouseleave", () => {
  snowCursor = null;
});
snowToggle.addEventListener("change", () => setSnow(snowToggle.checked));
window.addEventListener("resize", () => {
  if (!snowCanvas.hidden) startSnow();
});
document.addEventListener("visibilitychange", () => {
  if (snowCanvas.hidden) return;
  if (document.hidden) stopSnow();
  else startSnow();
});

/* ------------------------------- настройки ----------------------------- */
const ACCENTS = ["violet", "blue", "amber", "rose"];

function applyAccent(name, persist = true) {
  const accent = ACCENTS.includes(name) ? name : "violet";
  document.body.dataset.accent = accent;
  document.querySelectorAll("[data-accent]").forEach((button) => {
    button.classList.toggle("is-active", button.dataset.accent === accent);
  });
  if (persist) localStorage.setItem("danon-accent", accent);
}

function voiceStatus(text, cls = "") {
  voiceStatusEl.textContent = text;
  voiceStatusEl.className = "voice-status" + (cls ? ` ${cls}` : "");
  voiceStatusEl.hidden = !text;
}

function renderVoices(data) {
  voiceListEl.replaceChildren();
  (data.voices || []).forEach((voice) => {
    const row = document.createElement("div");
    row.className = "voice-item" + (voice.id === data.selected ? " is-active" : "");
    const pick = document.createElement("button");
    pick.type = "button";
    pick.className = "voice-pick";
    pick.setAttribute("role", "radio");
    pick.setAttribute("aria-checked", voice.id === data.selected ? "true" : "false");
    const name = document.createElement("span");
    name.className = "voice-name";
    name.textContent = voice.name;
    const note = document.createElement("span");
    note.className = "voice-note";
    const bits = [voice.type === "custom" ? "мой образец" : "встроенный"];
    if (voice.note) bits.push(voice.note);
    if (voice.duration) bits.push(`${Math.round(voice.duration)} с`);
    note.textContent = bits.join(" · ");
    pick.append(name, note);
    pick.addEventListener("click", () => selectVoice(voice.id));
    row.append(pick);
    if (voice.type === "custom") {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "voice-del";
      remove.title = "Удалить голос";
      remove.setAttribute("aria-label", "Удалить голос");
      remove.textContent = "×";
      remove.addEventListener("click", () => deleteVoice(voice.id));
      row.append(remove);
    }
    voiceListEl.append(row);
  });
}

async function loadVoices() {
  voiceStatus("Загружаю голоса…");
  try {
    const response = await fetch("/api/voice/library");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Ошибка");
    renderVoices(data);
    voiceStatus("");
  } catch (error) {
    voiceStatus(error.message, "bad");
  }
}

async function selectVoice(id) {
  try {
    const response = await fetch("/api/voice/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Ошибка");
    renderVoices(data.library);
    voiceStatus("Голос выбран", "good");
  } catch (error) {
    voiceStatus(error.message, "bad");
  }
}

async function deleteVoice(id) {
  if (!window.confirm("Удалить этот голос из библиотеки?")) return;
  try {
    const response = await fetch(`/api/voice/custom/${encodeURIComponent(id)}`, { method: "DELETE" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Ошибка");
    renderVoices(data.library);
    voiceStatus("Голос удалён", "good");
  } catch (error) {
    voiceStatus(error.message, "bad");
  }
}

async function uploadVoice(file) {
  if (!file) return;
  voiceStatus("Обрабатываю образец…");
  const body = new FormData();
  body.append("file", file);
  body.append("name", voiceNameEl.value.trim());
  try {
    const response = await fetch("/api/voice/upload", { method: "POST", body });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Ошибка");
    voiceNameEl.value = "";
    voiceFileEl.value = "";
    renderVoices(data.library);
    voiceStatus("Голос добавлен и выбран", "good");
  } catch (error) {
    voiceStatus(error.message, "bad");
  } finally {
    voiceFileEl.value = "";
  }
}

function openSettings() {
  settingsEl.hidden = false;
  applyAccent(document.body.dataset.accent || "violet", false);
  loadVoices();
  settingsClose.focus();
}
function closeSettings() {
  settingsEl.hidden = true;
  settingsOpen.focus();
}

settingsOpen.addEventListener("click", openSettings);
settingsClose.addEventListener("click", closeSettings);
settingsEl.addEventListener("click", (event) => {
  if (event.target === settingsEl) closeSettings();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !settingsEl.hidden) closeSettings();
});
document.querySelectorAll("[data-accent]").forEach((button) => {
  button.addEventListener("click", () => applyAccent(button.dataset.accent));
});
voiceFileEl.addEventListener("change", () => uploadVoice(voiceFileEl.files[0]));
applyAccent(localStorage.getItem("danon-accent") || "violet", false);
setGarlandMode(localStorage.getItem("danon-garland-mode") || "wave", false);
setNewYear(localStorage.getItem("danon-newyear") === "1", false);
if (location.pathname === "/newyear") {
  setNewYear(true);
}
if (location.pathname === "/settings") {
  setTimeout(openSettings, 0);
}

/* ------------------------------- Курсовая ------------------------------ */
let xrayFileObj = null;
let xrayImage = null;
let xrayUrl = "";
let xrayTimer = null;
const XRAY_CLASSES = {
  Folding_Knife: "Складной нож",
  Straight_Knife: "Прямой нож",
  Scissor: "Ножницы",
  Utility_Knife: "Канцелярский нож",
  "Multi-tool_Knife": "Мультитул",
};

function xrayLabel(name) {
  return XRAY_CLASSES[name] || String(name).replaceAll("_", " ");
}

function xrayStatus(text, cls = "") {
  xrayStatusEl.textContent = text;
  xrayStatusEl.className = "xray-status" + (cls ? ` ${cls}` : "");
  xrayStatusEl.hidden = !text;
}

function setXrayFile(file) {
  if (!file || !file.type.startsWith("image/")) {
    xrayStatus("Нужен файл-изображение", "bad");
    return;
  }
  xrayFileObj = file;
  if (xrayUrl) URL.revokeObjectURL(xrayUrl);
  xrayUrl = URL.createObjectURL(file);
  const image = new Image();
  image.onload = () => {
    xrayImage = image;
    xrayCanvas.width = image.naturalWidth;
    xrayCanvas.height = image.naturalHeight;
    xrayCanvas.getContext("2d").drawImage(image, 0, 0);
    xrayWrap.hidden = false;
    xraySummary.hidden = true;
    xrayList.replaceChildren();
    analyzeXray();
  };
  image.onerror = () => xrayStatus("Не удалось открыть изображение", "bad");
  image.src = xrayUrl;
}

async function analyzeXray() {
  if (!xrayFileObj || !xrayImage) return;
  xrayStatus("Анализирую…");
  xraySummary.hidden = true;
  const body = new FormData();
  body.append("file", xrayFileObj);
  try {
    const response = await fetch(`/api/xray?conf=${xrayConf.value}`, { method: "POST", body });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `Ошибка ${response.status}`);
    drawXray(data);
  } catch (error) {
    xrayStatus(error.message, "bad");
  }
}

function drawXray(data) {
  const ctx = xrayCanvas.getContext("2d");
  ctx.clearRect(0, 0, xrayCanvas.width, xrayCanvas.height);
  ctx.drawImage(xrayImage, 0, 0);
  xrayList.replaceChildren();

  const count = data.detections.length;
  xrayStatus("");
  xraySummary.hidden = false;
  xraySummary.classList.toggle("is-alert", count > 0);
  xraySummary.classList.toggle("is-clear", count === 0);
  xrayVerdict.textContent = count ? "Обнаружено" : "Чисто";
  xrayDetail.textContent = count
    ? count === 1 ? "Запрещённый предмет" : "Запрещённые предметы"
    : "Запрещённых предметов не найдено";
  xrayCount.textContent = String(count);
  xrayMs.textContent = data.inference_ms != null ? Math.round(data.inference_ms) : "—";
  xraySize.textContent = (data.image_size || []).join("×");

  if (!count) return;

  const line = Math.max(2, Math.round(xrayCanvas.width / 250));
  const font = Math.max(13, Math.round(xrayCanvas.width / 45));
  ctx.lineWidth = line;
  ctx.font = `600 ${font}px Manrope, sans-serif`;
  ctx.textBaseline = "top";

  data.detections.forEach((item) => {
    const [x1, y1, x2, y2] = item.bbox;
    const label = `${xrayLabel(item.class)} ${Math.round(item.confidence * 100)}%`;
    ctx.strokeStyle = "#ff3b4d";
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
    const width = ctx.measureText(label).width + 10;
    const height = font + 8;
    const top = y1 - height >= 0 ? y1 - height : y1;
    ctx.fillStyle = "#ff3b4d";
    ctx.fillRect(x1, top, width, height);
    ctx.fillStyle = "#fff";
    ctx.fillText(label, x1 + 5, top + 4);

    const row = document.createElement("li");
    const name = document.createElement("b");
    name.textContent = xrayLabel(item.class);
    row.append(name, document.createTextNode(` — ${Math.round(item.confidence * 100)}%`));
    xrayList.append(row);
  });

}

document.querySelectorAll("[data-sample]").forEach((button) => {
  button.addEventListener("click", async () => {
    try {
      xrayStatus("Загружаю пример…");
      const response = await fetch(button.dataset.sample);
      if (!response.ok) throw new Error("Пример не загрузился");
      const blob = await response.blob();
      const name = button.dataset.sample.split("/").pop() || "sample.jpg";
      setXrayFile(new File([blob], name, { type: blob.type || "image/jpeg" }));
    } catch (error) {
      xrayStatus(error.message, "bad");
    }
  });
});
xrayFile.addEventListener("change", () => setXrayFile(xrayFile.files[0]));
xrayDrop.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    xrayFile.click();
  }
});
xrayDrop.addEventListener("dragover", (event) => {
  event.preventDefault();
  xrayDrop.classList.add("over");
});
xrayDrop.addEventListener("dragleave", () => xrayDrop.classList.remove("over"));
xrayDrop.addEventListener("drop", (event) => {
  event.preventDefault();
  xrayDrop.classList.remove("over");
  setXrayFile(event.dataTransfer.files[0]);
});
xrayConf.addEventListener("input", () => {
  xrayConfVal.textContent = `${Math.round(xrayConf.value * 100)}%`;
  clearTimeout(xrayTimer);
  xrayTimer = setTimeout(analyzeXray, 250);
});

/* --------------------------------- старт -------------------------------- */
if (!currentId) makeChat("chat");
else render();
const pathTab = location.pathname === "/xray" ? "xray" : location.pathname === "/avatar" ? "avatar" : "";
const startTab = new URLSearchParams(location.search).get("tab") || pathTab;
if (["chat", "avatar", "photo", "cinema", "knitu", "xray"].includes(startTab)) {
  openMode(startTab);
}
window.speechSynthesis?.getVoices();
