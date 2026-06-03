"""One-time seed script to create the first platform admin user.

Usage:
    python backend/scripts/create_admin.py --email your@email.com --password yourpassword

In production, the --confirm flag is required:
    python backend/scripts/create_admin.py --email you@co.com --password pw --confirm
"""

import argparse
import asyncio
import sys
import uuid

from sqlalchemy import select

sys.path.insert(0, ".")

from app.config import Settings
from app.core.auth import hash_password
from app.core.enums import OperationalMode, TenantPlan, UserRole
from app.db.session import get_session
from app.models.tenant import Tenant
from app.models.user import User


async def create_admin(email: str, password: str, confirm: bool) -> None:
    settings = Settings()
    if settings.app_env == "production" and not confirm:
        print("ERROR: Pass --confirm to run this in production.")
        sys.exit(1)

    async with get_session(tenant_id=None) as db:
        # Check if email already exists
        existing = await db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none() is not None:
            print(f"User {email} already exists. Nothing created.")
            return

        # Create "Platform Admin" tenant if none exists
        tenants_result = await db.execute(select(Tenant).where(Tenant.name == "Platform Admin"))
        tenant = tenants_result.scalar_one_or_none()
        if tenant is None:
            tenant = Tenant(
                id=uuid.uuid4(),
                name="Platform Admin",
                plan=TenantPlan.ENTERPRISE,
                operational_mode=OperationalMode.AUTONOMOUS,
                confidence_threshold=0.0,
                settings={},
            )
            db.add(tenant)
            await db.flush()
            print(f"Created tenant 'Platform Admin' ({tenant.id})")

        user = User(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            email=email,
            role=UserRole.ADMIN,
            password_hash=hash_password(password),
            is_active=True,
        )
        db.add(user)
        await db.flush()
        print(f"Created admin user {email} ({user.id}) in tenant {tenant.id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the first platform admin user.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--confirm", action="store_true", default=False)
    args = parser.parse_args()
    asyncio.run(create_admin(args.email, args.password, args.confirm))


if __name__ == "__main__":
    main()
