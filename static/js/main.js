/* SkillShare — UI interactions & animations */
(() => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---- Confirm destructive actions: <form data-confirm="..."> ----
  document.addEventListener("submit", (event) => {
    const message = event.target.dataset.confirm;
    if (message && !window.confirm(message)) event.preventDefault();
  });

  // ---- Toasts ----
  const closeToast = (toast) => {
    if (!toast || toast.classList.contains("hide")) return;
    toast.classList.add("hide");
    toast.addEventListener("animationend", () => toast.remove(), { once: true });
  };
  document.querySelectorAll(".app-toast").forEach((toast, i) => {
    toast.style.animationDelay = `${i * 0.1}s`;
    const timer = setTimeout(() => closeToast(toast), 5200 + i * 100);
    toast.querySelector("[data-toast-close]")?.addEventListener("click", () => { clearTimeout(timer); closeToast(toast); });
  });

  // ---- Navbar shadow + back-to-top ----
  const nav = document.querySelector(".navbar-glass");
  const topBtn = document.querySelector(".back-to-top");
  const onScroll = () => {
    nav?.classList.toggle("scrolled", window.scrollY > 8);
    topBtn?.classList.toggle("show", window.scrollY > 500);
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();
  topBtn?.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));

  // ---- Reveal on scroll (cards & marked elements, with stagger) ----
  const revealTargets = document.querySelectorAll("main .card:not(.no-reveal), main [data-reveal]");
  if (!reduceMotion && "IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08, rootMargin: "0px 0px -30px 0px" });
    const groups = new Map();
    revealTargets.forEach((el) => {
      const parent = el.parentElement?.parentElement || document.body;
      const index = groups.get(parent) || 0;
      groups.set(parent, index + 1);
      el.style.setProperty("--d", `${Math.min(index, 8) * 0.06}s`);
      el.classList.add("reveal");
      observer.observe(el);
    });
  }

  // ---- Animated counters: <span data-count="42"> ----
  const animateCount = (el) => {
    const target = parseInt(el.dataset.count, 10) || 0;
    if (reduceMotion || target === 0) { el.textContent = target; return; }
    const duration = 1200;
    const start = performance.now();
    const step = (now) => {
      const p = Math.min((now - start) / duration, 1);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  const counters = document.querySelectorAll("[data-count]");
  if ("IntersectionObserver" in window) {
    const co = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (e.isIntersecting) { animateCount(e.target); co.unobserve(e.target); }
    }), { threshold: 0.5 });
    counters.forEach((c) => co.observe(c));
  } else counters.forEach(animateCount);

  // ---- Rotating words: <span class="rotating-word" data-words="a,b,c"> ----
  document.querySelectorAll(".rotating-word").forEach((el) => {
    const words = el.dataset.words.split(",");
    let i = 0;
    const show = () => { el.innerHTML = ""; const s = document.createElement("span"); s.textContent = words[i]; el.appendChild(s); };
    show();
    if (!reduceMotion) setInterval(() => { i = (i + 1) % words.length; show(); }, 2200);
  });

  // ---- Avatar preview before upload ----
  const avatarInput = document.querySelector('input[type="file"][name="avatar"]');
  avatarInput?.addEventListener("change", () => {
    const preview = document.getElementById("avatar-preview");
    const [file] = avatarInput.files;
    if (preview && file) { preview.src = URL.createObjectURL(file); preview.classList.remove("d-none"); }
  });

  // ---- Client-side filter: <input data-filter=".selector"> ----
  document.querySelectorAll("[data-filter]").forEach((input) => {
    input.addEventListener("input", () => {
      const q = input.value.trim().toLowerCase();
      document.querySelectorAll(input.dataset.filter).forEach((item) => {
        item.classList.toggle("d-none", !item.textContent.toLowerCase().includes(q));
      });
    });
  });

  // ---- Countdown: <span data-countdown="ISO date"> (reloads when reaching 0) ----
  document.querySelectorAll("[data-countdown]").forEach((el) => {
    const target = new Date(el.dataset.countdown).getTime();
    const tick = () => {
      let diff = Math.max(0, Math.floor((target - Date.now()) / 1000));
      if (diff === 0) { el.textContent = "C'est parti !"; setTimeout(() => location.reload(), 1200); return; }
      const d = Math.floor(diff / 86400); diff %= 86400;
      const h = Math.floor(diff / 3600); diff %= 3600;
      const m = Math.floor(diff / 60); const s = diff % 60;
      const pad = (n) => String(n).padStart(2, "0");
      el.textContent = (d ? `${d} j ` : "") + `${pad(h)}:${pad(m)}:${pad(s)}`;
      setTimeout(tick, 1000);
    };
    tick();
  });
})();
