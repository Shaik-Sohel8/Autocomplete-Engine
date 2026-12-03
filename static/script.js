// Grab all DOM elements we need to update
const statusPill = document.getElementById("statusPill");
const searchInput = document.getElementById("searchInput");
const clearBtn = document.getElementById("clearBtn");
const kSelect = document.getElementById("kSelect");
const scaleButtons = document.querySelectorAll(".scale-btn");
const demoChips = document.querySelectorAll(".chip");

const errorBox = document.getElementById("errorBox");
const toastBox = document.getElementById("toastBox");
const suggestionsHeader = document.getElementById("suggestionsHeader");
const matchSummary = document.getElementById("matchSummary");
const suggestionsList = document.getElementById("suggestionsList");
const emptyState = document.getElementById("emptyState");
const telemetrySection = document.getElementById("telemetrySection");

// Telemetry fields
const workSavedPct = document.getElementById("workSavedPct");
const opsSavedText = document.getElementById("opsSavedText");
const speedupValue = document.getElementById("speedupValue");
const totalMatchesValue = document.getElementById("totalMatchesValue");
const prefixEcho = document.getElementById("prefixEcho");

const linearOps = document.getElementById("linearOps");
const linearTime = document.getElementById("linearTime");
const linearBar = document.getElementById("linearBar");

const binaryOps = document.getElementById("binaryOps");
const binaryTime = document.getElementById("binaryTime");
const binaryDesc = document.getElementById("binaryDesc");
const binaryBar = document.getElementById("binaryBar");

const trieOps = document.getElementById("trieOps");
const trieTime = document.getElementById("trieTime");
const trieBar = document.getElementById("trieBar");

// Add Word Form
const addWordForm = document.getElementById("addWordForm");
const newWordInput = document.getElementById("newWordInput");
const newPopInput = document.getElementById("newPopInput");
const addWordMsg = document.getElementById("addWordMsg");

// State variables
let debounceTimer = null;
let latestRequestId = 0;   // Prevents older slow responses from overwriting newer keystrokes
let selectedIndex = -1;    // Tracks keyboard ↑ / ↓ highlight
let currentSuggestions = [];

// Helper: format large numbers cleanly (e.g., 333333 -> "333,333")
function fmt(num) {
  return Number(num).toLocaleString();
}

function showError(msg) {
  errorBox.textContent = msg;
  errorBox.classList.remove("hidden");
}

function hideError() {
  errorBox.classList.add("hidden");
}

function showToast(msg) {
  toastBox.textContent = msg;
  toastBox.classList.remove("hidden");
  setTimeout(() => toastBox.classList.add("hidden"), 2500);
}

// 1. Load initial dictionary size when page opens
async function loadEngineInfo() {
  try {
    const res = await fetch("/api/info");
    const data = await res.json();
    statusPill.textContent = `${fmt(data.total_words)} words loaded (${data.build_time_ms} ms)`;
  } catch (err) {
    statusPill.textContent = "Server offline";
  }
}

// 2. Main live search function -> calls GET /api/search?q=...&k=...
async function runSearch(rawQuery) {
  const query = rawQuery.trim();
  const k = kSelect.value;

  hideError();
  selectedIndex = -1;

  // Handle empty input cleanly without hitting the server
  if (!query) {
    currentSuggestions = [];
    suggestionsList.innerHTML = "";
    suggestionsHeader.classList.add("hidden");
    telemetrySection.classList.add("hidden");
    emptyState.textContent =
      "Type any English prefix above to see ranked suggestions and live work-saved metrics.";
    emptyState.classList.remove("hidden");
    return;
  }

  const requestId = ++latestRequestId;

  try {
    const url = `/api/search?q=${encodeURIComponent(query)}&k=${encodeURIComponent(k)}`;
    const res = await fetch(url);
    const data = await res.json();

    // Ignore outdated responses if the user already typed another letter
    if (requestId !== latestRequestId) return;

    // Handle HTTP 400 validation errors gracefully
    if (!res.ok) {
      currentSuggestions = [];
      suggestionsList.innerHTML = "";
      suggestionsHeader.classList.add("hidden");
      telemetrySection.classList.add("hidden");
      emptyState.classList.add("hidden");
      showError(data.error || "Invalid input.");
      return;
    }

    renderSuggestions(data.query, data.suggestions, data.stats.linear.matched_count);
    renderTelemetry(data.query, data.stats);
  } catch (err) {
    showError("Could not reach Flask server. Make sure 'python app.py' is running.");
  }
}

