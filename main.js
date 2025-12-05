const tableBody = document.querySelector('#productsTable tbody');
const countEl = document.getElementById('count');
let chart;

async function load(){
  try {
    const res = await fetch('/api/products');
    const items = await res.json();
    render(items);
  } catch (err) {
    console.error('Failed to load products', err);
  }
}

function render(items){
  if(!tableBody) return;
  tableBody.innerHTML = '';
  items.forEach(it => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td style="max-width:240px">
        <div class="fw-semibold text-truncate" title="${escapeHtml(it.url)}">${escapeHtml(it.title || it.url)}</div>
        <div class="text-muted small">${escapeHtml(it.url)}</div>
      </td>
      <td>₹${it.current_price != null ? it.current_price : '—'}</td>
      <td>₹${it.target_price != null ? it.target_price : '—'}</td>
      <td>${(it.current_price != null && it.current_price <= it.target_price) ? '<span class="text-success">✔ Below target</span>' : '<span class="text-muted">—</span>'}</td>
      <td class="text-end">
        <button class="btn btn-sm btn-outline-danger" onclick="removeItem(${it.id})"><i class="fa-solid fa-trash"></i> Delete</button>
      </td>
    `;
    tableBody.appendChild(tr);
  });
  if(countEl) countEl.textContent = `${items.length} items`;
  updateChart(items);
}

function escapeHtml(text){ 
  return String(text || '')
    .replace(/&/g,'&amp;')
    .replace(/</g,'&lt;')
    .replace(/>/g,'&gt;'); 
}

async function addItem(url, target){
  try {
    const btn = document.getElementById('trackFormAddBtn');
    if(btn) btn.disabled = true;
    await fetch('/add', {
      method:'POST', 
      headers:{'Content-Type':'application/json'}, 
      body: JSON.stringify({url, target_price: target})
    });
    if(btn) btn.disabled = false;
    await load();
  } catch(e) {
    console.error('addItem failed', e);
    alert('Failed to add product — check console.');
    const btn = document.getElementById('trackFormAddBtn');
    if(btn) btn.disabled = false;
  }
}

async function removeItem(id){
  if(!confirm('Remove this tracked item?')) return;
  try {
    await fetch('/api/products?id='+id, {method:'DELETE'});
    await load();
  } catch(e){
    console.error('removeItem failed', e);
    alert('Failed to remove item — check console.');
  }
}

async function fetchAll(){
  try {
    const res = await fetch('/api/fetch', {method:'POST'});
    const data = await res.json();
    alert(`Fetch completed: updated=${data.updated}, alerts=${data.alerts}`);
    await load();
  } catch(e) {
    console.error('fetchAll failed', e);
    alert('Fetch failed — check console.');
  }
}

const addFormEl = document.getElementById('addForm');
if(addFormEl){
  addFormEl.addEventListener('submit', async (e) => {
    e.preventDefault();
    const url = document.getElementById('urlInput').value.trim();
    const target = document.getElementById('targetInput').value;
    if(!url || !target){ alert('Enter url and target'); return; }
    // Add to DB-backed products
    try {
      await fetch('/api/products', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({url, target_price: target})});
      e.target.reset();
      await load();
    } catch(err){
      console.error('add to DB failed', err);
      alert('Failed to add product to DB — check console.');
    }
  });
}

// trackForm (in-memory quick add) submit -> POST /add (in-memory)
const trackFormEl = document.getElementById('trackForm');
if(trackFormEl){
  trackFormEl.addEventListener('submit', async (e) => {
    e.preventDefault();
    const urlEl = document.getElementById('product_url');
    const priceEl = document.getElementById('target_price');
    if(!urlEl || !priceEl){ alert('Form inputs missing'); return; }
    const url = urlEl.value.trim();
    const target = priceEl.value;
    if(!url || !target){ alert('Enter url and target'); return; }
    await addItem(url, target); // uses /add (in-memory) so trackBtn /track will show it
    e.target.reset();
    alert('Added (in-memory). Click "Track Prices" to fetch.');
  });
}

document.getElementById('fetchAllBtn')?.addEventListener('click', fetchAll);

document.getElementById('clearBtn')?.addEventListener('click', async () => {
  if(!confirm('Clear all tracked products from DB?')) return;
  try {
    const res = await fetch('/api/products');
    const items = await res.json();
    for(const it of items){ 
      await fetch('/api/products?id='+it.id, {method:'DELETE'}); 
    }
    await load();
  } catch(e){
    console.error('clear failed', e);
    alert('Clear failed — check console.');
  }
});

document.getElementById("trackBtn")?.addEventListener("click", async () => {
    try {
      const response = await fetch("/track");
      const data = await response.json();
      let resultDiv = document.getElementById("results");
      resultDiv.innerHTML = "";
      data.forEach(item => {
          resultDiv.innerHTML += `
              <div class="card p-2 mb-2">
                  <p class="mb-1"><b>${escapeHtml(item.url)}</b></p>
                  <p class="mb-0">Current Price: ₹${item.price}</p>
              </div>`;
      });
    } catch(e) {
      console.error('track fetch failed', e);
      alert('Failed to fetch track results — check console.');
    }
});


function updateChart(items){
  const labels = items.map((_,i) => 'P'+(i+1));
  const data = items.map(it => it.current_price || 0);
  const canvas = document.getElementById('priceChart');
  if(!canvas) return;
  const ctx = canvas.getContext('2d');
  
  if(!chart){
    chart = new Chart(ctx, { 
      type: 'bar', 
      data:{ labels, datasets:[{ label:'Current Price (₹)', data }] }, 
      options:{ 
        responsive:true, 
        plugins:{ legend:{ display:false } } 
      } 
    });
  } else {
    chart.data.labels = labels;
    chart.data.datasets[0].data = data;
    chart.update();
  }
}

// initial load
window.addEventListener('load', load);
