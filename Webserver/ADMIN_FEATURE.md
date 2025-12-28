# Admin Feature (Smart Home)

This project now supports a separate **Admin account type** (`is_admin: true`) and an **Admin Dashboard** UI for assigning existing users to homes.

## What was added

### Backend (FastAPI)
Admin-only API routes:
- `GET /admin/users?q=...` — list/search users
- `GET /admin/homes` — list homes
- `GET /admin/homes/{home_id}/members` — list members for a home
- `POST /admin/homes/{home_id}/members` — assign user to home
- `DELETE /admin/homes/{home_id}/members/{user_id}` — remove user from home

Firestore membership model (already consistent with repo):
- `homes/{homeId}/members/{userId}` with `{ user_id, role, created_at }`

Authorization:
- Requires a valid JWT
- Requires `current_user.is_admin == true` (else `403 Admin access required`)

### Frontend (React)
- New route: `/admin`
- Route is protected by `AdminRoute` (non-admins are redirected to `/dashboard`)
- Page: `AdminDashboard` (search users, list homes, assign/remove memberships)

## Create the first admin account (safe)

A CLI script was added so you can create/update an admin user without exposing credentials in code.

### Command

PowerShell:
```powershell
cd "e:\IoT Project\Webserver\smart-home-be"
python scripts/create_admin_user.py --email admin@example.com --username admin --password "ChangeMe123!"
```

- If the email already exists, the script updates that user and sets `is_admin=true`.
- Password is stored hashed.

### Store credentials securely
- Use a strong password.
- Store admin credentials in a password manager or secure secret store.
- Do **not** commit real credentials.

## Using the Admin Dashboard

1. Log in via the normal login page.
2. If your account has `is_admin=true`, you can navigate to:
   - `http://localhost:5173/admin`
3. Select a home, select a user, select a role (`owner/admin/member/guest`), then click **Assign**.
4. Select a home to view current assignments and remove memberships.

## Common error messages
- `Admin access required` → you are logged in but not an admin
- `User not found` → invalid `user_id`
- `Home not found` → invalid `home_id`
- `User is already a member of this home` → duplicate assignment

