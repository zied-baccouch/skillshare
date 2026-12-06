/* SkillShare — chat (polling every 3s, no websocket required) */
(() => {
  const box = document.querySelector("[data-chat]");
  if (!box) return;

  const list = box.querySelector(".chat-messages");
  const form = box.querySelector(".chat-input");
  const textarea = form?.querySelector("textarea");
  const sendBtn = form?.querySelector(".btn-send");
  const readonly = box.querySelector(".chat-readonly");
  const csrf = form?.querySelector("[name=csrfmiddlewaretoken]")?.value
    || document.cookie.match(/csrftoken=([^;]+)/)?.[1];
  const seen = new Set();
  let lastId = 0;
  let lastDate = null;
  let readUpTo = 0;
  let firstLoad = true;
  let busy = false;

  const nearBottom = () => list.scrollHeight - list.scrollTop - list.clientHeight < 120;
  const scrollDown = (smooth = true) => list.scrollTo({ top: list.scrollHeight, behavior: smooth ? "smooth" : "auto" });

  const today = new Date().toLocaleDateString("fr-FR");
  const dateLabel = (d) => (d === today ? "Aujourd'hui" : d);

  function render(m) {
    if (seen.has(m.id)) return;
    seen.add(m.id);
    lastId = Math.max(lastId, m.id);
    list.querySelector(".chat-empty")?.remove();

    if (m.date !== lastDate) {
      const sep = document.createElement("div");
      sep.className = "chat-date";
      sep.textContent = dateLabel(m.date);
      list.appendChild(sep);
      lastDate = m.date;
    }
    const wrap = document.createElement("div");
    wrap.className = "chat-msg " + (m.is_system ? "system" : m.is_mine ? "mine" : "theirs");
    wrap.dataset.id = m.id;
    if (firstLoad) wrap.style.animation = "none";

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = m.body;   // textContent → safe against XSS
    wrap.appendChild(bubble);

    if (!m.is_system) {
      const meta = document.createElement("div");
      meta.className = "meta";
      meta.textContent = m.time;
      if (m.is_mine) {
        const ticks = document.createElement("i");
        ticks.className = "ticks bi bi-check2-all" + (m.read ? " read" : "");
        meta.appendChild(ticks);
      }
      wrap.appendChild(meta);
    }
    list.appendChild(wrap);
  }

  function updateTicks() {
    list.querySelectorAll(".chat-msg.mine").forEach((el) => {
      if (+el.dataset.id <= readUpTo) el.querySelector(".ticks")?.classList.add("read");
    });
  }

  function setWritable(canWrite) {
    if (!form) return;
    form.classList.toggle("d-none", !canWrite);
    readonly?.classList.toggle("d-none", canWrite);
  }

  async function poll() {
    if (busy) return;
    busy = true;
    try {
      const res = await fetch(`${box.dataset.messagesUrl}?after=${lastId}`, { headers: { "X-Requested-With": "fetch" } });
      if (!res.ok) return;
      const data = await res.json();
      const stick = firstLoad || nearBottom();
      data.messages.forEach(render);
      readUpTo = data.read_up_to;
      updateTicks();
      setWritable(data.can_write);
      if (firstLoad && !data.messages.length) {
        list.innerHTML = '<div class="chat-empty"><i class="bi bi-chat-heart fs-1 d-block mb-2 text-brand"></i>Aucun message pour l\'instant.<br>Dites bonjour 👋</div>';
      }
      if (stick && data.messages.length) scrollDown(!firstLoad);
      firstLoad = false;
      // clear the navbar badge for messages we just read
      const badge = document.getElementById("nav-unread");
      if (badge && data.messages.some((m) => !m.is_mine)) {
        const left = Math.max(0, (+badge.textContent || 0) - data.messages.filter((m) => !m.is_mine && !m.is_system).length);
        badge.textContent = left;
        badge.classList.toggle("d-none", left === 0);
        document.querySelectorAll(`.conv-item.active .unread-pill`).forEach((p) => p.remove());
      }
    } catch (e) { /* network hiccup: try again next tick */ }
    finally { busy = false; }
  }

  async function send() {
    const body = textarea.value.trim();
    if (!body) return;
    sendBtn.disabled = true;
    try {
      const res = await fetch(box.dataset.sendUrl, {
        method: "POST",
        headers: { "X-CSRFToken": csrf, "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ body }),
      });
      const data = await res.json();
      if (res.ok) {
        textarea.value = "";
        autoGrow();
        render(data.message);
        scrollDown();
        const preview = document.querySelector(".conv-item.active .preview");
        if (preview) preview.textContent = "Vous : " + data.message.body;
      } else {
        alert(data.error || "Impossible d'envoyer le message.");
      }
    } finally {
      sendBtn.disabled = false;
      textarea.focus();
    }
  }

  function autoGrow() {
    textarea.style.height = "auto";
    textarea.style.height = Math.min(textarea.scrollHeight, 140) + "px";
  }

  if (form) {
    form.addEventListener("submit", (e) => { e.preventDefault(); send(); });
    textarea.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
    });
    textarea.addEventListener("input", autoGrow);

    const panel = form.querySelector(".emoji-panel");
    form.querySelector(".btn-emoji")?.addEventListener("click", () => panel.classList.toggle("show"));
    panel?.addEventListener("click", (e) => {
      if (e.target.tagName !== "BUTTON") return;
      textarea.value += e.target.textContent;
      textarea.focus();
    });
  }

  poll();
  setInterval(() => { if (!document.hidden) poll(); }, 3000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });
})();
