/* ============================================================
   ABR_STORE — Main JavaScript
   ============================================================ */

// ============================================================
// NAVBAR SCROLL EFFECT
// ============================================================
window.addEventListener('scroll', () => {
  const navbar = document.getElementById('navbar');
  if (navbar) {
    navbar.style.boxShadow = window.scrollY > 50
      ? '0 4px 24px rgba(0,0,0,0.4)'
      : 'none';
  }
});

// ============================================================
// LIVE SEARCH
// ============================================================
const navSearch = document.getElementById('navSearch');
const searchDropdown = document.getElementById('searchDropdown');
let searchTimer = null;

if (navSearch) {
  navSearch.addEventListener('input', () => {
    clearTimeout(searchTimer);
    const q = navSearch.value.trim();
    if (q.length < 2) {
      searchDropdown.innerHTML = '';
      searchDropdown.classList.remove('show');
      return;
    }
    searchTimer = setTimeout(() => {
      fetch(`/api/search?q=${encodeURIComponent(q)}`)
        .then(r => r.json())
        .then(results => {
          if (!results.length) {
            searchDropdown.innerHTML = '<div class="search-result-item"><span style="color:#7d8590">Aucun résultat</span></div>';
          } else {
            searchDropdown.innerHTML = results.map(p => `
              <a href="/product/${p.id}" class="search-result-item">
                ${p.image ? `<img src="${p.image}" alt="${p.name}" onerror="this.style.display='none'">` : '<span style="font-size:1.5rem">🏋️</span>'}
                <div>
                  <div class="res-name">${p.name}</div>
                  <div class="res-price">${parseFloat(p.price).toFixed(2)} €</div>
                </div>
              </a>`).join('');
          }
          searchDropdown.classList.add('show');
        })
        .catch(() => {});
    }, 300);
  });

  document.addEventListener('click', (e) => {
    if (!navSearch.contains(e.target) && !searchDropdown.contains(e.target)) {
      searchDropdown.classList.remove('show');
    }
  });

  navSearch.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') submitSearch();
  });
}

function submitSearch() {
  const q = navSearch ? navSearch.value.trim() : '';
  if (q) window.location.href = `/products?q=${encodeURIComponent(q)}`;
}

// ============================================================
// CART BADGE AUTO-UPDATE
// ============================================================
function updateCartBadge() {
  fetch('/api/cart/count')
    .then(r => r.json())
    .then(data => {
      const badge = document.getElementById('cartBadge');
      if (badge) {
        badge.textContent = data.count;
        badge.style.display = data.count > 0 ? 'flex' : 'none';
      }
    })
    .catch(() => {});
}

// ============================================================
// FLASH AUTO-DISMISS
// ============================================================
document.querySelectorAll('.flash').forEach(flash => {
  setTimeout(() => {
    flash.style.opacity = '0';
    flash.style.transform = 'translateX(100%)';
    flash.style.transition = 'all 0.4s ease';
    setTimeout(() => flash.remove(), 400);
  }, 4000);
});

// ============================================================
// ADD TO CART ANIMATION
// ============================================================
document.querySelectorAll('.add-to-cart-btn').forEach(btn => {
  btn.addEventListener('click', function (e) {
    if (this.disabled) return;
    this.style.transform = 'scale(0.85)';
    setTimeout(() => { this.style.transform = ''; }, 200);
  });
});

// ============================================================
// SCROLL REVEAL (simple)
// ============================================================
const observer = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.style.opacity = '1';
      entry.target.style.transform = 'translateY(0)';
    }
  });
}, { threshold: 0.08 });

document.querySelectorAll('.product-card, .category-card, .kpi-card').forEach(el => {
  el.style.opacity = '0';
  el.style.transform = 'translateY(20px)';
  el.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
  observer.observe(el);
});

// ============================================================
// ADMIN TABLE SEARCH
// ============================================================
const adminSearch = document.getElementById('adminTableSearch');
if (adminSearch) {
  adminSearch.addEventListener('input', function () {
    const q = this.value.toLowerCase();
    document.querySelectorAll('.admin-table tbody tr').forEach(row => {
      row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  });
}

// ============================================================
// PRODUCT IMAGE FALLBACK
// ============================================================
document.querySelectorAll('img').forEach(img => {
  img.addEventListener('error', function () {
    this.style.display = 'none';
    const placeholder = document.createElement('div');
    placeholder.className = 'product-img-placeholder';
    placeholder.textContent = '🏋️';
    if (this.parentElement) this.parentElement.appendChild(placeholder);
  });
});

// ============================================================
// INIT
// ============================================================
document.addEventListener('DOMContentLoaded', () => {
  updateCartBadge();

  // Smooth anchor scroll
  document.querySelectorAll('a[href^="#"]').forEach(a => {
    a.addEventListener('click', function (e) {
      const target = document.querySelector(this.getAttribute('href'));
      if (target) {
        e.preventDefault();
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });
});
