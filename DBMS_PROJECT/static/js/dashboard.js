// ── STATE ──────────────────────────────────────────────────────
let sortCol = "id", sortOrder = "asc";
let editId = null;
let charts = {};
let debounce;
const TITLES = {overview:"Overview",inventory:"Inventory",analytics:"Analytics",
                sales:"Sales Records",bookings:"Bookings",users:"Users",addcar:"Add Vehicle"};
const FLAGS = {Italy:'🇮🇹',France:'🇫🇷',Germany:'🇩🇪',UK:'🇬🇧',Sweden:'🇸🇪',Croatia:'🇭🇷',USA:'🇺🇸'};

// ── INIT ───────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  // Tab nav
  document.querySelectorAll(".nav-item[data-tab]").forEach(el => {
    el.addEventListener("click", e => {
      e.preventDefault();
      switchTab(el.dataset.tab, el);
    });
  });

  // Sort headers
  document.querySelectorAll("th[data-col]").forEach(th => {
    th.addEventListener("click", () => {
      const col = th.dataset.col;
      sortOrder = sortCol === col ? (sortOrder === "asc" ? "desc" : "asc") : "asc";
      sortCol = col;
      document.querySelectorAll("th").forEach(t => t.classList.remove("sort-asc","sort-desc"));
      th.classList.add(`sort-${sortOrder}`);
      loadInventory();
    });
  });

  // Filters
  ["inv-search","inv-make","inv-status","inv-cat"].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener("input", () => { clearTimeout(debounce); debounce = setTimeout(loadInventory, 280); });
    el.addEventListener("change", loadInventory);
  });

  document.getElementById("f-date").value = new Date().toISOString().slice(0,10);
  loadMakes(); loadCategories(); loadOverview(); loadAlerts();
});

function switchTab(tab, el) {
  document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));
  if (el) el.classList.add("active");
  document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
  document.getElementById(`tab-${tab}`).classList.add("active");
  document.getElementById("topbar-title").textContent = TITLES[tab] || tab;
  document.getElementById("alerts-panel").classList.remove("open");
  if (tab==="overview")   loadOverview();
  if (tab==="inventory")  loadInventory();
  if (tab==="analytics")  loadAnalytics();
  if (tab==="sales")      loadSales();
  if (tab==="bookings")   loadBookings();
  if (tab==="users")      loadUsers();
}

// ── API ────────────────────────────────────────────────────────
async function api(url, opts={}) {
  const r = await fetch(url, {headers:{"Content-Type":"application/json"}, ...opts});
  return r.json();
}

// ── OVERVIEW ──────────────────────────────────────────────────
async function loadOverview() {
  const s = await api("/api/stats");
  document.getElementById("kv-total").textContent = s.total;
  document.getElementById("kv-avail").textContent = s.available;
  document.getElementById("kv-rev").textContent   = "$" + fmtM(s.revenue);
  document.getElementById("kv-book").textContent  = s.pending_bookings;

  // Recent sales table
  const tbody = document.querySelector("#recent-sales-table tbody");
  tbody.innerHTML = s.recent_sales.length ? s.recent_sales.map(r => `
    <tr>
      <td class="mono" style="color:var(--gold)">${r.invoice_no}</td>
      <td><strong>${r.car_name}</strong></td>
      <td>${r.buyer_name}</td>
      <td class="td-price">$${Number(r.sale_price).toLocaleString()}</td>
      <td class="mono">${r.sale_date}</td>
      <td>${r.sales_rep}</td>
    </tr>`).join("") : `<tr><td colspan="6" class="tbl-empty">No sales yet.</td></tr>`;

  // Charts
  mkChart("ov-status-chart","doughnut",
    s.by_status.map(r=>r.status), s.by_status.map(r=>r.count),
    s.by_status.map(r=>statusColor(r.status)));
  mkChart("ov-cat-chart","bar",
    s.by_cat.map(r=>r.category), s.by_cat.map(r=>r.count),
    s.by_cat.map((_,i)=>goldShade(i)));
}

function fmtM(n) {
  if (n >= 1e6) return (n/1e6).toFixed(1)+"M";
  if (n >= 1e3) return (n/1e3).toFixed(0)+"K";
  return Number(n).toLocaleString();
}

