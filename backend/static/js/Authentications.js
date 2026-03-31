// Authentication utilities

// Check if user is logged in
function isLoggedIn() {
    return localStorage.getItem('access_token') !== null;
}

// Get current user
function getCurrentUser() {
    const userStr = localStorage.getItem('user');
    return userStr ? JSON.parse(userStr) : null;
}

// Check user role
function hasRole(role) {
    const user = getCurrentUser();
    return user && user.role === role;
}

// Logout
function logout() {
    localStorage.clear();
    window.location.href = '/';
}

// Update navigation based on auth state
function updateNavigation() {
    const navLogin = document.getElementById('navLogin');
    const navRegister = document.getElementById('navRegister');
    const navUser = document.getElementById('navUser');
    const userName = document.getElementById('userName');
    const navDashboard = document.getElementById('navDashboard');
    
    if (isLoggedIn()) {
        const user = getCurrentUser();
        
        if (navLogin) navLogin.style.display = 'none';
        if (navRegister) navRegister.style.display = 'none';
        if (navUser) navUser.style.display = 'block';
        
        if (userName && user) {
            userName.textContent = user.first_name;
        }
        
        if (navDashboard && user) {
            if (user.role === 'ADMIN') {
                navDashboard.href = '/admin-dashboard/';
            } else if (user.role === 'STAFF') {
                navDashboard.href = '/staff-dashboard/';
            } else if (user.role === 'MAYOR') {
                navDashboard.href = '/mayor-dashboard/';
            } else {
                navDashboard.href = '/citizen-dashboard/';
            }
        }
    } else {
        if (navLogin) navLogin.style.display = 'block';
        if (navRegister) navRegister.style.display = 'block';
        if (navUser) navUser.style.display = 'none';
    }
}

// Protect page (redirect if not logged in)
function requireAuth() {
    if (!isLoggedIn()) {
        showToast('Please log in to access this page', 'error');
        window.location.href = '/register/';
        return false;
    }
    return true;
}

// Require specific role
function requireRole(role) {
    if (!requireAuth()) return false;
    
    if (!hasRole(role)) {
        showToast('Access denied', 'error');
        window.location.href = '/';
        return false;
    }
    return true;
}

// Require admin or staff
function requireAdminOrStaff() {
    if (!requireAuth()) return false;
    
    const user = getCurrentUser();
    if (user.role !== 'ADMIN' && user.role !== 'STAFF') {
        showToast('Access denied', 'error');
        window.location.href = '/';
        return false;
    }
    return true;
}

// Show toast notification
function showToast(message, type = 'info') {
    const toastEl = document.getElementById('toast');
    const toastMessage = document.getElementById('toastMessage');
    
    if (!toastEl || !toastMessage) return;
    
    toastMessage.textContent = message;
    
    // Set toast color based on type
    toastEl.classList.remove('bg-success', 'bg-danger', 'bg-warning', 'bg-info');
    if (type === 'success') {
        toastEl.classList.add('bg-success', 'text-white');
    } else if (type === 'error') {
        toastEl.classList.add('bg-danger', 'text-white');
    } else if (type === 'warning') {
        toastEl.classList.add('bg-warning');
    } else {
        toastEl.classList.add('bg-info', 'text-white');
    }
    
    const toast = new bootstrap.Toast(toastEl);
    toast.show();
}

// Show/hide loading overlay
function showLoading(show = true) {
    const overlay = document.getElementById('loadingOverlay');
    if (overlay) {
        overlay.style.display = show ? 'flex' : 'none';
    }
}

// Format date
function formatDate(dateString) {
    const options = { year: 'numeric', month: 'long', day: 'numeric' };
    return new Date(dateString).toLocaleDateString('en-US', options);
}

// Format time
function formatTime(timeString) {
    const [hours, minutes] = timeString.split(':');
    const hour = parseInt(hours);
    const ampm = hour >= 12 ? 'PM' : 'AM';
    const hour12 = hour % 12 || 12;
    return `${hour12}:${minutes} ${ampm}`;
}

// Format datetime
function formatDateTime(datetimeString) {
    const date = new Date(datetimeString);
    return date.toLocaleString('en-US');
}

// Setup logout button
document.addEventListener('DOMContentLoaded', function() {
    const btnLogout = document.getElementById('btnLogout');
    if (btnLogout) {
        btnLogout.addEventListener('click', function(e) {
            e.preventDefault();
            if (confirm('Are you sure you want to logout?')) {
                logout();
            }
        });
    }
});