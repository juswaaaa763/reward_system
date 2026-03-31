# Bulk Operations API Documentation

## Overview
The Bulk Operations API provides endpoints for admins to perform batch operations on multiple items (users, events, redemptions) efficiently. All bulk operations are tracked, audited, and can be monitored in real-time.

## Authentication & Permissions
- All endpoints require authentication
- User must have admin privileges (`is_staff=True`)
- Operations are logged with the user who submitted them

## Endpoints

### 1. Create Bulk Operation
**POST** `/api/bulk-operations/`

Submit a new bulk operation to process multiple items.

#### Request Body
```json
{
  "operation_type": "VERIFY_USERS",
  "parameters": {
    "user_ids": [1, 2, 3, 4, 5],
    "note": "Mass verification of pending users"
  }
}
```

#### Response (201 Created)
```json
{
  "id": 1,
  "operation_type": "VERIFY_USERS",
  "status": "PENDING",
  "total_items": 5,
  "processed_items": 0,
  "successful_items": 0,
  "failed_items": 0,
  "progress_percentage": 0,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

#### Operation Types
- `VERIFY_USERS` - Verify pending users
- `REJECT_USERS` - Reject user accounts
- `APPROVE_ATTENDANCE` - Approve event attendance records
- `REJECT_ATTENDANCE` - Reject event attendance records
- `APPROVE_REDEMPTIONS` - Approve reward redemption requests
- `REJECT_REDEMPTIONS` - Reject reward redemption requests
- `CHECK_ACHIEVEMENTS` - Check and unlock achievements for users
- `AWARD_POINTS` - Award bonus points to users
- `UPDATE_VERIFICATIONS` - Update user verification status

---

### 2. List Bulk Operations
**GET** `/api/bulk-operations/`

Retrieve a paginated list of bulk operations with filtering and ordering.

#### Query Parameters
- `status` - Filter by status (PENDING, IN_PROGRESS, COMPLETED, FAILED, CANCELLED, PARTIAL)
- `operation_type` - Filter by operation type
- `ordering` - Order results (-created_at, -updated_at, -progress_percentage, etc.)
- `page` - Page number for pagination
- `page_size` - Items per page (default: 20)

#### Example
```
GET /api/bulk-operations/?status=IN_PROGRESS&operation_type=VERIFY_USERS&ordering=-created_at
```

#### Response (200 OK)
```json
{
  "count": 42,
  "next": "http://api.example.com/api/bulk-operations/?page=2",
  "previous": null,
  "results": [
    {
      "id": 5,
      "operation_type": "VERIFY_USERS",
      "status": "IN_PROGRESS",
      "total_items": 10,
      "processed_items": 7,
      "successful_items": 6,
      "failed_items": 1,
      "progress_percentage": 70,
      "created_at": "2024-01-15T10:30:00Z",
      "updated_at": "2024-01-15T10:35:22Z"
    }
  ]
}
```

---

### 3. Get Bulk Operation Details
**GET** `/api/bulk-operations/{id}/`

Retrieve detailed information about a specific bulk operation including all item logs.

#### Response (200 OK)
```json
{
  "id": 1,
  "operation_type": "VERIFY_USERS",
  "status": "COMPLETED",
  "submitted_by": {
    "id": 1,
    "email": "admin@example.com",
    "first_name": "Admin",
    "last_name": "User"
  },
  "total_items": 5,
  "processed_items": 5,
  "successful_items": 4,
  "failed_items": 1,
  "progress_percentage": 100,
  "started_at": "2024-01-15T10:30:15Z",
  "completed_at": "2024-01-15T10:30:45Z",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:45Z",
  "parameters": {
    "user_ids": [1, 2, 3, 4, 5],
    "note": "Mass verification"
  },
  "result_summary": {
    "verification_count": 4,
    "errors": ["User 3 already verified"]
  },
  "item_logs": [
    {
      "id": 1,
      "item_id": 1,
      "item_identifier": "user_1@example.com",
      "result": "SUCCESS",
      "message": "User verified successfully",
      "processed_at": "2024-01-15T10:30:20Z"
    },
    {
      "id": 2,
      "item_id": 2,
      "item_identifier": "user_2@example.com",
      "result": "SUCCESS",
      "message": "User verified successfully",
      "processed_at": "2024-01-15T10:30:25Z"
    },
    {
      "id": 3,
      "item_id": 3,
      "item_identifier": "user_3@example.com",
      "result": "FAILED",
      "message": "User already verified",
      "processed_at": "2024-01-15T10:30:30Z"
    },
    {
      "id": 4,
      "item_id": 4,
      "item_identifier": "user_4@example.com",
      "result": "SUCCESS",
      "message": "User verified successfully",
      "processed_at": "2024-01-15T10:30:35Z"
    },
    {
      "id": 5,
      "item_id": 5,
      "item_identifier": "user_5@example.com",
      "result": "SUCCESS",
      "message": "User verified successfully",
      "processed_at": "2024-01-15T10:30:40Z"
    }
  ]
}
```

---

### 4. Cancel Bulk Operation
**POST** `/api/bulk-operations/{id}/cancel/`

Cancel a pending or in-progress bulk operation.

#### Response (200 OK)
```json
{
  "id": 1,
  "status": "CANCELLED",
  "message": "Operation cancelled successfully"
}
```

#### Error Cases
- **400 Bad Request** - Operation cannot be cancelled (already completed or failed)
- **404 Not Found** - Operation not found

---

### 5. Retry Failed Operation
**POST** `/api/bulk-operations/{id}/retry/`

Retry a failed bulk operation. Creates a new operation with the same parameters.

#### Response (201 Created)
```json
{
  "id": 2,
  "operation_type": "VERIFY_USERS",
  "status": "PENDING",
  "total_items": 1,
  "created_at": "2024-01-15T10:40:00Z",
  "message": "Created retry operation for failed items"
}
```

---

### 6. Get Operation Progress (WebSocket)
**WS** `/ws/bulk-operations/{id}/progress/`

Real-time progress updates via WebSocket for a specific bulk operation.

#### WebSocket Messages
Progress updates are sent as JSON messages:
```json
{
  "type": "progress",
  "data": {
    "processed_items": 7,
    "successful_items": 6,
    "failed_items": 1,
    "progress_percentage": 70,
    "updated_at": "2024-01-15T10:35:22Z"
  }
}
```

Completion message:
```json
{
  "type": "completed",
  "data": {
    "status": "COMPLETED",
    "total_items": 10,
    "successful_items": 9,
    "failed_items": 1,
    "completed_at": "2024-01-15T10:35:30Z"
  }
}
```

---

## Status Workflow

```
PENDING → IN_PROGRESS → COMPLETED
        ↘               ↗
          PARTIAL / FAILED / CANCELLED