// 3. Render ranked suggestions using safe DOM creation (highlights prefix in bold)
function renderSuggestions(query, suggestions, totalMatches) {
  currentSuggestions = suggestions;
  suggestionsList.innerHTML = "";

  if (suggestions.length === 0) {
    suggestionsHeader.classList.add("hidden");
    emptyState.textContent = `No words found starting with "${query}" — notice below how fast the Trie still stopped!`;
    emptyState.classList.remove("hidden");
    return;
  }

  emptyState.classList.add("hidden");
  suggestionsHeader.classList.remove("hidden");
  matchSummary.textContent = `Showing top ${suggestions.length} of ${fmt(totalMatches)} matches`;

  suggestions.forEach((item, idx) => {
    const li = document.createElement("li");
    li.className = "suggestion-item";
    li.dataset.index = idx;

    const left = document.createElement("div");
    left.className = "word-left";

    const rank = document.createElement("span");
    rank.className = "rank-num";
    rank.textContent = `#${idx + 1}`;

    const wordSpan = document.createElement("span");
    const boldPrefix = document.createElement("span");
    boldPrefix.className = "prefix-bold";
    boldPrefix.textContent = item.word.slice(0, query.length);

    const restText = document.createTextNode(item.word.slice(query.length));
    wordSpan.appendChild(boldPrefix);
    wordSpan.appendChild(restText);

    left.appendChild(rank);
    left.appendChild(wordSpan);

    const right = document.createElement("div");
    right.className = "word-right";

    const score = document.createElement("span");
    score.className = "pop-score";
    score.textContent = `pop: ${fmt(item.freq)}`;

    const boostTag = document.createElement("span");
    boostTag.className = "boost-tag";
    boostTag.textContent = "+ Boost";

    right.appendChild(score);
    right.appendChild(boostTag);

    li.appendChild(left);
    li.appendChild(right);

    li.addEventListener("click", () => boostWord(item.word));
    suggestionsList.appendChild(li);
  });
}

// 4. Render Live Work-Saved & 3-Engine Comparison Cards
function renderTelemetry(query, stats) {
  telemetrySection.classList.remove("hidden");

  workSavedPct.textContent = `${stats.work_saved_pct}%`;
  opsSavedText.textContent = `${fmt(stats.ops_saved)} word checks avoided`;
  speedupValue.textContent = stats.speedup > 0 ? `${fmt(stats.speedup)}x` : "Instant";
  totalMatchesValue.textContent = fmt(stats.linear.matched_count);
  prefixEcho.textContent = `for prefix "${query}"`;

  // Engine numbers
  linearOps.textContent = `${fmt(stats.linear.ops)} checks`;
  linearTime.textContent = `${stats.linear.time_ms} ms`;

  binaryOps.textContent = `${fmt(stats.binary.ops)} checks`;
  binaryTime.textContent = `${stats.binary.time_ms} ms`;
  binaryDesc.textContent = `Found range in ${stats.binary.ops} checks, then had to sort ${fmt(stats.binary.matched_count)} matches.`;

  trieOps.textContent = `${fmt(stats.trie.ops)} hops`;
  trieTime.textContent = `${stats.trie.time_ms} ms`;

  // Visual bar widths relative to the slowest engine time
  const maxTime = Math.max(stats.linear.time_ms, stats.binary.time_ms, stats.trie.time_ms, 0.0001);
  linearBar.style.width = `${Math.max((stats.linear.time_ms / maxTime) * 100, 2)}%`;
  binaryBar.style.width = `${Math.max((stats.binary.time_ms / maxTime) * 100, 2)}%`;
  trieBar.style.width = `${Math.max((stats.trie.time_ms / maxTime) * 100, 1.5)}%`;
}

