/* ===================================================================
   AM DEVELOPERS - Interactive JS, Cost Calculator, Smart Form & Tracking
   =================================================================== */

const CONSENT_STORAGE_KEY = 'am_analytics_consent';
const DEFAULT_WA_MESSAGE =
  (window.AM_CONFIG && window.AM_CONFIG.whatsappDefaultMessage) ||
  'Hello AM Developers, I am interested in developing a professional website for my business. Please share the details.';
const PRIMARY_WA_PHONE = (window.AM_CONFIG && window.AM_CONFIG.phonePrimary) || '8971987220';

document.addEventListener('DOMContentLoaded', function () {
  initMobileNav();
  initPrivacyAnalytics();
  initCostCalculator();
  initPortfolioFilter();
  initContactQuickSelect();
  initSmartInquiryForms();
  initWhatsAppWidget();
});

/* ---------------------------------------------------------
   0. Mobile Navigation Auto-Close & UX
   --------------------------------------------------------- */
function initMobileNav() {
  const navCollapse = document.getElementById('mainNavbar');
  const toggler = document.querySelector('.navbar-toggler[data-bs-target="#mainNavbar"]');
  if (!navCollapse || !toggler || typeof bootstrap === 'undefined') return;

  const getInstance = () => bootstrap.Collapse.getOrCreateInstance(navCollapse, { toggle: false });

  navCollapse.querySelectorAll('a').forEach(link => {
    link.addEventListener('click', function () {
      if (window.innerWidth < 992 && navCollapse.classList.contains('show')) {
        getInstance().hide();
      }
    });
  });

  document.addEventListener('click', function (e) {
    if (window.innerWidth >= 992 || !navCollapse.classList.contains('show')) return;
    if (!navCollapse.contains(e.target) && !toggler.contains(e.target)) {
      getInstance().hide();
    }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && navCollapse.classList.contains('show')) {
      getInstance().hide();
    }
  });
}

/* ---------------------------------------------------------
   0B. Privacy-Conscious Tracking & Optional GA4 Consent
   Loads GA4 ONLY if GA_MEASUREMENT_ID is configured AND user accepts.
   --------------------------------------------------------- */
