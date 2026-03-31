/**
 * Modern UI Components & Utilities
 * Provides pure JavaScript reactive components with Tailwind CSS
 */

// ==================== MODAL SYSTEM ====================

class ModernModal {
    constructor(options = {}) {
        this.id = `modal-${Date.now()}`;
        this.title = options.title || '';
        this.content = options.content || '';
        this.footer = options.footer || null;
        this.onClose = options.onClose || null;
        this.size = options.size || 'md'; // sm, md, lg, xl
    }

    open() {
        const container = document.getElementById('modalContainer');
        const sizeClass = {
            'sm': 'max-w-sm',
            'md': 'max-w-md',
            'lg': 'max-w-lg',
            'xl': 'max-w-xl',
            '2xl': 'max-w-2xl'
        }[this.size] || 'max-w-md';

        const html = `
            <div id="${this.id}-backdrop" class="modal-backdrop-modern">
                <div class="fixed inset-0 flex items-center justify-center z-50 p-4 overflow-y-auto">
                    <div id="${this.id}" class="bg-white rounded-2xl shadow-2xl ${sizeClass} w-full animate-slide-up my-4">
                        <!-- Header -->
                        ${this.title ? `
                            <div class="px-6 py-4 border-b border-gray-200 flex items-center justify-between sticky top-0 bg-white rounded-t-2xl">
                                <h2 class="text-xl font-bold text-gray-900">${this.title}</h2>
                                <button class="text-gray-500 hover:text-gray-700 transition-colors" onclick="document.getElementById('${this.id}-backdrop').remove()">
                                    <i class="bi bi-x-lg text-lg"></i>
                                </button>
                            </div>
                        ` : ''}
                        <!-- Content -->
                        <div class="px-6 py-4 max-h-[70vh] overflow-y-auto">
                            ${this.content}
                        </div>
                        <!-- Footer -->
                        ${this.footer ? `
                            <div class="px-6 py-4 border-t border-gray-200 flex justify-end gap-3 sticky bottom-0 bg-white rounded-b-2xl">
                                ${this.footer}
                            </div>
                        ` : ''}
                    </div>
                </div>
            </div>
        `;

        container.insertAdjacentHTML('beforeend', html);

        // Close on backdrop click
        document.getElementById(`${this.id}-backdrop`).addEventListener('click', (e) => {
            if (e.target.id === `${this.id}-backdrop`) {
                this.close();
            }
        });

        return this.id;
    }

    close() {
        const backdrop = document.getElementById(`${this.id}-backdrop`);
        if (backdrop) {
            backdrop.style.opacity = '0';
            setTimeout(() => {
                backdrop.remove();
                this.onClose && this.onClose();
            }, 300);
        }
    }
}

// ==================== CONFIRM DIALOG ====================

function showConfirm(title, message, onConfirm, onCancel) {
    const modal = new ModernModal({
        title: title,
        content: `<p class="text-gray-600">${message}</p>`,
        footer: `
            <button class="px-4 py-2 rounded-lg text-gray-700 bg-gray-100 hover:bg-gray-200 font-semibold transition-colors" onclick="this.closest('[id^=modal-].fixed').parentElement.remove()">
                Cancel
            </button>
            <button class="px-4 py-2 rounded-lg bg-gradient-to-r from-red-500 to-red-600 text-white font-semibold hover:shadow-lg hover:shadow-red-500/50 transition-all" onclick="
                ${onConfirm};
                this.closest('[id^=modal-].fixed').parentElement.remove();
            ">
                Confirm
            </button>
        `,
        onClose: onCancel
    });
    modal.open();
}

// ==================== DROPDOWN COMPONENT ====================

class Dropdown {
    constructor(triggerId, items) {
        this.triggerId = triggerId;
        this.items = items; // [{ label, icon, onClick, divider: false }]
        this.isOpen = false;
    }

    init() {
        const trigger = document.getElementById(this.triggerId);
        if (!trigger) return;

        trigger.addEventListener('click', (e) => {
            e.stopPropagation();
            this.isOpen ? this.close() : this.open();
        });

        document.addEventListener('click', () => this.close());
    }

