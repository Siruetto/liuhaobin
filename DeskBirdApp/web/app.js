const state = {
  lastEventId: 0,
  allReminders: [],
  reminderFilter: "pending",
  importItems: [],
  popupReminderId: null,
  popupQueue: [],
  coachPlan: null,
  chatPending: false,
  recognition: null,
  voiceBaseText: "",
  voiceListening: false,
  voiceStarting: false,
  voiceStopping: false,
  voiceHadSpeech: false,
  voiceError: false,
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: {"Content-Type": "application/json"},
    ...options,
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "请求失败");
  }
  return data;
}

function showToast(message, type = "info") {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.toggle("error", type === "error");
  toast.classList.toggle("warning", type === "warning");
  toast.setAttribute("role", type === "error" ? "alert" : "status");
  toast.classList.remove("hidden");
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(
    () => toast.classList.add("hidden"),
    type === "error" ? 4500 : 2600,
  );
}

function showError(error) {
  showToast(error?.message || String(error), "error");
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
    reader.onerror = () => reject(new Error("读取文件失败"));
    reader.readAsDataURL(file);
  });
}

async function runBusy(button, label, task) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = label;
  try {
    return await task();
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

async function runFormBusy(form, label, task) {
  const button = form.querySelector('button[type="submit"]');
  return runBusy(button, label, task);
}

function confirmDelete({title, message, detail = ""}) {
  const modal = $("#delete-modal");
  $("#delete-title").textContent = title;
  $("#delete-message").textContent = message;
  $("#delete-detail").textContent = detail;
  $("#delete-detail").classList.toggle("hidden", !detail);
  modal.classList.remove("hidden");
  $("#delete-cancel").focus();
  return new Promise((resolve) => {
    const finish = (result) => {
      modal.classList.add("hidden");
      $("#delete-cancel").onclick = null;
      $("#delete-confirm").onclick = null;
      modal.onclick = null;
      document.removeEventListener("keydown", onKey);
      resolve(result);
    };
    const onKey = (event) => {
      if (event.key === "Escape") finish(false);
    };
    $("#delete-cancel").onclick = () => finish(false);
    $("#delete-confirm").onclick = () => finish(true);
    modal.onclick = (event) => {
      if (event.target === modal) finish(false);
    };
    document.addEventListener("keydown", onKey);
  });
}

function createDeleteButton({
  label = "删除",
  title,
  message,
  detail = "",
  onConfirm,
}) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "delete-action";
  button.textContent = label;
  button.onclick = async () => {
    if (!(await confirmDelete({title, message, detail}))) return;
    try {
      await onConfirm();
    } catch (error) {
      showError(error);
    }
  };
  return button;
}

function addMessage(role, text, actions = []) {
  const log = $("#chat-log");
  const article = document.createElement("article");
  article.className = `message ${role}`;
  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = role === "user" ? "我" : "鸟";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  const paragraph = document.createElement("p");
  paragraph.textContent = text;
  bubble.appendChild(paragraph);
  const actionText = actions.map((item) => `${item.tool} ${item.ok ? "✓" : "✗"}`).join(" · ");
  if (actionText) {
    const line = document.createElement("div");
    line.className = "action-line";
    line.textContent = `工具: ${actionText}`;
    bubble.appendChild(line);
  }
  article.append(avatar, bubble);
  log.appendChild(article);
  log.scrollTop = log.scrollHeight;
}

async function sendMessage(text) {
  const message = (text || "").trim();
  if (!message) return;
  if (state.chatPending) {
    showToast("上一条消息仍在处理中，请稍候", "warning");
    return;
  }
  state.chatPending = true;
  const sendButton = $(".send");
  if (sendButton) sendButton.disabled = true;
  addMessage("user", message);
  try {
    const data = await api("/api/chat", {
      method: "POST",
      body: JSON.stringify({message}),
    });
    addMessage("bot", data.reply, data.actions);
    await refreshReminders();
  } catch (error) {
    addMessage("bot", `出错了：${error.message}`);
  } finally {
    state.chatPending = false;
    if (sendButton) sendButton.disabled = false;
  }
}

function typeLabel(type) {
  return {once: "一次性", daily: "每天", interval: "间隔"}[type] || type;
}

function reminderIsOverdue(reminder) {
  if (reminder.status !== "pending") return false;
  const when = new Date(reminder.remind_at.replace(" ", "T"));
  return when.getTime() < Date.now();
}

