/* Laysco2009 Investment Club - Main JS */

// Sidebar mobile toggle
document.addEventListener('DOMContentLoaded', function() {
    // Handle mobile sidebar toggle
    const toggler = document.querySelector('.navbar-toggler');
    const sidebar = document.getElementById('sidebar');
    
    if (toggler && sidebar) {
        toggler.addEventListener('click', function() {
            sidebar.classList.toggle('open');
        });
    }

    // Auto-dismiss flash messages after 5 seconds
    setTimeout(function() {
        document.querySelectorAll('.alert.fade.show').forEach(function(alert) {
            var bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);

    // Confirm deactivate/delete forms
    document.querySelectorAll('[data-confirm]').forEach(function(el) {
        el.addEventListener('click', function(e) {
            if (!confirm(this.dataset.confirm)) e.preventDefault();
        });
    });

    // Format number inputs
    document.querySelectorAll('input[data-type="currency"]').forEach(function(inp) {
        inp.addEventListener('input', function() {
            let val = this.value.replace(/[^0-9]/g, '');
            this.value = val;
        });
    });

    // Active nav highlight
    const currentPath = window.location.pathname;
    document.querySelectorAll('.sidebar-link').forEach(function(link) {
        if (link.getAttribute('href') === currentPath) {
            link.classList.add('active');
        }
    });
});

// Global password toggle utility
function togglePw(id, btn) {
    const inp = document.getElementById(id);
    if (!inp) return;
    const icon = btn.querySelector('i');
    inp.type = inp.type === 'password' ? 'text' : 'password';
    if (icon) icon.className = inp.type === 'text' ? 'fas fa-eye-slash' : 'fas fa-eye';
    btn.style.color = inp.type === 'text' ? 'var(--gold)' : '';
}

// Format number with commas
function formatUGX(amount) {
    return 'UGX ' + Math.round(amount).toLocaleString('en-UG');
}