// 5. Boost a clicked word's popularity -> POST /api/boost
async function boostWord(word) {
  try {
    const res = await fetch("/api/boost", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ word }),
    });
    const data = await res.json();
    if (!res.ok) {
      showError(data.error);
      return;
    }
    showToast(`Boosted "${data.word}"! New popularity: ${fmt(data.new_freq)}`);
    // Re-run current search immediately so user sees the ranking climb live!
    runSearch(searchInput.value);
  } catch (err) {
    showError("Failed to boost word.");
  }
}

// 6. Switch Dataset Size Live -> POST /api/scale
scaleButtons.forEach((btn) => {
  btn.addEventListener("click", async () => {
    const size = btn.dataset.size;
    scaleButtons.forEach((b) => (b.disabled = true));
    statusPill.textContent = `Rebuilding engines (${size})...`;

    try {
      const res = await fetch("/api/scale", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ size }),
      });
      const data = await res.json();
      if (res.ok) {
        scaleButtons.forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        statusPill.textContent = `${fmt(data.total_words)} words loaded (${data.build_time_ms} ms)`;
        if (searchInput.value.trim()) {
          runSearch(searchInput.value);
        }
      }
    } catch (err) {
      showError("Failed to change dataset scale.");
    } finally {
      scaleButtons.forEach((b) => (b.disabled = false));
    }
  });
});

// 7. Add Custom Word Live -> POST /api/add
addWordForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  addWordMsg.textContent = "";
  addWordMsg.classList.remove("err");

  const word = newWordInput.value.trim();
  const popularity = Number(newPopInput.value);

  try {
    const res = await fetch("/api/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ word, popularity }),
    });
    const data = await res.json();

    if (!res.ok) {
      addWordMsg.textContent = data.error;
      addWordMsg.classList.add("err");
      return;
    }

    addWordMsg.textContent = `Added "${data.word}" (popularity: ${fmt(data.new_freq)}). Searching for it now...`;
    statusPill.textContent = `${fmt(data.total_words)} words loaded`;
    newWordInput.value = "";

    // Immediately show the newly added word in the search box!
    searchInput.value = data.word.slice(0, Math.min(3, data.word.length));
    runSearch(searchInput.value);
  } catch (err) {
    addWordMsg.textContent = "Server error while adding word.";
    addWordMsg.classList.add("err");
  }
});

// 8. Event Listeners: Live typing (with 60ms debounce), keyboard navigation, chips, clear
searchInput.addEventListener("input", () => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => runSearch(searchInput.value), 60);
});

kSelect.addEventListener("change", () => {
  if (searchInput.value.trim()) runSearch(searchInput.value);
});

clearBtn.addEventListener("click", () => {
  searchInput.value = "";
  searchInput.focus();
  runSearch("");
});

demoChips.forEach((chip) => {
  chip.addEventListener("click", () => {
    searchInput.value = chip.dataset.q;
    searchInput.focus();
    runSearch(chip.dataset.q);
  });
});

// Keyboard navigation: ArrowDown, ArrowUp, Enter to boost/select
searchInput.addEventListener("keydown", (e) => {
  const items = suggestionsList.querySelectorAll(".suggestion-item");
  if (items.length === 0) return;

  if (e.key === "ArrowDown") {
    e.preventDefault();
    selectedIndex = (selectedIndex + 1) % items.length;
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    selectedIndex = (selectedIndex - 1 + items.length) % items.length;
  } else if (e.key === "Enter" && selectedIndex >= 0) {
    e.preventDefault();
    const chosen = currentSuggestions[selectedIndex];
    if (chosen) boostWord(chosen.word);
    return;
  } else {
    return;
  }

  items.forEach((el, i) => el.classList.toggle("selected", i === selectedIndex));
});

// Initialize on page load
loadEngineInfo();