function reminderCard(reminder, showActions = true) {
  const card = document.createElement("article");
  card.className = `reminder ${reminder.status === "done" ? "done" : ""} ${
    reminderIsOverdue(reminder) ? "overdue" : ""
  }`;
  const head = document.createElement("header");
  const time = document.createElement("time");
  time.textContent = reminder.remind_at;
  const tag = document.createElement("span");
  tag.className = "type-tag";
  tag.textContent = typeLabel(reminder.repeat_type);
  head.append(time, tag);
  const content = document.createElement("p");
  content.textContent = reminder.content;
  card.append(head, content);
  const status = document.createElement("span");
  status.className = "reminder-status";
  status.textContent =
    reminder.status === "done"
      ? "已完成"
      : reminderIsOverdue(reminder)
        ? "已过期，等待处理"
        : "待处理";
  card.appendChild(status);
  if (showActions) {
    const actions = document.createElement("div");
    actions.className = "reminder-actions";
    if (reminder.status === "pending") {
      const done = document.createElement("button");
      done.textContent = "完成";
      done.onclick = () => updateReminder(reminder.reminder_id, "done");
      const snooze = document.createElement("button");
      snooze.textContent = "推迟 10 分钟";
      snooze.onclick = () => updateReminder(reminder.reminder_id, "snooze");
      actions.append(done, snooze);
    }
    actions.appendChild(
      createDeleteButton({
        title: "删除提醒",
        message: `删除“${reminder.content}”？`,
        detail: "删除后不会再触发，也不会出现在提醒历史中。",
        onConfirm: async () => {
          await api(`/api/reminders/${reminder.reminder_id}`, {
            method: "DELETE",
          });
          $("#reminder-popup").classList.add("hidden");
          await refreshReminders();
          showToast("提醒已删除");
        },
      }),
    );
    card.appendChild(actions);
  }
  return card;
}

function renderHomeReminders() {
  const list = $("#reminder-list");
  list.replaceChildren();
  const pending = state.allReminders.filter((reminder) => reminder.status === "pending");
  if (!pending.length) {
    list.innerHTML = '<div class="empty">还没有提醒。试试对它说“提醒我明天 22:00 交作业”。</div>';
    $("#next-reminder").textContent = "还没有提醒";
    return;
  }
  pending.slice(0, 5).forEach((reminder) => {
    list.appendChild(reminderCard(reminder, false));
  });
  $("#next-reminder").textContent = pending[0].remind_at;
}

function renderSchedule() {
  const grid = $("#schedule-grid");
  grid.replaceChildren();
  const pending = state.allReminders.filter((reminder) => reminder.status === "pending");
  const done = state.allReminders.filter((reminder) => reminder.status === "done");
  $("#stat-pending").textContent = pending.length;
  $("#stat-overdue").textContent = pending.filter(reminderIsOverdue).length;
  $("#stat-done").textContent = done.length;

  let visible = state.allReminders;
  if (state.reminderFilter === "pending") {
    visible = pending;
  } else if (state.reminderFilter === "done") {
    visible = done;
  }
  if (!visible.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent =
      state.reminderFilter === "done" ? "还没有已完成的提醒。" : "当前没有提醒。";
    grid.appendChild(empty);
    return;
  }
  visible.forEach((reminder) => grid.appendChild(reminderCard(reminder)));
}

async function refreshReminders() {
  const data = await api("/api/reminders?status=all");
  state.allReminders = data.reminders || [];
  renderHomeReminders();
  renderSchedule();
}