function initPrivacyAnalytics() {
  const gaId = (window.AM_CONFIG && window.AM_CONFIG.gaMeasurementId) || '';
  const banner = document.getElementById('amConsentBanner');
  const acceptBtn = document.getElementById('amConsentAccept');
  const declineBtn = document.getElementById('amConsentDecline');
  let gaLoaded = false;

  function loadGa4() {
    if (!gaId || gaLoaded) return;
    gaLoaded = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () {
      window.dataLayer.push(arguments);
    };
    window.gtag('js', new Date());
    window.gtag('config', gaId, { anonymize_ip: true });

    const script = document.createElement('script');
    script.async = true;
    script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(gaId)}`;
    document.head.appendChild(script);
  }

  window.amTrack = function (eventName, params) {
    if (!eventName) return;
    const payload = Object.assign({ page_path: window.location.pathname }, params || {});
    if (gaLoaded && typeof window.gtag === 'function') {
      window.gtag('event', eventName, payload);
    }
  };

  if (gaId) {
    const saved = localStorage.getItem(CONSENT_STORAGE_KEY);
    if (saved === 'granted') {
      loadGa4();
    } else if (!saved && banner) {
      banner.classList.remove('d-none');
    }

    if (acceptBtn) {
      acceptBtn.addEventListener('click', function () {
        localStorage.setItem(CONSENT_STORAGE_KEY, 'granted');
        if (banner) banner.classList.add('d-none');
        loadGa4();
      });
    }

    if (declineBtn) {
      declineBtn.addEventListener('click', function () {
        localStorage.setItem(CONSENT_STORAGE_KEY, 'denied');
        if (banner) banner.classList.add('d-none');
      });
    }

    document.querySelectorAll('[data-reset-consent]').forEach(btn => {
      btn.addEventListener('click', function () {
        localStorage.removeItem(CONSENT_STORAGE_KEY);
        if (banner) {
          banner.classList.remove('d-none');
        }
      });
    });
  }

  // Declarative event tracking for CTAs, WhatsApp, phone, pricing & portfolio links
  document.addEventListener('click', function (e) {
    const target = e.target.closest('[data-track-event]');
    if (!target) return;
    const eventName = target.getAttribute('data-track-event');
    const eventLabel = target.getAttribute('data-track-label') || '';
    window.amTrack(eventName, { event_label: eventLabel });
  });
}

/* ---------------------------------------------------------
   1. Interactive Website Cost Calculator (Synced with Pricing)
   --------------------------------------------------------- */
function initCostCalculator() {
  const calcContainer = document.getElementById('websiteCostCalculator');
  if (!calcContainer) return;

  const typeOptions = document.querySelectorAll('.calc-type-option');
  const pageSelect = document.getElementById('calcPages');
  const addonCheckboxes = document.querySelectorAll('.calc-addon-input');
  const totalPriceElem = document.getElementById('calcTotalPrice');
  const totalDaysElem = document.getElementById('calcTotalDays');
  const selectedSummaryElem = document.getElementById('calcSummaryText');
  const waQuoteBtn = document.getElementById('calcWhatsAppBtn');
  const formQuoteBtn = document.getElementById('calcFormBtn');

  const firstActive = document.querySelector('.calc-type-option.active') || typeOptions[0];
  let currentBasePrice = parseInt((firstActive && firstActive.dataset.price) || '2999', 10);
  let currentTypeName = (firstActive && firstActive.dataset.name) || 'Starter Business Website';
  let currentServiceValue = (firstActive && firstActive.dataset.serviceValue) || 'Starter Business Website (₹2,999)';
  let currentBudgetValue = (firstActive && firstActive.dataset.budgetValue) || '₹2,999';
  let baseDeliveryDays = parseInt((firstActive && firstActive.dataset.days) || '3', 10);
  let baseDeliveryLabel = (firstActive && firstActive.dataset.deliveryLabel) || '';
  let currentPagesCost = 0;
  let currentPagesText = '1-3 Pages';

  function formatDeliveryWindow(baseDays, extraDays, fallbackLabel) {
    if (extraDays === 0 && fallbackLabel) {
      return fallbackLabel;
    }
    const minDays = baseDays + extraDays;
    const maxDays = minDays + (baseDays >= 10 ? 4 : 1);
    return `${minDays} – ${maxDays} Days`;
  }

  function calculateTotal() {
    let addonsTotal = 0;
    let selectedAddons = [];
    let checkedFeatureLabels = [];
    let extraDays = 0;

    addonCheckboxes.forEach(cb => {
      const parentLabel = cb.closest('.calc-addon-check');
      if (cb.checked) {
        const cost = parseInt(cb.dataset.price || '0', 10);
        const days = parseInt(cb.dataset.days || '0', 10);
        addonsTotal += cost;
        extraDays += days;
        selectedAddons.push(cb.dataset.name + (cost > 0 ? ` (+₹${cost.toLocaleString('en-IN')})` : ' (FREE)'));
        if (cb.id === 'addonAdmin') checkedFeatureLabels.push('Admin CMS Panel');
        if (cb.id === 'addonPayment') checkedFeatureLabels.push('Online Payments / UPI');
        if (cb.id === 'addonSeo') checkedFeatureLabels.push('SEO & Google Maps Setup');
        if (cb.id === 'addonWa') checkedFeatureLabels.push('WhatsApp Integration');
        if (cb.id === 'addonSsl') checkedFeatureLabels.push('Mobile Responsive Design');
        if (parentLabel) parentLabel.classList.add('active');
      } else if (parentLabel) {
        parentLabel.classList.remove('active');
      }
    });

    if (pageSelect) {
      const selectedOption = pageSelect.options[pageSelect.selectedIndex];
      currentPagesCost = parseInt(selectedOption.dataset.price || '0', 10);
      currentPagesText = selectedOption.text;
      extraDays += parseInt(selectedOption.dataset.days || '0', 10);
    }

    const finalTotal = currentBasePrice + currentPagesCost + addonsTotal;
    const deliveryWindow = formatDeliveryWindow(baseDeliveryDays, extraDays, baseDeliveryLabel);

    animateValue(totalPriceElem, parseInt(totalPriceElem.dataset.current || currentBasePrice, 10), finalTotal, 320);
    totalPriceElem.dataset.current = finalTotal;

    if (totalDaysElem) {
      totalDaysElem.innerText = deliveryWindow;
    }

    if (selectedSummaryElem) {
      selectedSummaryElem.innerHTML = `
        <strong>${currentTypeName}</strong> with <strong>${currentPagesText}</strong>
        ${selectedAddons.length > 0 ? '<br><span class="text-muted small">Add-ons: ' + selectedAddons.join(', ') + '</span>' : ''}
      `;
    }

    const waText =
      `${DEFAULT_WA_MESSAGE}\n\n` +
      `Cost Calculator Estimate:\n` +
      `• Project Type: ${currentTypeName}\n` +
      `• Pages: ${currentPagesText}\n` +
      `• Features/Add-ons: ${selectedAddons.length > 0 ? selectedAddons.join(', ') : 'Standard Package'}\n` +
      `• Estimated Total: ₹${finalTotal.toLocaleString('en-IN')}\n` +
      `• Estimated Delivery: ${deliveryWindow}`;

    if (waQuoteBtn) {
      waQuoteBtn.href = `https://wa.me/91${PRIMARY_WA_PHONE}?text=${encodeURIComponent(waText)}`;
    }

    if (formQuoteBtn) {
      formQuoteBtn.onclick = function (e) {
        e.preventDefault();
        if (window.amTrack) {
          window.amTrack('calculator_used', { event_label: currentTypeName, value: finalTotal });
        }
        const contactSection = document.getElementById('contactSection');
        const serviceInput = document.getElementById('serviceField');
        const budgetInput = document.getElementById('budgetField');
        const messageInput = document.getElementById('messageField');

        setSelectOptionSmart(serviceInput, currentServiceValue);
        const mappedBudget =
          finalTotal <= 2999 ? '₹2,999' :
          finalTotal <= 5499 ? '₹5,499' :
          finalTotal <= 9999 ? '₹9,999' : '₹12,999+';
        setSelectOptionSmart(budgetInput, mappedBudget || currentBudgetValue);

        if (contactSection) {
          contactSection.querySelectorAll('input[name="features"]').forEach(chk => {
            chk.checked = checkedFeatureLabels.includes(chk.value);
          });
        }

        if (messageInput) {
          messageInput.value =
            `Calculator Estimate: ${currentTypeName} | ${currentPagesText} | ` +
            `Add-ons: ${selectedAddons.join(', ')} | Estimated Total: ₹${finalTotal.toLocaleString('en-IN')} (${deliveryWindow}).`;
        }

        if (contactSection) {
          contactSection.scrollIntoView({ behavior: 'smooth' });
        } else {
          window.location.href = `/contact?plan=${encodeURIComponent(currentServiceValue)}&budget=${encodeURIComponent(mappedBudget)}#inquiryForm`;
        }
      };
    }
  }

  typeOptions.forEach(opt => {
    opt.addEventListener('click', function () {
      typeOptions.forEach(o => o.classList.remove('active'));
      this.classList.add('active');
      currentBasePrice = parseInt(this.dataset.price, 10);
      currentTypeName = this.dataset.name;
      currentServiceValue = this.dataset.serviceValue || currentTypeName;
      currentBudgetValue = this.dataset.budgetValue || `₹${currentBasePrice.toLocaleString('en-IN')}`;
      baseDeliveryDays = parseInt(this.dataset.days || '3', 10);
      baseDeliveryLabel = this.dataset.deliveryLabel || '';
      calculateTotal();
    });
  });

  if (pageSelect) {
    pageSelect.addEventListener('change', calculateTotal);
  }

  addonCheckboxes.forEach(cb => {
    cb.addEventListener('change', calculateTotal);
  });

  calculateTotal();
}

