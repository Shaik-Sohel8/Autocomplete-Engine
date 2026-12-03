const headerMeta = document.getElementById("headerMeta");
const searchInput = document.getElementById("searchInput");
const kSelect = document.getElementById("kSelect");
const errorBanner = document.getElementById("errorBanner");
const matchMeta = document.getElementById("matchMeta");
const suggestionsList = document.getElementById("suggestionsList");
const emptyPrompt = document.getElementById("emptyPrompt");

const workCard = document.getElementById("workCard");
const linearOps = document.getElementById("linearOps");
const linearTime = document.getElementById("linearTime");
const trieOps = document.getElementById("trieOps");
const trieTime = document.getElementById("trieTime");
const workAvoided = document.getElementById("workAvoided");
const agreeStatus = document.getElementById("agreeStatus");
const triePath = document.getElementById("triePath");

const benchmarkBtn = document.getElementById("benchmarkBtn");
const benchmarkWrap = document.getElementById("benchmarkWrap");
const benchmarkBody = document.getElementById("benchmarkBody");

const manageWord = document.getElementById("manageWord");
const managePop = document.getElementById("managePop");
const addBtn = document.getElementById("addBtn");
const deleteBtn = document.getElementById("deleteBtn");
const manageFeedback = document.getElementById("manageFeedback");
const csvFile = document.getElementById("csvFile");
const resetBtn = document.getElementById("resetBtn");

let debounceTimer = null;
let latestReqId = 0;
let selectedIdx = -1;
let currentItems = [];

function fmtNum(n) {
  return Number(n).toLocaleString();
}

// Formats milliseconds cleanly into µs when under 1 ms (e.g., 0.0134 ms -> "13.4 µs")
function fmtTime(ms) {
  if (ms < 1) {
    return `${(ms * 1000).toFixed(1)} µs`;
  }
  return `${ms.toFixed(1)} ms`;
}

function updateHeader(info) {
  headerMeta.textContent = `${fmtNum(info.total_words)} words in ${fmtNum(
    info.node_count
  )} Trie nodes, built in ${info.build_time_ms} ms`;
}

function showManageMsg(msg, isError = false) {
  manageFeedback.textContent = msg;
  manageFeedback.className = `feedback ${isError ? "error" : "success"}`;
}

// 1. Load initial dictionary info
async function loadInfo() {
  try {
    const res = await fetch("/api/info");
    const info = await res.json();
    updateHeader(info);
  } catch {
    headerMeta.textContent = "Server offline — run 'python app.py'";
  }
}

// 2. Live Search
async function runSearch(rawQuery) {
  const query = rawQuery.trim();
  const k = kSelect.value;
  selectedIdx = -1;
  errorBanner.classList.add("hidden");

  if (!query) {
    currentItems = [];
    suggestionsList.innerHTML = "";
    matchMeta.classList.add("hidden");
    workCard.classList.add("hidden");
    emptyPrompt.textContent =
      "Start typing above to search suggestions ranked by popularity.";
    emptyPrompt.classList.remove("hidden");
    return;
  }

  const reqId = ++latestReqId;
  try {
    const res = await fetch(
      `/api/search?q=${encodeURIComponent(query)}&k=${encodeURIComponent(k)}`
    );
    const data = await res.json();
    if (reqId !== latestReqId) return;

    if (!res.ok) {
      currentItems = [];
      suggestionsList.innerHTML = "";
      matchMeta.classList.add("hidden");
      workCard.classList.add("hidden");
      emptyPrompt.classList.add("hidden");
      errorBanner.textContent = data.error || "Invalid input.";
      errorBanner.classList.remove("hidden");
      return;
    }

    renderSuggestions(data);
    renderWorkSaved(data.stats);
  } catch {
    errorBanner.textContent = "Could not connect to Flask server.";
    errorBanner.classList.remove("hidden");
  }
}

function renderSuggestions(data) {
  currentItems = data.suggestions;
  suggestionsList.innerHTML = "";

  if (data.matched_count === 0) {
    matchMeta.textContent = `0 matching words for "${data.query}"`;
    matchMeta.classList.remove("hidden");
    emptyPrompt.classList.add("hidden");
    return;
  }

  emptyPrompt.classList.add("hidden");
  matchMeta.textContent = `${fmtNum(data.matched_count)} matching words, showing ${fmtNum(
    data.showing_count
  )}`;
  matchMeta.classList.remove("hidden");

  data.suggestions.forEach((item, idx) => {
    const li = document.createElement("li");
    li.className = "suggestion-item";
    li.title = "Click to boost popularity (+20%)";

    const wordSpan = document.createElement("span");
    wordSpan.className = "word-text";

    const prefixSpan = document.createElement("span");
    prefixSpan.className = "prefix-hl";
    prefixSpan.textContent = item.word.slice(0, data.query.length);

    wordSpan.appendChild(prefixSpan);
    wordSpan.appendChild(document.createTextNode(item.word.slice(data.query.length)));

    const popSpan = document.createElement("span");
    popSpan.className = "pop-num";
    popSpan.textContent = fmtNum(item.freq);

    li.appendChild(wordSpan);
    li.appendChild(popSpan);

    li.addEventListener("click", () => boostWord(item.word));
    suggestionsList.appendChild(li);
  });
}