```

### Status Descriptions
- **PENDING** - Operation created, waiting to start
- **IN_PROGRESS** - Operation is currently processing items
- **COMPLETED** - All items processed successfully
- **PARTIAL** - Some items processed, some failed
- **FAILED** - Operation failed or was not able to start
- **CANCELLED** - Operation was cancelled by admin

---

## Example Use Cases

### Example 1: Verify Multiple Users
```bash
curl -X POST http://localhost:8000/api/bulk-operations/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "operation_type": "VERIFY_USERS",
    "parameters": {
      "user_ids": [1, 2, 3, 4, 5],
      "note": "Verified during community event registration"
    }
  }'
```

### Example 2: Approve Multiple Attendance Records
```bash
curl -X POST http://localhost:8000/api/bulk-operations/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "operation_type": "APPROVE_ATTENDANCE",
    "parameters": {
      "attendance_ids": [10, 11, 12, 13],
      "event_id": 5,
      "note": "QR codes verified manually"
    }
  }'
```

### Example 3: Award Bonus Points
```bash
curl -X POST http://localhost:8000/api/bulk-operations/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "operation_type": "AWARD_POINTS",
    "parameters": {
      "user_ids": [1, 2, 3],
      "points": 50,
      "reason": "Participation in community cleanup"
    }
  }'
```

---

## Error Responses

### 400 Bad Request
```json
{
  "operation_type": ["Invalid operation type"],
  "parameters": ["This field is required"]
}
```

### 401 Unauthorized
```json
{
  "detail": "Authentication credentials were not provided."
}
```

### 403 Forbidden
```json
{
  "detail": "You do not have permission to perform this action."
}
```

### 404 Not Found
```json
{
  "detail": "Not found."
}
```

---

## Performance Notes

- Bulk operations process items asynchronously in the background
- Large operations (1000+ items) are processed in batches
- Progress updates are pushed via WebSocket in real-time
- Database indexes on `status`, `operation_type`, and `created_at` ensure query performance
- Use `page_size` parameter to limit response size for list operations

---

## Audit Trail

All bulk operations are logged with:
- Who submitted the operation (admin user)
- When it was created
- What parameters were used
- Real-time progress updates
- Individual item results and error messages
- When it was completed

This audit trail is visible in the Django Admin interface under "Bulk Operations" and "Bulk Operation Logs".

---

## Rate Limiting

- Admins can submit up to 50 bulk operations per hour
- Each operation can process up to 10,000 items
- WebSocket connections are limited to 1 per operation per user

