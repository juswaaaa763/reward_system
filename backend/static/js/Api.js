// API Configuration
const API_BASE_URL = '/api';

// Get auth token
function getAuthToken() {
    return localStorage.getItem('access_token');
}

// Get auth headers
function getAuthHeaders() {
    const token = getAuthToken();
    return {
        'Content-Type': 'application/json',
        'Authorization': token ? `Bearer ${token}` : ''
    };
}

// API Request wrapper
async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE_URL}${endpoint}`;
    const headers = {
        ...getAuthHeaders(),
        ...options.headers
    };
    
    try {
        const response = await fetch(url, {
            ...options,
            headers
        });

        if (response.status === 401) {
            // Token expired or unauthorized
            console.warn('Authentication failed - token may be expired');
            
            // Clear expired token from localStorage
            localStorage.removeItem('access_token');
            localStorage.removeItem('refresh_token');
            localStorage.removeItem('user_role');
            
            // Redirect to login page
            window.location.href = '/login/';
            
            return { ok: false, status: 401, data: { error: 'Unauthorized' } };
        }

        // Handle responses with no content (like 204 No Content)
        let data = null;
        if (response.status !== 204 && response.headers.get('content-length') !== '0') {
            const contentType = response.headers.get('content-type');
            if (contentType && contentType.includes('application/json')) {
                data = await response.json();
            }
        }

        return { ok: response.ok, status: response.status, data };
    } catch (error) {
        console.error('API Error:', error);
        return { ok: false, error: error.message };
    }
}

// Auth API
const AuthAPI = {
    login: async (email, password) => {
        return await apiRequest('/auth/login/', {
            method: 'POST',
            body: JSON.stringify({ email, password })
        });
    },
    
    register: async (userData) => {
        return await apiRequest('/auth/register/', {
            method: 'POST',
            body: JSON.stringify(userData)
        });
    },
    
    getProfile: async () => {
        return await apiRequest('/auth/profile/');
    },
    
    updateProfile: async (userData) => {
        return await apiRequest('/auth/profile/', {
            method: 'PUT',
            body: JSON.stringify(userData)
        });
    }
};

// Events API
const EventsAPI = {
    getAll: async (params = {}) => {
        console.log("API JS - EventsAPI.getAll called");
        console.log("GETTING ALL EVENTS...");
        const queryString = new URLSearchParams(params).toString();
        console.log("Query String: " + (queryString ? queryString : 'none'));
        return await apiRequest(`/events/?${queryString}`);
    },
    
    getById: async (id) => {
        return await apiRequest(`/events/${id}/`);
    },
    
    create: async (eventData) => {
        return await apiRequest('/events/', {
            method: 'POST',
            body: JSON.stringify(eventData)
        });
    },
    
    update: async (id, eventData) => {
        return await apiRequest(`/events/${id}/`, {
            method: 'PUT',
            body: JSON.stringify(eventData)
        });
    },
    
    delete: async (id) => {
        return await apiRequest(`/events/${id}/`, {
            method: 'DELETE'
        });
    },
    
    generateQR: async (id, regenerate = false) => {
        return await apiRequest(`/events/${id}/generate-qr/`, {
            method: 'POST',
            body: JSON.stringify({ regenerate })
        });
    },
    
    scan: async (scanData) => {
        return await apiRequest('/events/scan/', {
            method: 'POST',
            body: JSON.stringify(scanData)
        });
    },
    
    getMyAttendance: async () => {
        return await apiRequest('/events/my-attendance/');
    },
    
    getEventAttendance: async (eventId) => {
        return await apiRequest(`/events/${eventId}/attendance/`);
    },
    
    getStats: async (eventId) => {
        return await apiRequest(`/events/${eventId}/stats/`);
    },

    getTotalPoints: async () => {
        return await apiRequest('/events/total-points/');
    },
    
    verifyAttendance: async (attendanceId, action, notes = '') => {
        return await apiRequest(`/events/attendance/${attendanceId}/verify/`, {
            method: 'POST',
            body: JSON.stringify({ action, notes })
        });
    }
};

// Users API
const UsersAPI = {
    getAll: async (params = {}) => {
        const queryString = new URLSearchParams(params).toString();
        return await apiRequest(`/users/?${queryString}`);
    },
    
    getById: async (id) => {
        return await apiRequest(`/users/${id}/`);
    },
    
    getPending: async () => {
        return await apiRequest('/users/pending/');
    },


    
    verify: async (userId, status, notes = '') => {
        return await apiRequest(`/users/${userId}/verify/`, {
            method: 'PUT',
            body: JSON.stringify({
                verification_status: status,
                verification_notes: notes
            })
        });
    },
    
    createStaff: async (staffData) => {
        return await apiRequest('/users/staff/create/', {
            method: 'POST',
            body: JSON.stringify(staffData)
        });
    }
};

// Items API
const ItemsAPI = {
    baseUrl: '/items/',
    
    getAll: async (urlOrParams) => {
        if (typeof urlOrParams === 'string') {
            return await apiRequest(urlOrParams);
        }
        const queryString = new URLSearchParams(urlOrParams).toString();
        return await apiRequest(`/items/?${queryString}`);
    },
    
    getById: async (id) => {
        return await apiRequest(`/items/${id}/`);
    },
    
    create: async (itemData) => {
        return await apiRequest('/items/', {
            method: 'POST',
            body: JSON.stringify(itemData)
        });
    },
    
    update: async (id, itemData) => {
        return await apiRequest(`/items/${id}/`, {
            method: 'PUT',
            body: JSON.stringify(itemData)
        });
    },
    
    delete: async (id) => {
        return await apiRequest(`/items/${id}/`, {
            method: 'DELETE'
        });
    }
};

// Redemptions API
const RedemptionsAPI = {
    getAll: async (params = {}) => {
        const queryString = new URLSearchParams(params).toString();
        return await apiRequest(`/redemptions/?${queryString}`);
    },
    
    getMyRedemptions: async () => {
        return await apiRequest('/redemptions/my_redemptions/');
    },
    
    create: async (data) => {
        return await apiRequest('/redemptions/', {
            method: 'POST',
            body: JSON.stringify(data)
        });
    },
    
    updateStatus: async (id, status, notes = '') => {
        return await apiRequest(`/redemptions/${id}/update_status/`, {
            method: 'POST',
            body: JSON.stringify({ status, admin_notes: notes })
        });
    },

    getStats: async () => {
        return await apiRequest('/redemptions/stats/');
    }
};

// Achievements API
const AchievementsAPI = {
    getAll: async (params = {}) => {
        const queryString = new URLSearchParams(params).toString();
        return await apiRequest(`/achievements/?${queryString}`);
    },
    
    getMyAchievements: async () => {
        return await apiRequest('/achievements/my_achievements/');
    },
    
    getProgress: async () => {
        return await apiRequest('/achievements/my_progress/');
    }
};

// Streak API
const StreakAPI = {
    getMyStreak: async () => {
        return await apiRequest('/streak/');
    }
};