// ── INVENTORY ─────────────────────────────────────────────────
async function loadInventory() {
  const p = new URLSearchParams({
    search: document.getElementById("inv-search")?.value || "",
    make:   document.getElementById("inv-make")?.value   || "",
    status: document.getElementById("inv-status")?.value || "",
    category: document.getElementById("inv-cat")?.value  || "",
    sort: sortCol, order: sortOrder
  });
  const cars = await api(`/api/cars?${p}`);
  const tbody = document.getElementById("inv-body");
  if (!cars.length) { tbody.innerHTML=`<tr><td colspan="12" class="tbl-empty">No vehicles found.</td></tr>`; return; }
  tbody.innerHTML = cars.map(c => `
    <tr>
      <td class="mono">${c.id}</td>
      <td class="td-make">${FLAGS[c.origin]||''} ${c.make}</td>
      <td>${c.model}</td>
      <td class="mono">${c.year}</td>
      <td>${c.origin}</td>
      <td class="mono">${c.horsepower} hp</td>
      <td class="mono">${c.acceleration}s</td>
      <td class="mono">${c.top_speed} mph</td>
      <td class="td-price">$${Number(c.price).toLocaleString()}</td>
      <td>${c.color}</td>
      <td><span class="badge badge-${c.status}">${c.status}</span></td>
      <td style="display:flex;gap:4px;padding:8px 16px">
        <button class="btn btn-sm btn-view" onclick="viewCar(${c.id})">View</button>
        ${USER_ROLE!=='customer'?`<button class="btn btn-sm btn-edit" onclick="editCar(${c.id})">Edit</button>`:''}
        ${USER_ROLE==='admin'?`<button class="btn btn-sm btn-danger" onclick="delCar(${c.id})">Del</button>`:''}
      </td>
    </tr>`).join("");
}

async function loadMakes() {
  const makes = await api("/api/makes");
  const sel = document.getElementById("inv-make");
  if (!sel) return;
  makes.forEach(m => { const o=document.createElement("option");o.value=o.textContent=m;sel.appendChild(o); });
}
async function loadCategories() {
  const cats = await api("/api/categories");
  const sel = document.getElementById("inv-cat");
  if (!sel) return;
  cats.forEach(c => { const o=document.createElement("option");o.value=o.textContent=c;sel.appendChild(o); });
}

// ── VIEW CAR MODAL ────────────────────────────────────────────
async function viewCar(id) {
  const c = await api(`/api/cars/${id}`);
  document.getElementById("modal-head").textContent  = `${c.make} ${c.model}`;
  document.getElementById("modal-body").innerHTML = `
    <div class="modal-sub">${c.year} · ${c.category} · ${c.origin} ${FLAGS[c.origin]||''}</div>
    <div class="modal-fields">
      ${mf("Price","$"+Number(c.price).toLocaleString())}
      ${mf("Horsepower",c.horsepower+" hp")}
      ${mf("Torque",c.torque+" lb-ft")}
      ${mf("0–60 mph",c.acceleration+" sec")}
      ${mf("Top Speed",c.top_speed+" mph")}
      ${mf("Engine",c.engine_size+"L")}
      ${mf("Color",c.color)}
      ${mf("Mileage",c.mileage+" mi")}
      ${mf("Status",`<span class="badge badge-${c.status}">${c.status}</span>`)}
      ${mf("Added",c.added_date)}
    </div>`;
  document.getElementById("modal-foot").innerHTML =
    USER_ROLE!=='employee' ?
    `<div style="margin-top:20px;display:flex;gap:10px">
      <button class="btn btn-edit" onclick="editCar(${c.id});closeModal()">Edit Vehicle</button>
      ${USER_ROLE==='admin'?`<button class="btn btn-danger" onclick="delCar(${c.id});closeModal()">Delete</button>`:''}
    </div>` : '';
  document.getElementById("modal").classList.add("open");
}
function mf(l,v){ return `<div class="mf"><span class="mf-label">${l}</span><span class="mf-val">${v}</span></div>`; }

function closeModal(e) {
  if (!e || e.target===document.getElementById("modal")) document.getElementById("modal").classList.remove("open");
}