function setSelectOptionSmart(el, value) {
  if (!el || !value) return;
  if (el.tagName !== 'SELECT') {
    el.value = value;
    return;
  }
  const exact = Array.from(el.options).find(o => o.value === value || o.text === value);
  if (exact) {
    el.value = exact.value;
    return;
  }
  const lower = value.toLowerCase();
  const partial = Array.from(el.options).find(
    o => o.value.toLowerCase().includes(lower) || lower.includes(o.value.toLowerCase().split('(')[0].trim())
  );
  if (partial) {
    el.value = partial.value;
    return;
  }
  const dynamicOpt = document.createElement('option');
  dynamicOpt.value = value;
  dynamicOpt.text = value;
  dynamicOpt.selected = true;
  el.appendChild(dynamicOpt);
}

function animateValue(obj, start, end, duration) {
  if (!obj) return;
  if (start === end) {
    obj.innerHTML = `₹${end.toLocaleString('en-IN')}`;
    return;
  }
  let startTimestamp = null;
  const step = timestamp => {
    if (!startTimestamp) startTimestamp = timestamp;
    const progress = Math.min((timestamp - startTimestamp) / duration, 1);
    const value = Math.floor(progress * (end - start) + start);
    obj.innerHTML = `₹${value.toLocaleString('en-IN')}`;
    if (progress < 1) {
      window.requestAnimationFrame(step);
    } else {
      obj.innerHTML = `₹${end.toLocaleString('en-IN')}`;
    }
  };
  window.requestAnimationFrame(step);
}

/* ---------------------------------------------------------
   2. Portfolio Category Filtering
   --------------------------------------------------------- */
function initPortfolioFilter() {
  const filterBtns = document.querySelectorAll('.portfolio-filter-btn');
  const portfolioItems = document.querySelectorAll('.portfolio-grid-item');

  if (filterBtns.length === 0 || portfolioItems.length === 0) return;

  filterBtns.forEach(btn => {
    btn.addEventListener('click', function () {
      filterBtns.forEach(b => {
        b.classList.remove('active', 'btn-gradient');
        b.classList.add('btn-outline-glow');
      });

      this.classList.remove('btn-outline-glow');
      this.classList.add('active', 'btn-gradient');

      const filterValue = this.dataset.filter;
      portfolioItems.forEach(item => {
        const itemCategory = item.dataset.category;
        if (filterValue === 'all' || itemCategory === filterValue) {
          item.style.display = 'block';
          item.style.animation = 'fadeIn 0.4s ease';
        } else {
          item.style.display = 'none';
        }
      });
    });
  });
}