    open() {
        const trigger = document.getElementById(this.triggerId);
        const dropdownId = `dropdown-${this.triggerId}`;
        
        let existingDropdown = document.getElementById(dropdownId);
        if (existingDropdown) existingDropdown.remove();

        const rect = trigger.getBoundingClientRect();
        const dropdownHTML = `
            <div id="${dropdownId}" class="absolute top-full mt-2 w-48 bg-white rounded-xl shadow-xl border border-gray-200 z-50 animate-slide-down">
                ${this.items.map((item, idx) => {
                    if (item.divider) return '<div class="border-t border-gray-200"></div>';
                    return `
                        <button onclick="${item.onClick}" class="w-full text-left px-4 py-3 hover:bg-gray-50 transition-colors ${
                            idx === 0 ? 'rounded-t-xl' : ''
                        } ${idx === this.items.length - 1 ? 'rounded-b-xl' : ''} flex items-center gap-2 text-gray-700 font-medium">
                            ${item.icon ? `<i class="bi bi-${item.icon}"></i>` : ''}
                            ${item.label}
                        </button>
                    `;
                }).join('')}
            </div>
        `;

        trigger.parentElement.insertAdjacentHTML('beforeend', dropdownHTML);
        this.isOpen = true;
    }

    close() {
        const dropdown = document.getElementById(`dropdown-${this.triggerId}`);
        if (dropdown) dropdown.remove();
        this.isOpen = false;
    }
}

// ==================== TAB COMPONENT ====================

class Tabs {
    constructor(containerId, tabs) {
        this.containerId = containerId;
        this.tabs = tabs; // [{ label, id, content }]
        this.activeTab = 0;
    }

    init() {
        this.render();
        this.attachEvents();
    }

    render() {
        const container = document.getElementById(this.containerId);
        let html = `
            <div>
                <div class="flex gap-4 border-b border-gray-200 mb-6 overflow-x-auto">
        `;

        this.tabs.forEach((tab, idx) => {
            html += `
                <button class="tab-button px-4 py-3 font-semibold text-sm whitespace-nowrap border-b-2 transition-all ${
                    idx === this.activeTab 
                        ? 'border-brand-blue text-brand-blue' 
                        : 'border-transparent text-gray-600 hover:text-gray-900'
                }" data-tab="${idx}">
                    ${tab.label}
                </button>
            `;
        });

        html += `</div><div class="tab-content">`;

        this.tabs.forEach((tab, idx) => {
            html += `
                <div id="tab-${idx}" class="tab-pane ${idx === this.activeTab ? 'block' : 'hidden'} animate-fade-in">
                    ${tab.content}
                </div>
            `;
        });

        html += `</div></div>`;
        container.innerHTML = html;
    }

    attachEvents() {
        document.querySelectorAll('.tab-button').forEach((btn) => {
            btn.addEventListener('click', (e) => {
                const tabIdx = parseInt(e.target.dataset.tab);
                this.switchTab(tabIdx);
            });
        });
    }

    switchTab(idx) {
        this.activeTab = idx;
        document.querySelectorAll('.tab-pane').forEach((pane, i) => {
            pane.classList.toggle('hidden', i !== idx);
            pane.classList.toggle('block', i === idx);
        });
        document.querySelectorAll('.tab-button').forEach((btn, i) => {
            if (i === idx) {
                btn.classList.add('border-brand-blue', 'text-brand-blue');
                btn.classList.remove('border-transparent', 'text-gray-600');
            } else {
                btn.classList.remove('border-brand-blue', 'text-brand-blue');
                btn.classList.add('border-transparent', 'text-gray-600');
            }
        });
    }
}

// ==================== PAGINATION COMPONENT ====================

class Pagination {
    constructor(total, perPage = 10, onPageChange) {
        this.total = total;
        this.perPage = perPage;
        this.currentPage = 1;
        this.totalPages = Math.ceil(total / perPage);
        this.onPageChange = onPageChange;
    }

