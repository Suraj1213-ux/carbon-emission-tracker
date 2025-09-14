// Function to update dynamic data (total, progress bar, tab list)
function refresh() {
  chrome.runtime.sendMessage("getData", (resp) => {
    if (!resp) return;
    const total = resp.totalGrams || 0;
    const limit = resp.limit || 50;
    
    document.getElementById("total").innerText = `Total estimated CO₂: ${total.toFixed(2)} g`;
    const pct = Math.min(100, (total / limit) * 100);
    document.getElementById("progress").style.width = pct + "%";
    
    // Update the per-tab list
    const list = document.getElementById("list");
    list.innerHTML = "";
    resp.items.sort((a,b)=>b.grams-a.grams).forEach(it => {
      const div = document.createElement("div");
      div.className = "tab-item";
      div.innerHTML = `<strong>${escapeHtml(it.title)}</strong><br>${it.grams.toFixed(3)} g — ${(it.minutes||0).toFixed(2)} min`;
      list.appendChild(div);
    });
  });
}

function escapeHtml(s){ return s ? s.replace(/&/g,'&amp;').replace(/</g,'&lt;') : 'unknown'; }

// --- FIX: One-time setup for the popup ---
function initialize() {
  // 1. Load the user's limit from storage and place it in the input box ONCE.
  chrome.storage.local.get(["userLimit"], (res) => {
    document.getElementById("limit-input").value = res.userLimit || 50;
  });

  // 2. Set up the "Save" button listener.
  document.getElementById("save-limit").addEventListener("click", () => {
    const newLimit = parseFloat(document.getElementById("limit-input").value);
    if (newLimit && newLimit > 0) {
      chrome.storage.local.set({ userLimit: newLimit }, () => {
        // Give user feedback that it was saved
        const saveBtn = document.getElementById("save-limit");
        saveBtn.textContent = "Saved!";
        setTimeout(() => { saveBtn.textContent = "Save"; }, 1000);
        refresh(); // Refresh UI immediately with new limit
      });
    }
  });

  // 3. Set up the "Reset" button listener.
  document.getElementById("reset").addEventListener("click", () => {
    chrome.runtime.sendMessage({ action: "reset" }, () => {
      // After reset, restore the input field to the default value
      document.getElementById("limit-input").value = 50;
      refresh();
    });
  });
}

// --- Run the setup and the refresh loop ---
initialize();
refresh(); // Call once immediately to load data
setInterval(refresh, 1500); // Set the refresh loop for dynamic data