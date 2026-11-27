const API_URL = "https://" + "nail-studio-wgs1.onrender.com";

const SERVICES = [
  { id: 1, name: "Маникюр с покрытием гель-лак", price: 55, duration: "1 ч 30 мин", desc: "Комбинированный маникюр, выравнивание базой, однотонное покрытие" },
  { id: 2, name: "Наращивание ногтей", price: 80, duration: "2 ч 30 мин", desc: "Моделирование на верхние или нижние формы, любая длина и форма" },
  { id: 3, name: "Педикюр с покрытием", price: 65, duration: "1 ч 30 мин", desc: "Обработка стопы и пальчиков, стойкое покрытие гель-лаком" },
  { id: 4, name: "Комби-маникюр без покрытия", price: 35, duration: "1 ч", desc: "Бережная обработка кутикулы и придание формы ногтям" },
  { id: 5, name: "Снятие + укрепление + уход", price: 45, duration: "1 ч 15 мин", desc: "Снятие старого материала, укрепление гелем, масло для кутикулы" }
];

const PORTFOLIO = [
  "https://unsplash.com",
  "https://unsplash.com",
  "https://unsplash.com",
  "https://unsplash.com"
];

let activeTab = "services";
let selService = null;
let selDate = "";
let selTime = "";

function el(tag, cls, txt) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (txt !== undefined) e.textContent = txt;
  return e;
}

function getNext7Days() {
  const days = ["Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"];
  const res = [];
  for (let i = 0; i < 7; i++) {
    const d = new Date();
    d.setDate(d.getDate() + i);
    const dd = String(d.getDate()).padStart(2, "0");
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const label = i === 0 ? "Сегодня" : i === 1 ? "Завтра" : days[d.getDay()];
    res.push({ str: dd + "." + mm, label: label });
  }
  return res;
}

function render() {
  const box = document.getElementById("mainContent");
  box.innerHTML = "";
  document.getElementById("tabServices").classList.toggle("act", activeTab === "services");
  document.getElementById("tabPortfolio").classList.toggle("act", activeTab === "portfolio");

  if (activeTab === "services") {
    SERVICES.forEach(s => {
      const card = el("div", "card");
      const info = el("div");
      const title = el("div", "", s.name);
      title.style.cssText = "font-weight:700;font-size:14px;margin-bottom:4px";
      const desc = el("div", "", s.desc);
      desc.style.cssText = "font-size:12px;color:var(--hint);margin-bottom:6px;line-height:1.35";
      const meta = el("div", "", "⏱ " + s.duration + "  •  " + s.price + " BYN");
      meta.style.cssText = "font-size:13px;font-weight:700;color:var(--btn)";
      info.appendChild(title); info.appendChild(desc); info.appendChild(meta);

      const btn = el("button", "book-btn", "Выбрать");
      btn.onclick = () => openBooking(s);
      card.appendChild(info); card.appendChild(btn);
      box.appendChild(card);
    });
  } else {
    const grid = el("div", "pgrid");
    PORTFOLIO.forEach(url => {
      const img = document.createElement("img");
      img.src = url;
      img.loading = "lazy";
      grid.appendChild(img);
    });
    box.appendChild(grid);
  }
}

