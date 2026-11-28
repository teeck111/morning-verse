const POETRYDB_RANDOM_URL = "https://poetrydb.org/random/1";
const SMS_MAX_CHARS = 1200;

const state = {
  todayPoem: null,
  currentPoem: null,
  archive: [],
  isTodayView: true,
};

const els = {
  badge: document.getElementById("poem-badge"),
  date: document.getElementById("poem-date"),
  title: document.getElementById("poem-title"),
  author: document.getElementById("poem-author"),
  body: document.getElementById("poem-body"),
  source: document.getElementById("poem-source"),
  btnRandom: document.getElementById("btn-random"),
  btnToday: document.getElementById("btn-today"),
  btnCopy: document.getElementById("btn-copy"),
  btnSmsPreview: document.getElementById("btn-sms-preview"),
  smsPreviewBox: document.getElementById("sms-preview-box"),
  smsBubble: document.getElementById("sms-bubble"),
  smsCharCount: document.getElementById("sms-char-count"),
  archiveList: document.getElementById("archive-list"),
  archiveSearch: document.getElementById("archive-search"),
  mtClock: document.getElementById("mt-clock"),
  themeButtons: document.querySelectorAll("[data-theme-choice]"),
};

function updateMountainClock() {
  try {
    const now = new Date();
    const formatted = new Intl.DateTimeFormat("en-US", {
      timeZone: "America/Denver",
      hour: "numeric",
      minute: "2-digit",
      timeZoneName: "short",
    }).format(now);
    els.mtClock.textContent = formatted;
  } catch {
    els.mtClock.textContent = "5:00 AM MT";
  }
}

function initTheme() {
  const saved = localStorage.getItem("morning-verse-theme") || "paper";
  applyTheme(saved);

  els.themeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      applyTheme(btn.dataset.themeChoice);
    });
  });
}

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("morning-verse-theme", theme);
  els.themeButtons.forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.themeChoice === theme);
  });
}

function formatSmsMessage(poem) {
  const header = `${poem.title} — ${poem.author}\n\n`;
  const lines = Array.isArray(poem.lines) ? poem.lines : [];
  const body = lines.join("\n").trim();
  const full = `${header}${body}`;

  if (full.length <= SMS_MAX_CHARS) {
    return full;
  }

  const ellipsis = "\n...";
  const available = SMS_MAX_CHARS - header.length - ellipsis.length;
  const kept = [];
  let used = 0;

  for (const line of lines) {
    const add = line.length + (kept.length ? 1 : 0);
    if (used + add > available) break;
    kept.push(line);
    used += add;
  }

  if (!kept.length) {
    return `${header}${body.slice(0, Math.max(40, available)).trimEnd()}${ellipsis}`;
  }

  return `${header}${kept.join("\n")}${ellipsis}`;
}

function renderPoem(poem, { badgeText, isToday }) {
  state.currentPoem = poem;
  state.isTodayView = isToday;

  els.badge.textContent = badgeText;
  els.date.textContent = poem.date || "";
  els.title.textContent = poem.title || "Untitled";
  els.author.textContent = poem.author ? `by ${poem.author}` : "";
  els.source.textContent = poem.source ? `Source: ${poem.source}` : "";

  els.body.innerHTML = "";
  const lines = Array.isArray(poem.lines) ? poem.lines : [];
  lines.forEach((line) => {
    const p = document.createElement("p");
    if (line.trim() === "") {
      p.className = "poem-line stanza-break";
      p.innerHTML = "&nbsp;";
    } else {
      p.className = "poem-line";
      p.textContent = line;
    }
    els.body.appendChild(p);
  });

  els.btnToday.hidden = isToday || !state.todayPoem;

  const smsText = formatSmsMessage(poem);
  els.smsBubble.textContent = smsText;
  els.smsCharCount.textContent = `${smsText.length} chars`;
}