// ── EDIT CAR ──────────────────────────────────────────────────
async function editCar(id) {
  const c = await api(`/api/cars/${id}`);
  editId = id;
  document.getElementById("f-make").value    = c.make;
  document.getElementById("f-model").value   = c.model;
  document.getElementById("f-year").value    = c.year;
  document.getElementById("f-engine").value  = c.engine_size;
  document.getElementById("f-hp").value      = c.horsepower;
  document.getElementById("f-torque").value  = c.torque;
  document.getElementById("f-acc").value     = c.acceleration;
  document.getElementById("f-ts").value      = c.top_speed;
  document.getElementById("f-price").value   = c.price;
  document.getElementById("f-cat").value     = c.category;
  document.getElementById("f-origin").value  = c.origin;
  document.getElementById("f-color").value   = c.color;
  document.getElementById("f-mileage").value = c.mileage;
  document.getElementById("f-status").value  = c.status;
  document.getElementById("f-date").value    = c.added_date;
  switchTab("addcar", document.querySelector('[data-tab="addcar"]'));
}

async function delCar(id) {
  if (!confirm("Permanently remove this vehicle?")) return;
  await api(`/api/cars/${id}`, {method:"DELETE"});
  loadInventory(); loadOverview();
}

// ── SUBMIT FORM ───────────────────────────────────────────────
async function submitCar() {
  const d = {
    make: document.getElementById("f-make").value.trim(),
    model: document.getElementById("f-model").value.trim(),
    year: +document.getElementById("f-year").value,
    engine_size: document.getElementById("f-engine").value.trim(),
    horsepower: +document.getElementById("f-hp").value,
    torque: +document.getElementById("f-torque").value,
    acceleration: +document.getElementById("f-acc").value,
    top_speed: +document.getElementById("f-ts").value,
    price: +document.getElementById("f-price").value,
    category: document.getElementById("f-cat").value,
    origin: document.getElementById("f-origin").value.trim(),
    color: document.getElementById("f-color").value.trim(),
    mileage: +document.getElementById("f-mileage").value,
    status: document.getElementById("f-status").value,
    added_date: document.getElementById("f-date").value,
  };
  if (!d.make || !d.model) { showMsg("Make and Model are required.","err"); return; }

  if (editId) {
    await api(`/api/cars/${editId}`, {method:"PUT", body:JSON.stringify(d)});
    showMsg(`✓ ${d.make} ${d.model} updated.`, "ok"); editId=null;
  } else {
    await api("/api/cars", {method:"POST", body:JSON.stringify(d)});
    showMsg(`✓ ${d.make} ${d.model} added to inventory.`, "ok");
  }
  loadInventory(); loadOverview();
}

function resetForm() {
  editId=null;
  ["f-make","f-model","f-engine","f-hp","f-torque","f-acc","f-ts","f-price","f-origin","f-color"].forEach(id=>document.getElementById(id).value="");
  document.getElementById("f-year").value   ="2023";
  document.getElementById("f-mileage").value="0";
  document.getElementById("f-status").value ="Available";
  document.getElementById("f-date").value   = new Date().toISOString().slice(0,10);
}

function showMsg(msg, type) {
  const el=document.getElementById("form-msg");
  el.textContent=msg; el.className=`form-msg ${type}`;
  setTimeout(()=>el.className="form-msg",4000);
}

// ── ANALYTICS ────────────────────────────────────────────────
async function loadAnalytics() {
  const s = await api("/api/stats");
  mkChart("ch-make","bar",  s.by_make.map(r=>r.make),   s.by_make.map(r=>r.count),   s.by_make.map((_,i)=>goldShade(i)));
  mkChart("ch-price","bar", s.price_range.map(r=>r.range),s.price_range.map(r=>r.count),s.price_range.map((_,i)=>goldShade(i)));
  mkChart("ch-hp","horizontalBar", s.top_hp.map(r=>r.name), s.top_hp.map(r=>r.horsepower), s.top_hp.map((_,i)=>goldShade(i)));
  mkChart("ch-status","doughnut", s.by_status.map(r=>r.status), s.by_status.map(r=>r.count), s.by_status.map(r=>statusColor(r.status)));
  mkChart("ch-cat","bar", s.by_cat.map(r=>r.category), s.by_cat.map(r=>r.count), s.by_cat.map((_,i)=>goldShade(i)));
}

