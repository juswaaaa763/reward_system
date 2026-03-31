# Community Reward System - Backend

A Django REST Framework application for managing community rewards, gamification, and citizen engagement.

## Architecture

The system is organized into 5 main Django apps:

- **accounts**: User authentication, roles (Admin/Staff/Citizen), and verification workflows
- **events**: Event creation, QR-based attendance scanning, and point awards
- **rewards**: Redemption item management and citizen redemptions (with approval workflows)
- **notifications**: FCM push notifications, preferences, and notification delivery
- **gamification**: Achievements, leaderboards, and streaks

## Setup & Installation

### 1. Prerequisites

- Python 3.9+
- Django 4.2.7
- Django REST Framework 3.14.0
- PostgreSQL (recommended for production) or SQLite (default for dev)

### 2. Create a Virtual Environment

```bash
python -m venv venv
source venv/Scripts/activate   # On Windows
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env` and fill in required values:

```bash
cp .env.example .env
```

**Critical settings for production (`DEBUG=False`)**:

```env
SECRET_KEY=your-secure-secret-key-here
DEBUG=False
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
CORS_ALLOWED_ORIGINS=https://yourdomain.com,https://app.yourdomain.com
CORS_ALLOW_ALL_ORIGINS=False
CORS_ALLOW_CREDENTIALS=True

DATABASE_URL=postgres://user:password@localhost:5432/community_reward_system

FIREBASE_CREDENTIALS_PATH=/path/to/firebase-credentials.json
```

**Settings for development (`DEBUG=True`)**:

```env
SECRET_KEY=django-insecure-dev-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8080
CORS_ALLOW_ALL_ORIGINS=True
```

### 5. Run Migrations

```bash
python manage.py makemigrations
python manage.py migrate
```

### 6. Create a Superuser

```bash
python manage.py createsuperuser
```

### 7. Run the Development Server

```bash
python manage.py runserver
```

The API will be available at `http://localhost:8000/api/`

## Testing

### Run All Tests

```bash
python manage.py test
```

### Run Tests for Specific Apps

```bash
python manage.py test accounts        # Authentication & user management
python manage.py test events          # Event & QR scanning
python manage.py test rewards         # Redemption workflows
python manage.py test notifications   # (Currently no tests)
python manage.py test gamification    # (Currently no tests)
```

### Test Coverage

Current test coverage includes:

- ✅ **accounts**: User registration, login, profile, staff creation
- ✅ **events**: QR signature validation
- ✅ **rewards**: Redemption creation, admin approval/rejection, point refunds
- ⏳ **gamification**: Leaderboards, achievements, streaks (needs coverage)
- ⏳ **notifications**: FCM registration, notification dispatch (needs coverage)

## API Endpoints

### Authentication

```
POST   /api/auth/register/           - Register new citizen
POST   /api/auth/login/              - Login and get tokens
POST   /api/auth/logout/             - Logout (blacklist token)
GET    /api/auth/profile/            - Get current user profile
```

### Events

```
GET    /api/events/                  - List all events
POST   /api/events/                  - Create event (Admin/Staff only)
GET    /api/events/{id}/             - Get event details
POST   /api/events/{id}/generate-qr/ - Generate QR code
POST   /api/events/scan/             - Scan QR code (submit attendance)
GET    /api/events/my-attendance/    - Get citizen's attendance history
```

### Rewards

```
GET    /api/items/                   - List reward items
POST   /api/items/                   - Create item (Admin/Staff only)
POST   /api/redemptions/             - Create redemption request
GET    /api/redemptions/my_redemptions/ - Get citizen's redemptions
POST   /api/redemptions/{id}/process/ - Approve/reject/claim (Admin/Staff only)
```

### Notifications

```
POST   /api/tokens/register/         - Register FCM token
GET    /api/notifications/           - Get user's notifications
POST   /api/notifications/{id}/mark_read/ - Mark notification as read
```

## Deployment

### Production Checklist

1. **Security**
   - [ ] Set `DEBUG=False`
   - [ ] Generate a strong `SECRET_KEY` (use `django.core.management.utils.get_random_secret_key()`)
   - [ ] Set explicit `ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS`
   - [ ] Use HTTPS in production
   - [ ] Verify `CORS_ALLOW_ALL_ORIGINS=False`

2. **Database**
   - [ ] Migrate to PostgreSQL or MySQL for production
   - [ ] Run migrations: `python manage.py migrate`
   - [ ] Set up regular backups

3. **Firebase**
   - [ ] Download Firebase service account JSON from Firebase Console
   - [ ] Set `FIREBASE_CREDENTIALS_PATH` to the credentials file
   - [ ] Verify FCM token validation

4. **Static & Media Files**
   - [ ] Collect static files: `python manage.py collectstatic --noinput`
   - [ ] Configure S3 or similar for media uploads in production
   - [ ] Serve media files via CDN if possible

5. **Monitoring**
   - [ ] Enable logging to file/service
   - [ ] Set up error tracking (e.g., Sentry)
   - [ ] Monitor database performance

### Deploy with Docker (Optional)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python manage.py collectstatic --noinput
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
```

## Key Design Decisions

### 1. QR Code Security

- QR codes are signed with HMAC-SHA256 using `QR_SECRET_KEY`
- Signatures include the event UUID and a timestamp
- QR codes expire after `QR_CODE_EXPIRY_HOURS` (default: 24)
- Scans must occur within `SCAN_VALIDITY_WINDOW_MINUTES` after event ends (default: 30)

### 2. Redemption Workflow

1. Citizen creates redemption request → points are immediately deducted
2. Admin/Staff can approve (item reserved) or reject (points refunded)
3. Citizen claims approved redemption at municipal hall (via QR code)
4. Final status: CLAIMED (or REJECTED/CANCELLED if refused)

### 3. Permission Model

- **Admin**: Full access; can create events, manage users, approve redemptions
- **Staff**: Can create events, verify attendances, process redemptions
- **Citizen**: Can only view own data; attend events; request redemptions

### 4. Gamification

- Points are awarded on attendance verification (can be automatic or manual)
- Achievements unlock when criteria are met (e.g., 100 points earned)
- Leaderboards are calculated in real-time (can be cached for large datasets)

## Common Issues & Troubleshooting

### Firebase Credentials Not Found

```
[WARNING] Firebase credentials not found.
Expected path: /path/to/firebase-credentials.json
```

**Solution**: Set `FIREBASE_CREDENTIALS_PATH` in `.env` pointing to your Firebase service account JSON file.

### Timezone Issues

The project is configured for timezone-aware datetimes. Ensure `USE_TZ=True` in settings.

### QR Code Expiry

If QR codes are expiring too quickly, increase `QR_CODE_EXPIRY_HOURS` in `.env`:

```env
QR_CODE_EXPIRY_HOURS=48
```

### CORS Errors

If frontend requests fail with CORS errors, verify:

1. `CORS_ALLOWED_ORIGINS` includes your frontend URL
2. `CORS_ALLOW_ALL_ORIGINS=True` only for development
3. Frontend is using correct port/protocol

## Contributing

1. Create a new branch: `git checkout -b feature/your-feature`
2. Write tests for new features
3. Run tests: `python manage.py test`
4. Commit and push: `git push origin feature/your-feature`
5. Open a pull request

## Future Enhancements

- [ ] Add comprehensive test coverage for gamification and notifications
- [ ] Implement caching for leaderboards (Redis)
- [ ] Add batch operations for admin bulk actions
- [ ] Support multiple reward catalogs per season
- [ ] Mobile app push notification analytics
- [ ] Automated redemption expiry workflow
- [ ] Multi-language support for notifications