/* ---------------------------------------------------------
   3. Quick Contact Plan & Budget Pre-Selection from URL
   --------------------------------------------------------- */
function initContactQuickSelect() {
  const urlParams = new URLSearchParams(window.location.search);
  const planParam = urlParams.get('plan');
  const typeParam = urlParams.get('type');
  const budgetParam = urlParams.get('budget');

  const serviceField = document.getElementById('serviceField');
  const budgetField = document.getElementById('budgetField');
  const messageField = document.getElementById('messageField');

  if (planParam && serviceField) {
    setSelectOptionSmart(serviceField, planParam);
  } else if (typeParam && serviceField) {
    setSelectOptionSmart(serviceField, typeParam);
    if (messageField && !messageField.value.trim()) {
      messageField.value = `Interested in a ${typeParam}. Please share pricing and timeline details.`;
    }
  }

  if (budgetParam && budgetField) {
    const formatted = budgetParam.startsWith('₹') ? budgetParam : `₹${budgetParam}`;
    setSelectOptionSmart(budgetField, formatted);
  }
}

/* ---------------------------------------------------------
   4. Smart Project Inquiry Form Validation & Submission UX
   --------------------------------------------------------- */
function initSmartInquiryForms() {
  document.querySelectorAll('.smart-inquiry-form').forEach(form => {
    form.addEventListener('submit', function (e) {
      const nameInput = form.querySelector('input[name="name"]');
      const phoneInput = form.querySelector('input[name="phone"]');
      const emailInput = form.querySelector('input[name="email"]');
      const feedbackEl = form.querySelector('.inquiry-feedback');
      const submitBtn = form.querySelector('.smart-inquiry-submit');

      let errors = [];

      const nameVal = (nameInput && nameInput.value.trim()) || '';
      if (nameVal.length < 2) {
        if (nameInput) nameInput.classList.add('is-invalid');
        errors.push('Please enter your full name (at least 2 characters).');
      } else if (nameInput) {
        nameInput.classList.remove('is-invalid');
        nameInput.classList.add('is-valid');
      }

      const phoneDigits = ((phoneInput && phoneInput.value) || '').replace(/\D/g, '');
      if (phoneDigits.length < 10 || phoneDigits.length > 15) {
        if (phoneInput) phoneInput.classList.add('is-invalid');
        errors.push('Please enter a valid 10 to 15 digit phone or WhatsApp number.');
      } else if (phoneInput) {
        phoneInput.classList.remove('is-invalid');
        phoneInput.classList.add('is-valid');
      }

      const emailVal = (emailInput && emailInput.value.trim()) || '';
      const emailRegex = /^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$/;
      if (emailVal && !emailRegex.test(emailVal)) {
        if (emailInput) emailInput.classList.add('is-invalid');
        errors.push('Please enter a valid email address or leave it blank.');
      } else if (emailInput) {
        emailInput.classList.remove('is-invalid');
        if (emailVal) emailInput.classList.add('is-valid');
      }

      if (errors.length > 0) {
        e.preventDefault();
        if (feedbackEl) {
          feedbackEl.className = 'inquiry-feedback alert alert-custom-danger small mb-3';
          feedbackEl.innerHTML = `<i class="bi bi-exclamation-triangle-fill text-danger me-1"></i> ${errors.join(' ')}`;
        }
        return;
      }

      if (feedbackEl) {
        feedbackEl.className = 'inquiry-feedback d-none mb-3';
        feedbackEl.innerHTML = '';
      }

      if (window.amTrack) {
        window.amTrack('inquiry_form_submit', {
          event_label: form.getAttribute('data-form-source') || 'Inquiry Form',
        });
      }

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Submitting...';
      }
    });
  });
}

/* ---------------------------------------------------------
   5. Floating WhatsApp Helper
   --------------------------------------------------------- */
function initWhatsAppWidget() {
  window.openDirectWhatsApp = function (phoneNum, message) {
    const target = phoneNum || PRIMARY_WA_PHONE;
    const text = encodeURIComponent(message || DEFAULT_WA_MESSAGE);
    if (window.amTrack) {
      window.amTrack('whatsapp_click', { event_label: `direct_${target}` });
    }
    window.open(`https://wa.me/91${target}?text=${text}`, '_blank', 'noopener,noreferrer');
  };
}