// ── SALES ─────────────────────────────────────────────────────
async function loadSales() {
  const sales = await api("/api/sales");
  const tbody = document.getElementById("sales-body");
  tbody.innerHTML = sales.length ? sales.map(s => `
    <tr>
      <td class="mono" style="color:var(--gold)">${s.invoice_no}</td>
      <td><strong>${s.car_name}</strong></td>
      <td class="mono">${s.year}</td>
      <td>${s.buyer_name}</td>
      <td class="td-price">$${Number(s.sale_price).toLocaleString()}</td>
      <td class="mono">${s.sale_date}</td>
      <td>${s.sales_rep}</td>
      <td><button class="btn btn-sm btn-view" onclick="openInvoice(${s.id})">Invoice</button></td>
    </tr>`).join("") : `<tr><td colspan="8" class="tbl-empty">No sales records.</td></tr>`;
}

async function openInvoice(id) {
  const s = await api(`/api/sales/${id}/invoice`);
  document.getElementById("invoice-content").innerHTML = `
    <div class="invoice">
      <div class="inv-header">
        <div><div class="inv-logo">APEX</div><div style="color:var(--dim);font-size:12px;margin-top:4px">Supercar Showroom</div></div>
        <div class="inv-no"><div class="no">${s.invoice_no}</div><div class="dt">Date: ${s.sale_date}</div></div>
      </div>
      <div class="inv-section">
        <h4>Vehicle Details</h4>
        <div class="inv-row"><span class="lbl">Vehicle</span><span class="val">${s.make} ${s.model}</span></div>
        <div class="inv-row"><span class="lbl">Year</span><span class="val">${s.year}</span></div>
        <div class="inv-row"><span class="lbl">Category</span><span class="val">${s.category}</span></div>
        <div class="inv-row"><span class="lbl">Color</span><span class="val">${s.color}</span></div>
        <div class="inv-row"><span class="lbl">Engine</span><span class="val">${s.engine_size}L · ${s.horsepower} HP</span></div>
        <div class="inv-row"><span class="lbl">Top Speed</span><span class="val">${s.top_speed} mph</span></div>
        <div class="inv-row"><span class="lbl">Origin</span><span class="val">${s.origin}</span></div>
      </div>
      <div class="inv-section">
        <h4>Transaction Details</h4>
        <div class="inv-row"><span class="lbl">Buyer</span><span class="val">${s.buyer_name}</span></div>
        <div class="inv-row"><span class="lbl">Email</span><span class="val">${s.buyer_email||'—'}</span></div>
        <div class="inv-row"><span class="lbl">Sales Rep</span><span class="val">${s.sales_rep}</span></div>
      </div>
      <div class="inv-total">
        <div class="lbl">Total Sale Amount</div>
        <div class="amount">$${Number(s.sale_price).toLocaleString()}</div>
      </div>
    </div>`;
  document.getElementById("inv-modal").classList.add("open");
}
function closeInvModal(e) {
  if (!e || e.target===document.getElementById("inv-modal")) document.getElementById("inv-modal").classList.remove("open");
}

// ── BOOKINGS ─────────────────────────────────────────────────
async function loadBookings() {
  const rows = await api("/api/bookings");
  const tbody = document.getElementById("book-body");
  tbody.innerHTML = rows.length ? rows.map(b => `
    <tr>
      <td class="mono">${b.id}</td>
      <td><strong>${b.customer_name}</strong></td>
      <td>${b.customer_email}</td>
      <td>${b.customer_phone||'—'}</td>
      <td>${b.car_name||'—'}</td>
      <td class="mono">${b.booking_date.slice(0,10)}</td>
      <td><span class="badge badge-${b.status}">${b.status}</span></td>
      <td style="display:flex;gap:4px;padding:8px 16px">
        <button class="btn btn-sm btn-edit" onclick="updBooking(${b.id},'Confirmed')">✓</button>
        <button class="btn btn-sm btn-danger" onclick="updBooking(${b.id},'Cancelled')">✕</button>
      </td>
    </tr>`).join("") : `<tr><td colspan="8" class="tbl-empty">No bookings yet.</td></tr>`;
}

async function updBooking(id, status) {
  await api(`/api/bookings/${id}`, {method:"PUT", body:JSON.stringify({status})});
  loadBookings();
}