function openBooking(service) {
  selService = service;
  selTime = "";
  const dates = getNext7Days();
  selDate = dates[0].str;

  document.getElementById("mt").textContent = service.name;
  const mb = document.getElementById("mb");
  mb.innerHTML = "";

  const sub = el("div", "", "Стоимость: " + service.price + " BYN • Длительность: " + service.duration);
  sub.style.cssText = "font-size:13px;color:var(--hint);margin-bottom:10px";
  mb.appendChild(sub);

  mb.appendChild(el("b", "", "1. Выберите дату:"));
  const dRow = el("div", "dates");
  const sBox = el("div", "slots");

  function loadSlots(dateStr) {
    sBox.innerHTML = "<div style='grid-column:1/-1;font-size:13px;color:var(--hint)'>Загрузка свободного времени...</div>";
    fetch(API_URL + "/api/slots?date=" + encodeURIComponent(dateStr))
      .then(r => r.json())
      .then(data => {
        sBox.innerHTML = "";
        if (!data.free_slots || data.free_slots.length === 0) {
          sBox.innerHTML = "<div style='grid-column:1/-1;font-size:13px;color:var(--hint)'>На эту дату свободных окошек нет</div>";
          return;
        }
        data.free_slots.forEach(t => {
          const pill = el("div", "slot" + (selTime === t ? " act" : ""), t);
          pill.onclick = () => {
            selTime = t;
            Array.from(sBox.children).forEach(c => c.classList.remove("act"));
            pill.classList.add("act");
          };
          sBox.appendChild(pill);
        });
      })
      .catch(() => {
        sBox.innerHTML = "<div style='grid-column:1/-1;font-size:13px;color:var(--hint)'>Сервер просыпается, нажмите на дату ещё раз через 5 сек</div>";
      });
  }

  dates.forEach((d, idx) => {
    const pill = el("div", "d-pill" + (idx === 0 ? " act" : ""));
    pill.innerHTML = "<div>" + d.label + "</div><b>" + d.str + "</b>";
    pill.onclick = () => {
      selDate = d.str;
      selTime = "";
      Array.from(dRow.children).forEach(c => c.classList.remove("act"));
      pill.classList.add("act");
      loadSlots(d.str);
    };
    dRow.appendChild(pill);
  });

  mb.appendChild(dRow);
  mb.appendChild(el("b", "", "2. Выберите свободное время:"));
  mb.appendChild(sBox);

  const comm = document.createElement("input");
  comm.className = "inp";
  comm.placeholder = "Пожелания (например: френч, ремонт 1 ногтя)...";
  mb.appendChild(comm);

  const confirmBtn = el("button", "book-btn", "💅 Подтвердить запись");
  confirmBtn.style.cssText = "width:100%;padding:12px;font-size:14px";
  confirmBtn.onclick = () => {
    if (!selTime) {
      alert("Пожалуйста, выберите свободное время!");
      return;
    }
    if (!window.Telegram || !window.Telegram.WebApp || !window.Telegram.WebApp.initData) {
      alert("Откройте приложение внутри Telegram");
      return;
    }
    confirmBtn.disabled = true;
    confirmBtn.textContent = "Отправляем заявку...";

    fetch(API_URL + "/api/book", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        initData: window.Telegram.WebApp.initData,
        serviceId: selService.id,
        date: selDate,
        time: selTime,
        comment: comm.value
      })
    })
      .then(r => r.json())
      .then(res => {
        if (res.ok) {
          window.Telegram.WebApp.close();
        } else {
          alert(res.error || "Ошибка записи, попробуйте другое время.");
          confirmBtn.disabled = false;
          confirmBtn.textContent = "💅 Подтвердить запись";
          loadSlots(selDate);
        }
      })
      .catch(() => {
        alert("Сервер запускается, подождите 10 секунд и нажмите снова.");
        confirmBtn.disabled = false;
        confirmBtn.textContent = "💅 Подтвердить запись";
      });
  };
  mb.appendChild(confirmBtn);

  document.getElementById("modalOverlay").classList.add("open");
  loadSlots(selDate);
}

function openInfo(type) {
  const mt = document.getElementById("mt");
  const mb = document.getElementById("mb");
  mb.innerHTML = "";
  if (type === "geo") {
    mt.textContent = "📍 Адрес студии «Nail Art»";
    const wrap = el("div", "mf");
    const ifr = document.createElement("iframe");
    ifr.width = "100%"; ifr.height = "100%"; ifr.frameBorder = "0";
    ifr.src = "https://" + "www.openstreetmap.org/export/embed.html?bbox=26.008%2C53.128%2C26.022%2C53.136&layer=mapnik&marker=53.1322%2C26.0151";
    wrap.appendChild(ifr); mb.appendChild(wrap);
    const p = el("p", "", "г. Барановичи, ул. Советская, 75, 2 этаж, каб. 12\n🕒 Работаем ежедневно с 09:00 до 21:00");
    p.style.cssText = "font-size:13px;color:var(--hint);line-height:1.45;white-space:pre-line";
    mb.appendChild(p);
  } else {
    mt.textContent = "💬 Связь с мастером";
    const p = el("p", "", "Если хотите уточнить сложный дизайн или подобрать время индивидуально — напишите мастеру Алине в Telegram: @alina_nails_demo");
    p.style.cssText = "font-size:14px;color:var(--hint);line-height:1.45";
    mb.appendChild(p);
  }
  document.getElementById("modalOverlay").classList.add("open");
}

document.getElementById("tabServices").onclick = () => { activeTab = "services"; render(); };
document.getElementById("tabPortfolio").onclick = () => { activeTab = "portfolio"; render(); };
document.getElementById("btnGeo").onclick = () => openInfo("geo");
document.getElementById("btnWrite").onclick = () => openInfo("write");
document.getElementById("btnClose").onclick = () => document.getElementById("modalOverlay").classList.remove("open");
document.getElementById("modalOverlay").onclick = (e) => { if (e.target.id === "modalOverlay") document.getElementById("modalOverlay").classList.remove("open"); };

if (window.Telegram && window.Telegram.WebApp) {
  window.Telegram.WebApp.ready();
  window.Telegram.WebApp.expand();
}
render();