function renderCoachPlan() {
  const plan = state.coachPlan;
  if (!plan) return;
  const counts = plan.source_counts || {};
  const list = $("#coach-plan");
  const apply = $("#coach-apply");
  list.replaceChildren();
  $("#coach-data").textContent =
    `${counts.pending_tasks || 0} 项任务 · ${counts.due_cards || 0} 张卡`;
  if (plan.empty) {
    $("#coach-summary").textContent =
      "暂时没有可用数据。添加任务、考试、复习卡或论文后，教练会立即给出建议。";
    apply.disabled = true;
    apply.textContent = "暂无可写入建议";
    return;
  }
  $("#coach-summary").textContent =
    `读取了 ${counts.pending_tasks || 0} 项任务、${counts.exams || 0} 场考试、` +
    `${counts.weak_points || 0} 个薄弱点、${counts.due_cards || 0} 张到期卡和 ` +
    `${counts.papers || 0} 篇论文。`;
  plan.recommendations.forEach((item, index) => {
    const card = document.createElement("article");
    card.className = `coach-item ${item.already_applied ? "applied" : ""}`;
    const head = document.createElement("header");
    const title = document.createElement("strong");
    title.textContent = `${index + 1}. ${item.title}`;
    const time = document.createElement("span");
    time.className = "coach-time";
    time.textContent = `${item.estimated_minutes} 分钟`;
    head.append(title, time);
    const reason = document.createElement("p");
    reason.textContent = `${item.reason} · 建议 ${item.suggested_due_at.slice(5)}`;
    card.append(head, reason);
    list.appendChild(card);
  });
  const pending = plan.recommendations.filter((item) => !item.already_applied);
  apply.disabled = pending.length === 0;
  apply.textContent = pending.length
    ? `一键写入时间任务（${pending.length} 条）`
    : "建议已全部写入时间域";
}

async function loadCoachPlan() {
  state.coachPlan = await api("/api/coach/today");
  renderCoachPlan();
}

async function applyCoachPlan() {
  const button = $("#coach-apply");
  const count = state.coachPlan?.recommendations?.filter(
    (item) => !item.already_applied,
  ).length || 0;
  const result = await runBusy(button, "正在写入时间域…", async () =>
    api("/api/coach/apply", {
      method: "POST",
      body: JSON.stringify({limit: Math.min(3, count)}),
    }),
  );
  state.coachPlan = result.plan;
  renderCoachPlan();
  showToast(
    `已写入 ${result.created.length} 条任务` +
      (result.skipped.length ? `，${result.skipped.length} 条未重复创建` : ""),
  );
}

async function updateReminder(id, action) {
  const isCurrentPopup = state.popupReminderId === id;
  const buttons = [$("#popup-done"), $("#popup-snooze"), $("#popup-close")];
  if (isCurrentPopup) {
    buttons.forEach((button) => {
      button.disabled = true;
    });
  }
  try {
    await api(`/api/reminders/${id}`, {
      method: "PATCH",
      body: JSON.stringify({action, minutes: 10}),
    });
    await refreshReminders();
    if (isCurrentPopup) dismissPopup();
    showToast(action === "done" ? "已标记完成" : "已推迟 10 分钟");
  } catch (error) {
    showError(error);
  } finally {
    if (isCurrentPopup) {
      buttons.forEach((button) => {
        button.disabled = false;
      });
    }
  }
}

async function loadStatus() {
  const data = await api("/api/status");
  $("#mode").textContent =
    data.mode === "offline" ? "离线模式" : `大模型 · ${data.model || "已连接"}`;
  $("#agent-status").textContent = "核心服务在线";
  state.lastEventId = data.latest_event_id || 0;
}

async function loadConversation() {
  const data = await api("/api/conversation");
  const messages = data.messages || [];
  if (!messages.length) return;
  const log = $("#chat-log");
  log.replaceChildren();
  messages.forEach((message) => {
    addMessage(message.role === "assistant" ? "bot" : "user", message.content);
  });
}

function speak(text) {
  if (!("speechSynthesis" in window)) return;
  const utterance = new SpeechSynthesisUtterance(`报时鸟提醒你，${text}`);
  utterance.lang = "zh-CN";
  utterance.rate = 0.95;
  speechSynthesis.speak(utterance);
}

function showNextPopup() {
  if (state.popupReminderId !== null || !state.popupQueue.length) return;
  const event = state.popupQueue.shift();
  state.popupReminderId = event.reminder_id;
  $("#popup-content").textContent = event.content;
  $("#reminder-popup").classList.remove("hidden");
  speak(event.content);
}

function showPopup(event) {
  state.popupQueue.push(event);
  showNextPopup();
}

function dismissPopup() {
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  $("#reminder-popup").classList.add("hidden");
  state.popupReminderId = null;
  showNextPopup();
}

async function pollEvents() {
  try {
    const data = await api(`/api/events?after=${state.lastEventId}`);
    for (const event of data.events) {
      state.lastEventId = Math.max(state.lastEventId, event.id);
      showPopup(event);
      await refreshReminders();
    }
  } catch (error) {
    $("#agent-status").textContent = "服务连接中断";
  }
}

function updateClock() {
  const now = new Date();
  $("#live-date").textContent = now.toLocaleDateString("zh-CN", {
    month: "long", day: "numeric", weekday: "long",
  });
  $("#live-time").textContent = now.toLocaleTimeString("zh-CN", {
    hour: "2-digit", minute: "2-digit",
  });
}