function renderWorkSaved(stats) {
  workCard.classList.remove("hidden");

  linearOps.textContent = fmtNum(stats.linear_ops);
  linearTime.textContent = fmtTime(stats.linear_ms);

  trieOps.textContent = fmtNum(stats.trie_ops);
  trieTime.textContent = fmtTime(stats.trie_ms);

  workAvoided.textContent = `${stats.work_avoided_pct.toFixed(2)}%`;
  agreeStatus.textContent = stats.both_agree
    ? "✓ Both methods agree"
    : "⚠ Results differ";

  // Render Trie path boxes
  triePath.innerHTML = "";
  stats.path.forEach((step) => {
    const box = document.createElement("div");
    box.className = `path-node${step.found ? "" : " missing"}`;

    const ch = document.createElement("div");
    ch.className = "path-char";
    ch.textContent = step.char;

    const count = document.createElement("div");
    count.className = "path-count";
    count.textContent = fmtNum(step.count);

    box.appendChild(ch);
    box.appendChild(count);
    triePath.appendChild(box);
  });
}

// 3. Click suggestion -> boost popularity live
async function boostWord(word) {
  try {
    const res = await fetch("/api/boost", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ word }),
    });
    const data = await res.json();
    if (res.ok) {
      updateHeader(data.info);
      showManageMsg(`Boosted "${data.word}" to popularity ${fmtNum(data.freq)}.`);
      runSearch(searchInput.value);
    }
  } catch {
    /* ignore */
  }
}

// 4. Run Scaling Benchmark
benchmarkBtn.addEventListener("click", async () => {
  benchmarkBtn.disabled = true;
  benchmarkBtn.textContent = "Running benchmark...";

  try {
    const res = await fetch("/api/benchmark", { method: "POST" });
    const data = await res.json();

    benchmarkBody.innerHTML = "";
    data.rows.forEach((row) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${fmtNum(row.size)}</td>
        <td class="num">${row.build_ms.toFixed(1)} ms</td>
        <td class="num">${fmtTime(row.linear_ms)}</td>
        <td class="num">${fmtTime(row.trie_ms)}</td>
        <td class="num">${fmtNum(row.speedup)}×</td>
      `;
      benchmarkBody.appendChild(tr);
    });
    benchmarkWrap.classList.remove("hidden");
  } catch {
    showManageMsg("Benchmark failed. Make sure Flask is running.", true);
  } finally {
    benchmarkBtn.disabled = false;
    benchmarkBtn.textContent = "Run benchmark";
  }
});

// 5. Add or Update Word
addBtn.addEventListener("click", async () => {
  const word = manageWord.value.trim();
  const popularity = Number(managePop.value);

  try {
    const res = await fetch("/api/word", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ word, popularity }),
    });
    const data = await res.json();
    if (!res.ok) {
      showManageMsg(data.error, true);
      return;
    }

    updateHeader(data.info);
    showManageMsg(
      `${data.action === "added" ? "Added" : "Updated"} "${data.word}" (popularity: ${fmtNum(
        data.freq
      )}).`
    );
    manageWord.value = "";
    searchInput.value = data.word.slice(0, Math.min(3, data.word.length));
    runSearch(searchInput.value);
  } catch {
    showManageMsg("Could not reach server.", true);
  }
});

// 6. Delete Word
deleteBtn.addEventListener("click", async () => {
  const word = manageWord.value.trim();

  try {
    const res = await fetch("/api/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ word }),
    });
    const data = await res.json();
    if (!res.ok) {
      showManageMsg(data.error, true);
      return;
    }

    updateHeader(data.info);
    showManageMsg(`Deleted "${data.word}" from both engines.`);
    manageWord.value = "";
    if (searchInput.value.trim()) runSearch(searchInput.value);
  } catch {
    showManageMsg("Could not reach server.", true);
  }
});

// 7. Upload Custom CSV / TXT List
csvFile.addEventListener("change", async () => {
  const file = csvFile.files[0];
  if (!file) return;

  const formData = new FormData();
  formData.append("file", file);
  headerMeta.textContent = `Loading ${file.name}...`;

  try {
    const res = await fetch("/api/upload", {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) {
      showManageMsg(data.error, true);
      loadInfo();
      return;
    }

    updateHeader(data);
    resetBtn.classList.remove("hidden");
    showManageMsg(
      `Loaded ${fmtNum(data.total_words)} words from "${file.name}"${
        data.skipped > 0 ? ` (${fmtNum(data.skipped)} invalid lines skipped)` : ""
      }.`
    );
    if (searchInput.value.trim()) runSearch(searchInput.value);
  } catch {
    showManageMsg("Upload failed.", true);
    loadInfo();
  }
});

// 8. Reset back to default 333K word list
resetBtn.addEventListener("click", async () => {
  headerMeta.textContent = "Reloading default 333,333-word list...";
  const res = await fetch("/api/reset", { method: "POST" });
  const info = await res.json();
  updateHeader(info);
  resetBtn.classList.add("hidden");
  csvFile.value = "";
  showManageMsg("Restored default 333,333-word dictionary.");
  if (searchInput.value.trim()) runSearch(searchInput.value);
});

// 9. Input & Keyboard Navigation
searchInput.addEventListener("input", () => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => runSearch(searchInput.value), 50);
});

kSelect.addEventListener("change", () => {
  if (searchInput.value.trim()) runSearch(searchInput.value);
});

searchInput.addEventListener("keydown", (e) => {
  const items = suggestionsList.querySelectorAll(".suggestion-item");
  if (!items.length) return;

  if (e.key === "ArrowDown") {
    e.preventDefault();
    selectedIdx = (selectedIdx + 1) % items.length;
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    selectedIdx = (selectedIdx - 1 + items.length) % items.length;
  } else if (e.key === "Enter" && selectedIdx >= 0) {
    e.preventDefault();
    boostWord(currentItems[selectedIdx].word);
    return;
  } else {
    return;
  }

  items.forEach((el, i) => el.classList.toggle("selected", i === selectedIdx));
});

// Start up
loadInfo();