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

let debounceTimer = null;

function fmtNum(n) {
  return Number(n).toLocaleString();
}

function fmtTime(ms) {
  return ms < 1 ? `${(ms * 1000).toFixed(1)} µs` : `${ms.toFixed(1)} ms`;
}

// 1. Load dictionary summary when the page opens
async function loadInfo() {
  try {
    const res = await fetch("/api/info");
    const info = await res.json();
    headerMeta.textContent = `${fmtNum(info.total_words)} words in ${fmtNum(
      info.node_count
    )} Trie nodes, built in ${info.build_time_ms} ms`;
  } catch {
    headerMeta.textContent = "Server offline — run 'python app.py'";
  }
}

// 2. Call Flask /api/search whenever the user types
async function runSearch(rawQuery) {
  const query = rawQuery.trim();
  const k = kSelect.value;
  errorBanner.classList.add("hidden");

  if (!query) {
    suggestionsList.innerHTML = "";
    matchMeta.classList.add("hidden");
    workCard.classList.add("hidden");
    emptyPrompt.classList.remove("hidden");
    return;
  }

  try {
    const res = await fetch(
      `/api/search?q=${encodeURIComponent(query)}&k=${encodeURIComponent(k)}`
    );
    const data = await res.json();

    if (!res.ok) {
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

// 3. Display ranked words with bold prefix highlighting
function renderSuggestions(data) {
  suggestionsList.innerHTML = "";
  emptyPrompt.classList.add("hidden");

  if (data.matched_count === 0) {
    matchMeta.textContent = `0 matching words for "${data.query}"`;
    matchMeta.classList.remove("hidden");
    return;
  }

  matchMeta.textContent = `${fmtNum(data.matched_count)} matching words, showing ${fmtNum(
    data.showing_count
  )}`;
  matchMeta.classList.remove("hidden");

  data.suggestions.forEach((item) => {
    const li = document.createElement("li");
    li.className = "suggestion-item";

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
    suggestionsList.appendChild(li);
  });
}

// 4. Display Work Saved stats & Trie path boxes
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

// 5. Run Scaling Benchmark on click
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
  } finally {
    benchmarkBtn.disabled = false;
    benchmarkBtn.textContent = "Run benchmark";
  }
});

// 6. Listen to typing (with 50ms debounce) and Top-K dropdown
searchInput.addEventListener("input", () => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => runSearch(searchInput.value), 50);
});

kSelect.addEventListener("change", () => {
  if (searchInput.value.trim()) runSearch(searchInput.value);
});

loadInfo();