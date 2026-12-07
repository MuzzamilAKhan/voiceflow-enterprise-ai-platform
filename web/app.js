const $ = (id) => document.getElementById(id);
let current = null,
  profile = null,
  busy = false,
  voice = null,
  audioUrl = null,
  sequence = 0;
async function api(path, method = "GET", data) {
  const r = await fetch("/api" + path, {
    method,
    credentials: "same-origin",
    headers: data === undefined ? {} : { "Content-Type": "application/json" },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  const j = await r.json();
  if (!r.ok)
    throw new Error(
      typeof j.detail === "string" ? j.detail : `Request failed (${r.status})`,
    );
  return j;
}
const note = (t) => {
  $("notice").textContent = t || "";
};
function stage(t) {
  $("stage").textContent = t;
  $("orb").classList.toggle("active", busy);
}
function lock(v) {
  busy = v;
  for (const el of document.querySelectorAll(
    "#text-form input,#text-form button,#new,#delete,#conversations button,[data-sample],#logout",
  ))
    el.disabled = v;
  $("mic").disabled =
    v || profile?.mode !== "live" || !current || !$("consent").checked;
  $("stop").disabled = !voice;
  stage(v ? "Working…" : "Ready");
}
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function bubble(who, text) {
  const el = node("div", undefined, "bubble " + (who === "You" ? "user" : ""));
  el.append(node("small", who), node("span", text));
  $("messages").append(el);
  $("messages").scrollTop = $("messages").scrollHeight;
}
async function refresh() {
  const seq = ++sequence;
  const convs = await api("/conversations");
  if (seq !== sequence) return;
  const list = $("conversations");
  list.replaceChildren();
  for (const c of convs) {
    const b = node("button", c.title, current?.id === c.id ? "selected" : "");
    b.disabled = busy;
    b.onclick = () => select(c).catch((e) => note(e.message));
    list.append(b);
  }
  if (!current && convs.length) await select(convs[0]);
}
async function select(c) {
  current = c;
  $("conversation-title").textContent = c.title;
  $("messages").replaceChildren();
  const rows = await api("/conversations/" + c.id);
  if (current?.id !== c.id) return;
  for (const r of rows) {
    bubble("You", r.text);
    bubble(
      `Agent · ${turnLabel(r)}`,
      r.status === "complete"
        ? r.reply
        : `${r.status}: ${r.error || "pending"}`,
    );
  }
  await refresh();
  lock(false);
}
async function makeConversation() {
  const c = await api("/conversations", "POST", {
    title:
      "Session " +
      new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  });
  await select(c);
}
// These labels describe configuration, not proof of a successful LLM call.
function providerLabel(p) {
  if (p.llm_provider === "ollama") {
    return `${p.mode === "live" ? "HYBRID VOICE" : "LOCAL AI"} · Ollama / ${p.llm_model || "model not reported"}`;
  }
  if (p.llm_provider === "openai") return `LIVE VOICE · OpenAI / ${p.llm_model || "model not reported"}`;
  return p.mode === "live" ? "LIVE VOICE · Rules" : "OFFLINE DEMO · Rules";
}
function actualProvider(t) {
  if (t.fallback_reason) return "Rules (fallback: " + t.fallback_reason + ")";
  if (t.actual_provider === "deterministic") return "Rules";
  if (t.actual_provider === "ollama" || t.actual_provider === "openai") {
    const label = t.actual_provider === "ollama" ? "Ollama" : "OpenAI";
    const speed = t.tokens_per_second == null ? "" : ` · ${t.tokens_per_second.toFixed(2)} tok/s`;
    return `${label}${t.actual_model ? " / " + t.actual_model : ""}${speed}`;
  }
  return "Provider not recorded";
}
async function refreshProviderHealth() {
  const button = $("provider-health");
  button.disabled = true;
  try {
    const h = await api("/provider-health");
    button.textContent = "LLM health: " + h.status.replaceAll("_", " ");
  } catch {
    button.textContent = "LLM health: check failed";
  } finally {
    button.disabled = false;
  }
}
function turnLabel(t) {
  const tokens = `${t.input_tokens ?? 0} in / ${t.output_tokens ?? 0} out`;
  return `${actualProvider(t)} · ${t.intent || "unknown"} · ${Math.round(t.total_ms)} ms server turn · ${Math.round(t.agent_ms ?? 0)} ms agent · ${tokens} tokens`;
}

async function enter() {
  profile = await api("/me");
  $("login").hidden = true;
  $("workspace").hidden = false;
  $("who").textContent = profile.username;
  $("mode").textContent = providerLabel(profile);
  if (!$("provider-health")) {
    const button = node("button", "Check LLM health", "outline");
    button.id = "provider-health";
    button.onclick = refreshProviderHealth;
    $("mode").after(button);
  }
  void refreshProviderHealth();
  $("mode").title = "Configured provider; individual turns may use deterministic rules or fallback.";
  $("voice-info").textContent =
    profile.mode === "live"
      ? "Deepgram streaming STT and turn-based TTS. Speech requests use provider credits."
      : profile.llm_provider === "ollama"
        ? "Local Ollama text inference. Microphone disabled; no cloud speech or LLM API fees in this mode."
        : "Offline text scenario. Enable live providers in .env to use microphone.";
  await refresh();
  if (!current) await makeConversation();
  lock(false);
}
$("login-form").onsubmit = async (e) => {
  e.preventDefault();
  $("login-error").textContent = "";
  try {
    await api("/login", "POST", {
      username: $("username").value,
      password: $("password").value,
    });
    $("password").value = "";
    await enter();
  } catch (e) {
    $("login-error").textContent = e.message;
  }
};
$("new").onclick = () => makeConversation().catch((e) => note(e.message));
$("delete").onclick = async () => {
  if (!current || !confirm("Delete this conversation and its turns?")) return;
  try {
    await api("/conversations/" + current.id, "DELETE");
    current = null;
    $("messages").replaceChildren();
    await refresh();
    if (!current) await makeConversation();
  } catch (e) {
    note(e.message);
  }
};
$("logout").onclick = async () => {
  await api("/logout", "POST");
  location.reload();
};
$("consent").onchange = () => lock(busy);
function present(out) {
  const t = out.turn;
  if (t.status !== "complete") {
    bubble("Agent", t.error || t.status);
    note("Turn failed. Start a new request to try again.");
    return;
  }
  bubble(`Agent · ${turnLabel(t)}`, t.reply);
  note(
    `${turnLabel(t)}${t.error ? " · audio unavailable" : ""}`,
  );
  if (out.audio) {
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    const raw = Uint8Array.from(atob(out.audio), (c) => c.charCodeAt(0));
    audioUrl = URL.createObjectURL(new Blob([raw], { type: "audio/wav" }));
    $("audio").src = audioUrl;
    $("audio")
      .play()
      .catch(() => note("Response ready. Press play to listen."));
  } else if (
    profile.mode === "demo" &&
    $("play-demo").checked &&
    "speechSynthesis" in window
  ) {
    speechSynthesis.cancel();
    speechSynthesis.speak(new SpeechSynthesisUtterance(t.reply));
  }
}
$("text-form").onsubmit = async (e) => {
  e.preventDefault();
  if (busy || !current) return;
  const text = $("message").value.trim();
  if (!text) return;
  lock(true);
  $("message").value = "";
  bubble("You", text);
  try {
    present(
      await api("/turns", "POST", {
        conversation_id: current.id,
        request_id: crypto.randomUUID(),
        text,
      }),
    );
  } catch (e) {
    note(e.message);
    bubble("Agent", "Request failed. Your message may not have been saved.");
  } finally {
    lock(false);
  }
};
for (const b of document.querySelectorAll("[data-sample]"))
  b.onclick = () => {
    $("message").value = b.dataset.sample;
    $("text-form").requestSubmit();
  };
async function releaseVoice(v) {
  if (!v) return;
  clearTimeout(v.timer);
  v.stream?.getTracks().forEach((t) => t.stop());
  try {
    v.worklet?.disconnect();
    v.source?.disconnect();
    if (v.ctx && v.ctx.state !== "closed") await v.ctx.close();
  } catch {}
  if (voice === v) voice = null;
  $("stop").disabled = true;
}
async function stopVoice() {
  const v = voice;
  if (!v || v.stopping) return;
  v.stopping = true;
  $("stop").disabled = true;
  stage("Finalizing transcript…");
  v.source?.disconnect();
  if (v.worklet) {
    await new Promise((resolve) => {
      const timer = setTimeout(resolve, 400);
      v.flush = () => {
        clearTimeout(timer);
        resolve();
      };
      v.worklet.port.postMessage("flush");
    });
  }
  if (v.ws.readyState === WebSocket.OPEN) v.ws.send("stop");
  await releaseVoice(v);
}
$("stop").onclick = () => stopVoice().catch((e) => note(e.message));
$("mic").onclick = async () => {
  if (busy || !current || !$("consent").checked || profile.mode !== "live")
    return;
  lock(true);
  note("Requesting microphone access…");
  $("interim").textContent = "";
  const v = {};
  voice = v;
  try {
    v.stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
      },
    });
    v.ctx = new AudioContext({ sampleRate: 16000 });
    await v.ctx.audioWorklet.addModule("/assets/pcm-worklet.js");
    await v.ctx.resume();
    v.ws = new WebSocket(
      `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws/voice`,
    );
    await new Promise((resolve, reject) => {
      const t = setTimeout(() => reject(new Error("Connection timeout")), 8000);
      v.ws.onopen = () => {
        clearTimeout(t);
        resolve();
      };
      v.ws.onerror = () => {
        clearTimeout(t);
        reject(new Error("Voice connection failed"));
      };
      v.ws.onclose = () => {
        clearTimeout(t);
        reject(new Error("Voice connection closed"));
      };
    });
    v.ws.onmessage = async (e) => {
      const m = JSON.parse(e.data);
      if (m.type === "transcript") $("interim").textContent = m.text;
      if (m.type === "stage") stage(m.stage);
      if (m.type === "result") {
        bubble("You", m.turn.text);
        present(m);
        $("interim").textContent = "";
      }
      if (m.type === "error") {
        note(m.message);
        $("interim").textContent = "";
      }
    };
    v.ws.onclose = async () => {
      await releaseVoice(v);
      lock(false);
    };
    v.ws.onerror = () => note("Voice connection error");
    v.ws.send(
      JSON.stringify({
        conversation_id: current.id,
        request_id: crypto.randomUUID(),
        sample_rate: v.ctx.sampleRate,
        consent: true,
      }),
    );
    v.source = v.ctx.createMediaStreamSource(v.stream);
    v.worklet = new AudioWorkletNode(v.ctx, "pcm-processor");
    v.worklet.port.onmessage = (e) => {
      if (e.data === "flushed") {
        v.flush?.();
        return;
      }
      if (v.ws.readyState === WebSocket.OPEN) {
        if (v.ws.bufferedAmount > 262144) {
          note("Network too slow; recording stopped.");
          v.ws.close();
          return;
        }
        v.ws.send(e.data);
      }
    };
    const gain = v.ctx.createGain();
    gain.gain.value = 0;
    v.source.connect(v.worklet).connect(gain).connect(v.ctx.destination);
    $("stop").disabled = false;
    v.timer = setTimeout(stopVoice, (profile.max_audio_seconds - 1) * 1000);
    stage("Listening…");
    note("Recording started. Stop when finished.");
  } catch (e) {
    if (v.ws && v.ws.readyState < 2) v.ws.close();
    await releaseVoice(v);
    lock(false);
    note(e.message);
  }
};
async function loadMetrics() {
  const m = await api("/metrics");
  $("stats").replaceChildren();
  for (const [label, val] of [
    ["Turns", m.turns],
    ["Completed", m.complete],
    ["Failed", m.failed],
    ["P50 latency", m.p50_ms === null ? "—" : Math.round(m.p50_ms) + " ms"],
    ["P95 latency", m.p95_ms === null ? "—" : Math.round(m.p95_ms) + " ms"],
    [
      "Estimated provider cost",
      m.estimated_usd === null ? "Unknown" : "$" + m.estimated_usd.toFixed(4),
    ],
    ["Audio seconds", m.audio_seconds],
    ["Open escalations", m.open_escalations],
  ]) {
    const el = node("div", undefined, "stat");
    el.append(node("span", label), node("strong", String(val)));
    $("stats").append(el);
  }
}
async function loadTickets() {
  const rows = await api("/escalations");
  $("ticket-list").replaceChildren();
  if (!rows.length)
    $("ticket-list").append(
      node("p", "No tickets yet. Try the refund scenario."),
    );
  for (const t of rows) {
    const div = node("div", undefined, "ticket");
    const info = node("div", "Ticket " + t.id.slice(0, 8));
    info.append(
      node(
        "small",
        t.status + " · " + new Date(t.created * 1000).toLocaleString(),
      ),
    );
    const b = node("button", "Close");
    b.disabled = t.status === "closed";
    b.onclick = async () => {
      try {
        await api("/escalations/" + t.id + "/close", "POST");
        await loadTickets();
      } catch (e) {
        note(e.message);
      }
    };
    div.append(info, b);
    $("ticket-list").append(div);
  }
}
for (const b of document.querySelectorAll("[data-page]"))
  b.onclick = async () => {
    for (const p of document.querySelectorAll(".page"))
      p.hidden = p.id !== b.dataset.page;
    for (const x of document.querySelectorAll("[data-page]"))
      x.classList.toggle("selected", x === b);
    $("heading").textContent = b.textContent.slice(5);
    try {
      if (b.dataset.page === "analytics") await loadMetrics();
      if (b.dataset.page === "tickets") await loadTickets();
    } catch (e) {
      note(e.message);
    }
  };
$("wer-form").onsubmit = async (e) => {
  e.preventDefault();
  try {
    const r = await api("/evaluate", "POST", {
      reference: $("reference").value,
      hypothesis: $("hypothesis").value,
    });
    $("wer-result").textContent =
      `${(r.wer * 100).toFixed(1)}% WER · ${r.edits} edits / ${r.reference_words} reference words`;
  } catch (e) {
    note(e.message);
  }
};
enter().catch(() => {});