function bestSpeechAlternative(result) {
  let best = result && result[0];
  if (!result) return null;
  for (let index = 1; index < result.length; index += 1) {
    const candidate = result[index];
    if (
      candidate &&
      candidate.transcript &&
      (!best || !best.transcript || candidate.confidence > (best.confidence || 0))
    ) {
      best = candidate;
    }
  }
  return best;
}

function joinSpeechParts(parts) {
  return parts.filter(Boolean).join(" ").replace(/\s+/g, " ").trim();
}

function setVoiceListening(listening) {
  state.voiceListening = listening;
  $("#mic").classList.toggle("listening", listening);
  $("#mic").setAttribute("aria-pressed", String(listening));
}

function voiceErrorMessage(code) {
  const messages = {
    "not-allowed": "麦克风权限被拒绝，请在浏览器地址栏中允许麦克风。",
    "service-not-allowed": "浏览器禁止了语音识别服务，请检查隐私设置。",
    "audio-capture": "没有检测到可用麦克风，请检查设备连接。",
    network: "语音识别服务暂时联网失败，请稍后重试或使用文字输入。",
    "no-speech": "没有听到清晰语音，请靠近麦克风后重试。",
    "language-not-supported": "当前浏览器不支持中文语音识别。",
    aborted: "语音识别已停止。",
  };
  return messages[code] || "语音识别失败，已保留文字输入。";
}

function setupVoice() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    $("#voice-state").textContent =
      "当前浏览器不支持语音识别，请使用 Edge、Chrome 或文字输入。";
    return;
  }
  state.recognition = new SpeechRecognition();
  state.recognition.lang = "zh-CN";
  state.recognition.continuous = true;
  state.recognition.interimResults = true;
  state.recognition.maxAlternatives = 5;
  state.recognition.onstart = () => {
    state.voiceStarting = false;
    state.voiceError = false;
    setVoiceListening(true);
    $("#voice-state").textContent = "正在听，请自然说话；说完后再点一次麦克风结束。";
  };
  state.recognition.onend = () => {
    state.voiceStarting = false;
    setVoiceListening(false);
    if (state.voiceError) {
      state.voiceStopping = false;
      return;
    }
    const input = $("#chat-input");
    if (state.voiceHadSpeech && input.value.trim()) {
      $("#voice-state").textContent = "识别完成，请校对文字后点击发送。";
      input.focus();
    } else if (!state.voiceStopping) {
      $("#voice-state").textContent = "没有识别到内容，请重试或使用文字输入。";
    }
    state.voiceStopping = false;
  };
  state.recognition.onerror = (event) => {
    state.voiceStarting = false;
    state.voiceError = true;
    setVoiceListening(false);
    $("#voice-state").textContent = voiceErrorMessage(event.error);
    $("#chat-input").focus();
  };
  state.recognition.onresult = (event) => {
    const finalParts = [];
    const interimParts = [];
    for (let index = 0; index < event.results.length; index += 1) {
      const result = event.results[index];
      const alternative = bestSpeechAlternative(result);
      if (!alternative || !alternative.transcript) continue;
      if (result.isFinal) {
        finalParts.push(alternative.transcript);
      } else {
        interimParts.push(alternative.transcript);
      }
    }
    const finalText = joinSpeechParts(finalParts);
    const interimText = joinSpeechParts(interimParts);
    const recognized = joinSpeechParts([finalText, interimText]);
    state.voiceHadSpeech = Boolean(recognized);
    $("#chat-input").value = joinSpeechParts([state.voiceBaseText, recognized]);
    if (interimText) {
      $("#voice-state").textContent = "正在识别，当前内容已实时填入输入框…";
    } else if (finalText) {
      $("#voice-state").textContent = "识别完成，可以继续说，或再点麦克风结束。";
    }
  };
  state.recognition.onspeechend = () => {
    if (state.voiceListening) {
      $("#voice-state").textContent = "检测到停顿；可继续说，或再点麦克风结束。";
    }
  };
}

function openModal() {
  const now = new Date(Date.now() + 60 * 60 * 1000);
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000)
    .toISOString().slice(0, 16);
  $("#reminder-form").elements.remind_at.value = local;
  $("#conflict-hint").classList.add("hidden");
  $("#reminder-modal").classList.remove("hidden");
}