// ── USERS ────────────────────────────────────────────────────
async function loadUsers() {
  const users = await api("/api/users");
  const roleBadge = {admin:"badge-Sold",manager:"badge-Reserved",employee:"badge-Available",customer:"badge-On Display"};
  document.getElementById("users-body").innerHTML = users.map(u => `
    <tr>
      <td class="mono">${u.id}</td>
      <td><strong>${u.name}</strong></td>
      <td>${u.email}</td>
      <td><span class="badge ${roleBadge[u.role]||''}">${u.role.toUpperCase()}</span></td>
      <td class="mono">${u.created_at.slice(0,10)}</td>
    </tr>`).join("");
}

// ── ALERTS ───────────────────────────────────────────────────
async function loadAlerts() {
  const alerts = await api("/api/alerts");
  const unread = alerts.filter(a=>!a.is_read).length;
  document.getElementById("alert-count").textContent = unread;
  document.getElementById("alerts-list").innerHTML = alerts.length ? alerts.map(a => `
    <div class="alert-item" onclick="markRead(${a.id},this)">
      <div><span class="alert-type alert-type-${a.type}"></span><span class="alert-msg">${a.message}</span></div>
      <div class="alert-time">${a.created_at.slice(0,16)}</div>
    </div>`).join("") : `<div style="padding:20px;text-align:center;color:var(--dim)">No notifications</div>`;
}

async function markRead(id, el) {
  await api(`/api/alerts/${id}/read`, {method:"PUT"});
  el.style.opacity=".4";
  const cnt = document.getElementById("alert-count");
  cnt.textContent = Math.max(0, (+cnt.textContent)-1);
}

function toggleAlerts() {
  document.getElementById("alerts-panel").classList.toggle("open");
}
document.addEventListener("click", e => {
  const panel = document.getElementById("alerts-panel");
  if (!panel.contains(e.target) && !e.target.closest(".alert-btn")) panel.classList.remove("open");
});

// ── EXPORT ────────────────────────────────────────────────────
function exportXLSX() {
  const p = new URLSearchParams({
    search: document.getElementById("inv-search")?.value||"",
    make:   document.getElementById("inv-make")?.value||"",
    status: document.getElementById("inv-status")?.value||""
  });
  window.location.href = `/api/export?${p}`;
}

// ── CHARTS ───────────────────────────────────────────────────
function mkChart(id, type, labels, data, colors) {
  if (charts[id]) charts[id].destroy();
  const ctx = document.getElementById(id);
  if (!ctx) return;
  const isHoriz = type === "horizontalBar";
  charts[id] = new Chart(ctx, {
    type: isHoriz ? "bar" : type,
    data: {
      labels,
      datasets:[{
        label:"",data,
        backgroundColor: colors,
        borderColor:"transparent",
        borderRadius: type==="bar"||isHoriz ? 6 : 0,
      }]
    },
    options:{
      indexAxis: isHoriz ? "y" : "x",
      responsive:true, maintainAspectRatio:true,
      plugins:{
        legend:{
          display: type==="doughnut",
          labels:{color:"#eeeef8",font:{family:"Outfit",size:12},padding:16}
        }
      },
      scales: type!=="doughnut" ? {
        x:{ticks:{color:"#6b6b8a",font:{family:"Outfit",size:11}},grid:{color:"rgba(30,30,50,.6)"}},
        y:{ticks:{color:"#6b6b8a",font:{family:"Outfit",size:11}},grid:{color:"rgba(30,30,50,.6)"}}
      } : {}
    }
  });
}

function goldShade(i) {
  const s = ["rgba(255,215,0,.9)","rgba(255,190,0,.8)","rgba(255,165,0,.75)","rgba(255,130,0,.7)",
             "rgba(255,100,0,.65)","rgba(220,80,0,.6)","rgba(180,60,0,.55)","rgba(140,40,0,.5)"];
  return s[i%s.length];
}

function statusColor(s) {
  return {Available:"rgba(46,213,115,.8)",Sold:"rgba(255,71,87,.8)",
          Reserved:"rgba(59,130,246,.8)","On Display":"rgba(255,215,0,.8)"}[s]||"#aaa";
}
