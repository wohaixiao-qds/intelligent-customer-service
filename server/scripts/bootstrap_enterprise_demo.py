from __future__ import annotations

from app.db.session import SessionLocal
from app.services.auth_service import ensure_default_enterprise


def main() -> None:
    with SessionLocal() as db:
        tenant, user, membership = ensure_default_enterprise(db)
        tenant_slug = tenant.slug
        admin_email = user.email
        role = membership.role

    print("Enterprise bootstrap ready.")
    print(f"tenant_slug={tenant_slug}")
    print(f"admin_email={admin_email}")
    print("admin_password=Admin@123456")
    print(f"role={role}")


if __name__ == "__main__":
    main()
