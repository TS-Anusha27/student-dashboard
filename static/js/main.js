/* EduSphere SMS — Interactive Frontend Helpers */
document.addEventListener('DOMContentLoaded', () => {
  // Initialize Lucide icons
  if (window.lucide) {
    lucide.createIcons();
  }

  // Restore sidebar collapse state on desktop
  const toggleBtn = document.getElementById('sidebarToggle');
  const backdrop = document.getElementById('sidebarBackdrop');

  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      if (window.innerWidth <= 900) {
        document.body.classList.toggle('mobile-sidebar-open');
      } else {
        document.body.classList.toggle('sidebar-collapsed');
      }
    });
  }
  if (backdrop) {
    backdrop.addEventListener('click', () => {
      document.body.classList.remove('mobile-sidebar-open');
    });
  }

  // Dropdown menus
  document.querySelectorAll('[data-dropdown-toggle]').forEach((btn) => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      const parent = btn.closest('.dropdown');
      const isOpen = parent.classList.contains('open');
      document.querySelectorAll('.dropdown.open').forEach((d) => d.classList.remove('open'));
      if (!isOpen) parent.classList.add('open');
    });
  });
  document.addEventListener('click', () => {
    document.querySelectorAll('.dropdown.open').forEach((d) => d.classList.remove('open'));
  });

  // Show/Hide Password toggles
  document.querySelectorAll('.pw-toggle').forEach((btn) => {
    btn.addEventListener('click', () => {
      const targetId = btn.getAttribute('data-target');
      const input = document.getElementById(targetId) || btn.previousElementSibling;
      if (!input) return;
      const isPassword = input.type === 'password';
      input.type = isPassword ? 'text' : 'password';
      btn.setAttribute('aria-label', isPassword ? 'Hide password' : 'Show password');
      btn.innerHTML = isPassword ? '<i data-lucide="eye-off"></i>' : '<i data-lucide="eye"></i>';
      if (window.lucide) lucide.createIcons();
    });
  });

  // Auto-dismiss toasts
  document.querySelectorAll('.toast').forEach((toast) => {
    const closeBtn = toast.querySelector('.toast-close');
    if (closeBtn) closeBtn.addEventListener('click', () => toast.remove());
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(20px)';
      toast.style.transition = 'all 0.25s ease';
      setTimeout(() => toast.remove(), 260);
    }, 5000);
  });

  // Confirmation modal for POST delete/cancel forms
  const modal = document.getElementById('confirmModal');
  const modalTitle = document.getElementById('confirmModalTitle');
  const modalMessage = document.getElementById('confirmModalMessage');
  const modalConfirmBtn = document.getElementById('confirmModalAction');
  const modalCancelBtn = document.getElementById('confirmModalCancel');
  let pendingForm = null;

  document.querySelectorAll('[data-confirm]').forEach((trigger) => {
    trigger.addEventListener('click', (e) => {
      e.preventDefault();
      pendingForm = trigger.closest('form');
      if (!modal || !pendingForm) {
        if (pendingForm && confirm(trigger.getAttribute('data-confirm'))) {
          pendingForm.submit();
        }
        return;
      }
      modalTitle.textContent = trigger.getAttribute('data-confirm-title') || 'Confirm Action';
      modalMessage.textContent = trigger.getAttribute('data-confirm') || 'Are you sure you want to proceed?';
      modal.classList.add('open');
    });
  });

  if (modalCancelBtn && modal) {
    modalCancelBtn.addEventListener('click', () => {
      modal.classList.remove('open');
      pendingForm = null;
    });
    modal.addEventListener('click', (e) => {
      if (e.target === modal) {
        modal.classList.remove('open');
        pendingForm = null;
      }
    });
  }
  if (modalConfirmBtn && modal) {
    modalConfirmBtn.addEventListener('click', () => {
      if (pendingForm) pendingForm.submit();
    });
  }

  // AJAX mark notification as read
  document.querySelectorAll('[data-ajax-read]').forEach((btn) => {
    btn.addEventListener('click', async (e) => {
      e.preventDefault();
      const url = btn.getAttribute('data-ajax-read');
      const csrf = getCookie('csrftoken');
      try {
        const res = await fetch(url, {
          method: 'POST',
          headers: { 'X-CSRFToken': csrf, 'X-Requested-With': 'XMLHttpRequest' },
        });
        if (!res.ok) return;
        const data = await res.json();
        const card = btn.closest('.notif-item');
        if (card) card.classList.remove('unread');
        btn.remove();
        document.querySelectorAll('.notif-count-badge').forEach((badge) => {
          badge.textContent = data.unread_count;
          badge.style.display = data.unread_count > 0 ? 'flex' : 'none';
        });
      } catch (err) {
        console.error(err);
      }
    });
  });
});

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(';').shift();
  return '';
}
