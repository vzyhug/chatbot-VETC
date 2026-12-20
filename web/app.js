/* Trang chủ + widget chatbot tư vấn tuyển sinh HCT */
(() => {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const el = (tag, cls, html) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html !== undefined) n.innerHTML = html;
    return n;
  };
  const BOT = '<svg aria-hidden="true"><use href="#bot"/></svg>';

  const askProgram = (name) => `Giới thiệu ngành ${name}: chương trình học, chỉ tiêu 2027 và cơ hội việc làm`;

  // Danh sách 22 ngành trên banner, đúng thứ tự số hồ sơ (01..22)
  const ORDER = [
    "Công nghệ kỹ thuật ô tô", "Công nghệ kỹ thuật cơ khí", "Công nghệ kỹ thuật điện, điện tử", "Điện công nghiệp",
    "Kỹ thuật máy lạnh và điều hòa không khí", "Kỹ thuật chế biến món ăn", "May thời trang", "Công nghệ may",
    "Thiết kế thời trang", "Chăm sóc sắc đẹp", "Công nghệ thông tin", "Trí tuệ nhân tạo (AI)", "Thiết kế đồ họa",
    "Truyền thông đa phương tiện", "Quản trị kinh doanh", "Marketing (Digital Marketing)", "Kế toán",
    "Quản trị nhà hàng và dịch vụ ăn uống", "Ngôn ngữ Trung Quốc", "Ngôn ngữ Anh", "Ngôn ngữ Hàn Quốc", "Ngôn ngữ Nhật",
  ];
  function renderBannerList() {
    const box = $("#bannerList");
    if (!box) return;
    ORDER.forEach((n, i) => {
      const li = el("li");
      const b = el("button", "", `<span>${i + 1}.</span>`);
      b.appendChild(document.createTextNode(n));
      b.dataset.ask = askProgram(n);
      li.appendChild(b);
      box.appendChild(li);
    });
  }

  // ---------------- Màn chào trong chat ----------------
  const TOPICS = [
    ["🎓", "Danh sách ngành", "Trường đào tạo những ngành nào", "Trường có những ngành cao đẳng chính quy nào?"],
    ["🎯", "Chỉ tiêu, mã ngành", "Số lượng tuyển của từng ngành", "Chỉ tiêu và mã ngành tuyển sinh năm 2027 của các ngành?"],
    ["📝", "Hồ sơ xét tuyển", "Điều kiện và giấy tờ cần nộp", "Điều kiện và hồ sơ xét tuyển cao đẳng chính quy 2027 gồm những gì?"],
    ["💼", "Việc làm sau tốt nghiệp", "Ra trường làm được gì", "Sinh viên tốt nghiệp các ngành của trường có thể làm những công việc gì?"],
  ];

  function renderWelcome() {
    const topics = $("#topics");
    TOPICS.forEach(([icon, title, sub, q]) => {
      const b = el("button", "", `<i aria-hidden="true">${icon}</i><b>${title}</b><span>${sub}</span>`);
      b.addEventListener("click", () => send(q));
      topics.appendChild(b);
    });
    const pick = $("#pick");
    ORDER.forEach((n) => {
      const b = el("button");
      b.textContent = n;
      b.addEventListener("click", () => send(askProgram(n)));
      pick.appendChild(b);
    });
  }

  // ---------------- Markdown tối giản (escape HTML trước) ----------------
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  function inline(s) {
    return s
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>")
      .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
      .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
  }

  function markdown(src) {
    const lines = esc(src).split(/\r?\n/);
    const out = [];
    let list = null, para = [], table = [];
    const flushPara = () => { if (para.length) { out.push(`<p>${inline(para.join("<br>"))}</p>`); para = []; } };
    const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
    const flushTable = () => {
      if (!table.length) return;
      const rows = table.filter((r) => !/^\|?\s*:?-{2,}/.test(r));
      const cells = (r) => r.replace(/^\||\|$/g, "").split("|").map((c) => inline(c.trim()));
      out.push("<table>" + rows.map((r, i) => {
        const t = i === 0 ? "th" : "td";
        return "<tr>" + cells(r).map((c) => `<${t}>${c}</${t}>`).join("") + "</tr>";
      }).join("") + "</table>");
      table = [];
    };
    for (const raw of lines) {
      const line = raw.trim();
      let m;
      if (line.startsWith("|")) { flushPara(); closeList(); table.push(line); continue; }
      flushTable();
      if (!line) { flushPara(); closeList(); continue; }
      if ((m = line.match(/^#{1,4}\s+(.*)/))) { flushPara(); closeList(); out.push(`<h4>${inline(m[1])}</h4>`); continue; }
      if ((m = line.match(/^[-*•+]\s+(.*)/)) || (m = line.match(/^(\d+)[.)]\s+(.*)/))) {
        const ordered = m.length === 3;
        const kind = ordered ? "ol" : "ul";
        flushPara();
        if (list !== kind) { closeList(); out.push(`<${kind}>`); list = kind; }
        out.push(`<li>${inline(ordered ? m[2] : m[1])}</li>`);
        continue;
      }
      closeList();
      para.push(line);
    }
    flushTable(); flushPara(); closeList();
    return out.join("");
  }

  // ---------------- Trạng thái hội thoại ----------------
  const STORE_KEY = "hct-chat-v2";
  const chat = $("#chat");
  const scroller = $("#chatScroll");
  const thread = $("#thread");
  const input = $("#chatInput");
  const sendBtn = $("#chatSend");

  const newState = () => ({
    sessionId: (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random()).replace(/[-.]/g, "").slice(0, 32),
    messages: [],
    lastProgramNos: [],
  });
  const load = () => { try { return JSON.parse(sessionStorage.getItem(STORE_KEY)) || newState(); } catch { return newState(); } };
  const save = () => sessionStorage.setItem(STORE_KEY, JSON.stringify(state));

  let state = load();
  let busy = false;

  const scrollDown = () => { scroller.scrollTop = scroller.scrollHeight; };
  const syncWelcome = () => chat.classList.toggle("has-thread", state.messages.length > 0);

  function addQuestion(text) {
    const q = el("div", "q");
    q.textContent = text;
    thread.appendChild(q);
  }

  function addAnswer(content) {
    const wrap = el("div", "a", `<span class="a__bot">${BOT}</span>`);
    const card = el("div", "a__card");
    const text = el("div", "a__text");
    if (content === null) text.innerHTML = '<span class="thinking"><i></i><i></i><i></i> Đang tra cứu hồ sơ tuyển sinh</span>';
    else text.innerHTML = markdown(content);
    const meta = el("div", "a__meta");
    card.append(text, meta);
    wrap.appendChild(card);
    thread.appendChild(wrap);
    return { text, meta };
  }

  function renderMeta(meta, msg) {
    meta.innerHTML = "";
    const seen = new Set();
    const srcs = (msg.sources || []).filter((s) => {
      const k = `${s.program_name}|${s.section_title}`;
      return seen.has(k) ? false : (seen.add(k), true);
    });
    if (srcs.length) {
      const box = el("div", "srcs", "<span>Nguồn:</span>");
      srcs.slice(0, 4).forEach((s) => {
        box.appendChild(el("span", "src", `<b>${esc(s.program_name || "Thông tin chung")}</b>, ${esc(s.section_title || "")}`));
      });
      meta.appendChild(box);
    }
    if (msg.turnId) {
      const rate = el("div", "rate" + (msg.rating ? " done" : ""));
      const label = el("span");
      label.textContent = msg.rating ? "Đã ghi nhận góp ý, cảm ơn bạn." : "Câu trả lời này có đúng ý bạn không?";
      rate.appendChild(label);
      [["helpful", "Có"], ["not_helpful", "Chưa"], ["incorrect", "Thông tin sai"]].forEach(([rating, txt]) => {
        const b = el("button");
        b.type = "button";
        b.textContent = txt;
        b.addEventListener("click", () => {
          msg.rating = rating;
          save();
          rate.classList.add("done");
          label.textContent = "Đã ghi nhận góp ý, cảm ơn bạn.";
          fetch("/api/feedback", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ turn_id: msg.turnId, rating }),
          }).catch(() => {});
        });
        rate.appendChild(b);
      });
      meta.appendChild(rate);
    }
  }

  function renderThread() {
    thread.innerHTML = "";
    state.messages.forEach((m) => {
      if (m.role === "user") addQuestion(m.content);
      else renderMeta(addAnswer(m.content).meta, m);
    });
    syncWelcome();
    scrollDown();
  }

  async function send(text) {
    text = (text || "").trim();
    if (!text || busy) return;
    openChat();
    busy = true;
    sendBtn.disabled = true;

    const history = state.messages.map(({ role, content }) => ({ role, content }));
    state.messages.push({ role: "user", content: text });
    save();
    syncWelcome();
    addQuestion(text);
    input.value = "";
    autoGrow();

    const view = addAnswer(null);
    scrollDown();
    const msg = { role: "assistant", content: "" };

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: state.sessionId, message: text, history, last_program_nos: state.lastProgramNos }),
      });
      if (res.status === 429) {
        msg.content = "Bạn hỏi hơi nhanh. Đợi khoảng 1 phút rồi hỏi tiếp nhé.";
        throw new Error("rate limited");
      }
      if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      view.text.classList.add("streaming");
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let nl;
        while ((nl = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, nl).trim();
          buf = buf.slice(nl + 1);
          if (!line) continue;
          const evt = JSON.parse(line);
          if (evt.type === "token") {
            msg.content += evt.text;
            view.text.innerHTML = markdown(msg.content);
            scrollDown();
          } else if (evt.type === "done") {
            msg.turnId = evt.turn_id;
            msg.sources = evt.sources;
            if (evt.program_nos && evt.program_nos.length) state.lastProgramNos = evt.program_nos;
          }
        }
      }
      if (!msg.content) throw new Error("empty answer");
    } catch (err) {
      console.error(err);
      if (!msg.content) {
        msg.content = "Không kết nối được tới máy chủ tư vấn. Kiểm tra server đang chạy rồi gửi lại câu hỏi, hoặc gọi hotline **0903 373 447**.";
      }
      view.text.innerHTML = markdown(msg.content);
    }
    view.text.classList.remove("streaming");

    state.messages.push(msg);
    save();
    renderMeta(view.meta, msg);
    scrollDown();
    busy = false;
    sendBtn.disabled = false;
    input.focus();
  }

  // ---------------- Mở / đóng ----------------
  const launcher = $("#launcher");
  function openChat() {
    if (document.body.classList.contains("chat-open")) return;
    document.body.classList.add("chat-open");
    chat.setAttribute("aria-hidden", "false");
    launcher.setAttribute("aria-expanded", "true");
    setTimeout(() => { input.focus(); if (state.messages.length) scrollDown(); else scroller.scrollTop = 0; }, 200);
  }
  function closeChat() {
    document.body.classList.remove("chat-open");
    chat.setAttribute("aria-hidden", "true");
    launcher.setAttribute("aria-expanded", "false");
  }
  function autoGrow() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 132) + "px";
  }

  launcher.addEventListener("click", () => (document.body.classList.contains("chat-open") ? closeChat() : openChat()));
  $("#chatClose").addEventListener("click", closeChat);
  $("#chatExpand").addEventListener("click", () => chat.classList.toggle("is-wide"));
  $("#chatReset").addEventListener("click", () => {
    if (busy) return;
    state = newState();
    save();
    renderThread();
    input.focus();
  });
  $("#chatForm").addEventListener("submit", (e) => { e.preventDefault(); send(input.value); });
  input.addEventListener("input", autoGrow);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(input.value); }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeChat(); });

  // Menu mobile
  $("#navToggle").addEventListener("click", (e) => {
    const open = document.body.classList.toggle("nav-open");
    e.currentTarget.setAttribute("aria-expanded", String(open));
  });

  // Mọi phần tử có data-ask -> mở chat và hỏi luôn
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-ask]");
    if (!t) return;
    e.preventDefault();
    document.body.classList.remove("nav-open");
    send(t.dataset.ask);
  });

  renderBannerList();
  renderWelcome();
  renderThread();
})();