function renderArchive(filterQuery = "") {
  const query = filterQuery.trim().toLowerCase();
  const items = state.archive.filter((entry) => {
    if (!query) return true;
    const haystack = [
      entry.title || "",
      entry.author || "",
      ...(Array.isArray(entry.lines) ? entry.lines : []),
    ]
      .join(" ")
      .toLowerCase();
    return haystack.includes(query);
  });

  els.archiveList.innerHTML = "";

  if (!items.length) {
    const empty = document.createElement("li");
    empty.className = "archive-empty";
    empty.textContent = query ? "No archived poems match your search." : "No archived poems yet.";
    els.archiveList.appendChild(empty);
    return;
  }

  items.forEach((entry) => {
    const li = document.createElement("li");
    li.className = "archive-item";
    li.tabIndex = 0;
    li.setAttribute("role", "button");

    const left = document.createElement("div");
    const titleEl = document.createElement("div");
    titleEl.className = "archive-item-title";
    titleEl.textContent = entry.title || "Untitled";

    const authorEl = document.createElement("div");
    authorEl.className = "archive-item-author";
    authorEl.textContent = entry.author || "Unknown";

    left.appendChild(titleEl);
    left.appendChild(authorEl);

    const dateEl = document.createElement("span");
    dateEl.className = "archive-item-date";
    dateEl.textContent = entry.date || "";

    li.appendChild(left);
    li.appendChild(dateEl);

    const openEntry = () => {
      const isToday = state.todayPoem && entry.date === state.todayPoem.date && entry.title === state.todayPoem.title;
      renderPoem(entry, {
        badgeText: isToday ? "Today's Morning Poem" : "From the Archive",
        isToday,
      });
      window.scrollTo({ top: 0, behavior: "smooth" });
    };

    li.addEventListener("click", openEntry);
    li.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        openEntry();
      }
    });

    els.archiveList.appendChild(li);
  });
}

async function fetchRandomPoem() {
  els.btnRandom.disabled = true;
  const originalLabel = els.btnRandom.textContent;
  els.btnRandom.textContent = "Fetching…";

  try {
    const res = await fetch(POETRYDB_RANDOM_URL);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (!Array.isArray(data) || !data.length) throw new Error("Empty response");

    const raw = data[0];
    renderPoem(
      {
        date: "Live Discovery",
        title: raw.title || "Untitled",
        author: raw.author || "Unknown",
        lines: Array.isArray(raw.lines) ? raw.lines : [],
        source: "PoetryDB (Live)",
      },
      { badgeText: "Random Discovery", isToday: false }
    );
  } catch (err) {
    console.error("Failed to fetch random poem:", err);
    if (state.archive.length > 1) {
      const pick = state.archive[Math.floor(Math.random() * state.archive.length)];
      renderPoem(pick, { badgeText: "Archive Random Pick", isToday: false });
    }
  } finally {
    els.btnRandom.disabled = false;
    els.btnRandom.textContent = originalLabel;
  }
}

async function loadInitialData() {
  try {
    const [todayRes, archiveRes] = await Promise.all([
      fetch("data/today.json", { cache: "no-store" }),
      fetch("data/archive.json", { cache: "no-store" }),
    ]);

    if (todayRes.ok) {
      state.todayPoem = await todayRes.json();
      renderPoem(state.todayPoem, { badgeText: "Today's Morning Poem", isToday: true });
    }

    if (archiveRes.ok) {
      const archiveData = await archiveRes.json();
      state.archive = Array.isArray(archiveData) ? archiveData : [];
      renderArchive();
    }
  } catch (err) {
    console.error("Failed to load poem data:", err);
    els.title.textContent = "Could not load today's poem";
    els.body.textContent = "Serve this site over HTTP (e.g. GitHub Pages or python3 -m http.server) to load JSON data.";
  }
}

function bindEvents() {
  els.btnRandom.addEventListener("click", fetchRandomPoem);

  els.btnToday.addEventListener("click", () => {
    if (state.todayPoem) {
      renderPoem(state.todayPoem, { badgeText: "Today's Morning Poem", isToday: true });
    }
  });

  els.btnCopy.addEventListener("click", async () => {
    if (!state.currentPoem) return;
    const text = formatSmsMessage(state.currentPoem);
    try {
      await navigator.clipboard.writeText(text);
      const prev = els.btnCopy.textContent;
      els.btnCopy.textContent = "Copied!";
      setTimeout(() => {
        els.btnCopy.textContent = prev;
      }, 1600);
    } catch {
      els.btnCopy.textContent = "Copy failed";
    }
  });

  els.btnSmsPreview.addEventListener("click", () => {
    els.smsPreviewBox.hidden = !els.smsPreviewBox.hidden;
  });

  els.archiveSearch.addEventListener("input", (e) => {
    renderArchive(e.target.value);
  });
}

initTheme();
updateMountainClock();
setInterval(updateMountainClock, 30000);
bindEvents();
loadInitialData();