    render(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;

        let html = `<div class="flex items-center justify-between py-4">`;
        html += `<span class="text-sm text-gray-600">Showing ${(this.currentPage - 1) * this.perPage + 1} to ${Math.min(this.currentPage * this.perPage, this.total)} of ${this.total}</span>`;
        html += `<div class="flex gap-2">`;

        // Previous
        html += `
            <button class="px-3 py-2 rounded-lg border border-gray-300 hover:border-gray-400 transition-colors ${
                this.currentPage === 1 ? 'opacity-50 cursor-not-allowed' : ''
            }" ${this.currentPage === 1 ? 'disabled' : `onclick="window.paginationInstance?.goToPage(${this.currentPage - 1})"`}>
                <i class="bi bi-chevron-left"></i>
            </button>
        `;

        // Page numbers
        for (let i = 1; i <= this.totalPages; i++) {
            if (i === 1 || i === this.totalPages || (i >= this.currentPage - 1 && i <= this.currentPage + 1)) {
                html += `
                    <button class="px-3 py-2 rounded-lg ${
                        i === this.currentPage 
                            ? 'bg-brand-blue text-white' 
                            : 'border border-gray-300 hover:border-gray-400'
                    } transition-colors" onclick="window.paginationInstance?.goToPage(${i})">
                        ${i}
                    </button>
                `;
            } else if (i === 2 || i === this.totalPages - 1) {
                html += `<span class="px-2">...</span>`;
            }
        }

        // Next
        html += `
            <button class="px-3 py-2 rounded-lg border border-gray-300 hover:border-gray-400 transition-colors ${
                this.currentPage === this.totalPages ? 'opacity-50 cursor-not-allowed' : ''
            }" ${this.currentPage === this.totalPages ? 'disabled' : `onclick="window.paginationInstance?.goToPage(${this.currentPage + 1})"`}>
                <i class="bi bi-chevron-right"></i>
            </button>
        `;

        html += `</div></div>`;
        container.innerHTML = html;
    }

    goToPage(page) {
        if (page < 1 || page > this.totalPages) return;
        this.currentPage = page;
        this.onPageChange(page);
        this.render(`pagination-${this.total}`);
    }
}

// ==================== SEARCH FILTER COMPONENT ====================

class SearchFilter {
    constructor(options = {}) {
        this.placeholder = options.placeholder || 'Search...';
        this.onSearch = options.onSearch || null;
        this.debounceTime = options.debounceTime || 300;
        this.debounceTimer = null;
    }

    render(containerId) {
        const container = document.getElementById(containerId);
        const searchId = `search-${containerId}`;

        container.innerHTML = `
            <div class="relative">
                <div class="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400">
                    <i class="bi bi-search"></i>
                </div>
                <input 
                    id="${searchId}" 
                    type="text" 
                    placeholder="${this.placeholder}" 
                    class="input-modern pl-10 w-full"
                />
            </div>
        `;

        const input = document.getElementById(searchId);
        input.addEventListener('input', (e) => {
            clearTimeout(this.debounceTimer);
            this.debounceTimer = setTimeout(() => {
                this.onSearch && this.onSearch(e.target.value);
            }, this.debounceTime);
        });
    }
}

// ==================== TOAST UTILITY ====================

function createToast(message, type = 'info', duration = 4000) {
    const toastId = `toast-${Date.now()}`;
    const colors = {
        success: 'bg-emerald-500',
        error: 'bg-red-500',
        warning: 'bg-yellow-500',
        info: 'bg-blue-500'
    };

    const toast = document.createElement('div');
    toast.id = toastId;
    toast.className = `toast-modern ${colors[type] || colors.info} animate-slide-up`;
    toast.innerHTML = `
        <div class="flex items-center gap-3">
            <i class="bi bi-${
                type === 'success' ? 'check-circle' :
                type === 'error' ? 'exclamation-circle' :
                type === 'warning' ? 'exclamation-triangle' :
                'info-circle'
            } text-xl"></i>
            <span>${message}</span>
            <button onclick="document.getElementById('${toastId}').remove()" class="ml-auto text-white/80 hover:text-white">
                <i class="bi bi-x-lg"></i>
            </button>
        </div>
    `;

    document.getElementById('toastContainer').appendChild(toast);

    if (duration) {
        setTimeout(() => {
            if (toast) {
                toast.style.opacity = '0';
                setTimeout(() => toast.remove(), 300);
            }
        }, duration);
    }

    return toastId;
}

// ==================== EXPORT ====================

window.ModernModal = ModernModal;
window.Dropdown = Dropdown;
window.Tabs = Tabs;
window.Pagination = Pagination;
window.SearchFilter = SearchFilter;
window.createToast = createToast;
window.showConfirm = showConfirm;