function conflictText(result) {
  return result.conflicts
    .map((item) => `${item.time} 与“${item.title}”冲突`)
    .join("；");
}

async function checkTimeConflict() {
  const value = $("#reminder-form").elements.remind_at.value.replace("T", " ");
  if (!value) return null;
  try {
    const result = await api("/api/conflicts", {
      method: "POST",
      body: JSON.stringify({remind_at: value}),
    });
    const hint = $("#conflict-hint");
    const suggestion = $("#apply-suggestion");
    if (!result.conflicts.length) {
      hint.classList.add("hidden");
      suggestion.classList.add("hidden");
    } else {
      hint.classList.remove("hidden");
      $("#conflict-text").textContent = conflictText(result);
      if (result.suggested_time) {
        suggestion.dataset.time = result.suggested_time;
        suggestion.textContent = `采用建议 ${result.suggested_time}`;
        suggestion.classList.remove("hidden");
      } else {
        suggestion.classList.add("hidden");
      }
    }
    return result;
  } catch (error) {
    return null;
  }
}

function openImportModal() {
  $("#import-modal").classList.remove("hidden");
  $("#import-text").focus();
}

function closeImportModal() {
  $("#import-modal").classList.add("hidden");
}

function renderImportPreview(data) {
  state.importItems = data.items || [];
  const preview = $("#import-preview");
  preview.replaceChildren();
  state.importItems.forEach((item, index) => {
    const row = document.createElement("label");
    row.className = "import-item";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = true;
    checkbox.dataset.index = String(index);
    const body = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.content;
    const detail = document.createElement("p");
    detail.textContent = `${item.remind_at} · ${typeLabel(item.repeat_type)}`;
    body.append(title, detail);
    if (item.conflict && item.conflict.conflicts.length) {
      const note = document.createElement("div");
      note.className = "conflict-note";
      note.textContent = conflictText(item.conflict);
      if (item.conflict.suggested_time) {
        note.textContent += `；建议 ${item.conflict.suggested_time}`;
      }
      body.appendChild(note);
    }
    row.append(checkbox, body);
    preview.appendChild(row);
  });
  if (!state.importItems.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "没有识别到包含明确时间的通知。";
    preview.appendChild(empty);
  }
  $("#commit-notice").disabled = state.importItems.length === 0;
}

