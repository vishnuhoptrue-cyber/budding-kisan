const API = "/api/listings";
let editingId = null; // null = creating, number = updating

const $ = (id) => document.getElementById(id);

function showMessage(text) {
  $("message").textContent = text;
}

function readForm() {
  return {
    farmer: $("farmer").value,
    product: $("product").value,
    quantity_kg: $("quantity").value,
    price_per_kg: $("price").value,
    country: $("country").value,
  };
}

function clearForm() {
  ["farmer", "product", "quantity", "price", "country"].forEach((id) => ($(id).value = ""));
  editingId = null;
  $("form-title").textContent = "Add a listing";
  $("cancel-btn").hidden = true;
}

// EXTERNAL API (called through our own backend): get the exchange rate
async function getRate(currency) {
  const res = await fetch(`/api/rate?to=${currency}`);
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error);
  }
  return data.rate;
}

// READ (search + sort + currency conversion)
async function loadListings() {
  const search = encodeURIComponent($("search").value);
  const sort = $("sort").value;
  const currency = $("currency").value;

  let rate = 1;
  try {
    rate = await getRate(currency);
    $("rate-info").textContent =
      currency === "EUR" ? "" : `Rate: 1 EUR = ${rate} ${currency}`;
  } catch (err) {
    $("rate-info").textContent = "Could not get exchange rate: " + err.message;
    $("currency").value = "EUR"; // fall back to EUR
  }
  const shown = $("currency").value;
  $("conv-price-head").textContent = `Price/kg (${shown})`;
  $("conv-total-head").textContent = `Stock value (${shown})`;

  const res = await fetch(`${API}?search=${search}&sort=${sort}`);
  const listings = await res.json();

  const body = $("listing-body");
  body.innerHTML = "";
  for (const item of listings) {
    const row = body.insertRow();
    const convertedPrice = (item.price_per_kg * rate).toFixed(2);
    const convertedTotal = (item.price_per_kg * item.quantity_kg * rate).toFixed(2);
    [item.id, item.farmer, item.product, item.quantity_kg, item.price_per_kg,
     convertedPrice, convertedTotal, item.country]
      .forEach((value) => (row.insertCell().textContent = value));

    const actions = row.insertCell();
    const editBtn = document.createElement("button");
    editBtn.textContent = "Edit";
    editBtn.onclick = () => startEdit(item);
    const delBtn = document.createElement("button");
    delBtn.textContent = "Delete";
    delBtn.onclick = () => deleteListing(item.id);
    actions.append(editBtn, delBtn);
  }
}

// CREATE or UPDATE
async function saveListing() {
  const method = editingId ? "PUT" : "POST";
  const url = editingId ? `${API}/${editingId}` : API;
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(readForm()),
  });
  const data = await res.json();
  if (!res.ok) {
    showMessage("Error: " + data.error);
    return;
  }
  showMessage(editingId ? "Listing updated" : "Listing created");
  clearForm();
  loadListings();
}

function startEdit(item) {
  editingId = item.id;
  $("farmer").value = item.farmer;
  $("product").value = item.product;
  $("quantity").value = item.quantity_kg;
  $("price").value = item.price_per_kg;
  $("country").value = item.country;
  $("form-title").textContent = "Edit listing " + item.id;
  $("cancel-btn").hidden = false;
}

// DELETE
async function deleteListing(id) {
  if (!confirm("Delete this listing?")) return;
  const res = await fetch(`${API}/${id}`, { method: "DELETE" });
  showMessage(res.ok ? "Listing deleted" : "Could not delete");
  loadListings();
}

$("save-btn").onclick = saveListing;
$("cancel-btn").onclick = clearForm;
$("search").oninput = loadListings;
$("sort").onchange = loadListings;
$("currency").onchange = loadListings;
loadListings();