function setupEvents() {
  $$(".nav").forEach((button) => {
    button.onclick = () => {
      $$(".nav").forEach((item) => item.classList.remove("active"));
      $$(".view").forEach((item) => item.classList.remove("active"));
      button.classList.add("active");
      $(`#view-${button.dataset.view}`).classList.add("active");
      if (button.dataset.view === "home") {
        loadCoachPlan().catch(showError);
      }
    };
  });
  $$("[data-prompt]").forEach((button) => {
    button.onclick = () => sendMessage(button.dataset.prompt);
  });
  $("#chat-form").onsubmit = (event) => {
    event.preventDefault();
    const input = $("#chat-input");
    const message = input.value;
    if (state.chatPending) {
      showToast("上一条消息仍在处理中，请稍候", "warning");
      return;
    }
    input.value = "";
    sendMessage(message);
  };
  $("#mic").onclick = () => {
    if (!state.recognition) {
      $("#voice-state").textContent =
        "当前浏览器不支持语音识别，请使用 Edge、Chrome 或文字输入。";
      return;
    }
    if (state.voiceListening) {
      state.voiceStopping = true;
      $("#voice-state").textContent = "正在结束识别…";
      try {
        state.recognition.stop();
      } catch (error) {
        state.recognition.abort();
      }
      return;
    }
    if (state.voiceStarting) {
      $("#voice-state").textContent = "正在启动麦克风，请稍候…";
      return;
    }
    state.voiceBaseText = $("#chat-input").value.trim();
    state.voiceHadSpeech = false;
    state.voiceError = false;
    state.voiceStopping = false;
    state.voiceStarting = true;
    try {
      state.recognition.start();
    } catch (error) {
      state.voiceStarting = false;
      $("#voice-state").textContent =
        error.name === "InvalidStateError"
          ? "语音识别已在运行，请稍后重试。"
          : "无法启动语音识别，请检查浏览器麦克风权限。";
    }
  };
  $("#demo-reminder").onclick = async () => {
    try {
      await api("/api/demo", {method: "POST", body: "{}"});
      showToast("主动提醒将在几秒内弹出");
      await refreshReminders();
    } catch (error) {
      showError(error);
    }
  };
  $("#open-modal").onclick = openModal;
  $("#open-import").onclick = openImportModal;
  $("#close-import").onclick = closeImportModal;
  $("#close-modal").onclick = () => $("#reminder-modal").classList.add("hidden");
  $("#repeat-type").onchange = (event) => {
    $("#interval-field").classList.toggle("hidden", event.target.value !== "interval");
  };
  $("#reminder-form").elements.remind_at.addEventListener(
    "change",
    checkTimeConflict,
  );
  $("#apply-suggestion").onclick = () => {
    const time = $("#apply-suggestion").dataset.time;
    if (time) {
      $("#reminder-form").elements.remind_at.value = time.replace(" ", "T");
      checkTimeConflict();
    }
  };
  $("#reminder-form").onsubmit = async (event) => {
    event.preventDefault();
    const form = event.target;
    const data = Object.fromEntries(new FormData(form).entries());
    data.remind_at = data.remind_at.replace("T", " ");
    data.repeat_interval = Number(data.repeat_interval || 0);
    try {
      const result = await runFormBusy(form, "保存中…", async () => {
        const conflict = await checkTimeConflict();
        if (
          conflict &&
          conflict.conflicts.length &&
          !window.confirm(`${conflictText(conflict)}。仍然保存吗？`)
        ) {
          return null;
        }
        const saved = await api("/api/reminders", {
          method: "POST",
          body: JSON.stringify(data),
        });
        $("#reminder-modal").classList.add("hidden");
        form.reset();
        await refreshReminders();
        return saved;
      });
      if (!result) return;
      showToast(
        result.conflict && result.conflict.conflicts.length
          ? "提醒已保存，但存在时间冲突"
          : "提醒已保存",
      );
    } catch (error) {
      showError(error);
    }
  };
  $("#popup-done").onclick = () => updateReminder(state.popupReminderId, "done");
  $("#popup-snooze").onclick = () => updateReminder(state.popupReminderId, "snooze");
  $("#popup-close").onclick = () => dismissPopup();
  $("#coach-apply").onclick = () => applyCoachPlan().catch(showError);
  $("#parse-notice").onclick = async () => {
    const text = $("#import-text").value.trim();
    if (!text) {
      showToast("先粘贴一段通知");
      return;
    }
    try {
      const result = await api("/api/import/parse", {
        method: "POST",
        body: JSON.stringify({text}),
      });
      renderImportPreview(result);
      showToast(`识别到 ${result.items.length} 条提醒`);
    } catch (error) {
      showError(error);
    }
  };
  $("#commit-notice").onclick = async () => {
    const selected = Array.from(
      $$("#import-preview input[type=checkbox]:checked"),
    ).map((item) => state.importItems[Number(item.dataset.index)]);
    if (!selected.length) {
      showToast("至少选择一条提醒");
      return;
    }
    try {
      const result = await api("/api/import/commit", {
        method: "POST",
        body: JSON.stringify({items: selected}),
      });
      closeImportModal();
      await refreshReminders();
      showToast(`已加入 ${result.created.length} 条提醒`);
    } catch (error) {
      showError(error);
    }
  };
  $("#clear-conversation").onclick = async () => {
    const confirmed = await confirmDelete({
      title: "清空对话记录",
      message: "删除当前保存的全部对话历史？",
      detail: "长期记忆和提醒不会被删除，只清空最近对话上下文。",
    });
    if (!confirmed) return;
    try {
      await api("/api/conversation", {method: "DELETE"});
      $("#chat-log").replaceChildren();
      addMessage("bot", "对话记录已清空。接下来的提问会从新的上下文开始。");
      showToast("对话记录已清空");
    } catch (error) {
      showError(error);
    }
  };
  $$("#reminder-filter button").forEach((button) => {
    button.onclick = () => {
      state.reminderFilter = button.dataset.status;
      $$("#reminder-filter button").forEach((item) =>
        item.classList.toggle("active", item === button)
      );
      renderSchedule();
    };
  });
}

async function init() {
  setupEvents();
  setupVoice();
  updateClock();
  setInterval(updateClock, 30000);
  await loadStatus();
  await loadConversation();
  await refreshReminders();
  await loadCoachPlan();
  setInterval(pollEvents, 1000);
}

init().catch((error) => showToast(`启动失败：${error.message}`, "error"));
