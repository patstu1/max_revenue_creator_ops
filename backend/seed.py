import asyncio
import uuid

from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.role import Role
from app.models.user import User
from app.services.auth_service import hash_password
from app.services.content_generation import _upsert_default_taxonomy
from app.services.feature_flags import apply_max_revenue_profile, initialize_flags
from app.seeds.revenue_os_playbook import seed_revenue_os_playbook

ROLES = [
    {
        "name": "owner",
        "description": "Full system access",
        "permissions": {"all": True},
    },
    {
        "name": "admin",
        "description": "Administrative access",
        "permissions": {
            "manage_users": True,
            "manage_settings": True,
            "manage_content": True,
            "manage_accounts": True,
            "view_analytics": True,
        },
    },
    {
        "name": "operator",
        "description": "Day-to-day operations",
        "permissions": {
            "manage_content": True,
            "manage_accounts": True,
            "view_analytics": True,
        },
    },
    {
        "name": "viewer",
        "description": "Read-only access",
        "permissions": {"view_analytics": True},
    },
]

OWNER_EMAIL = "owner@creatorops.local"
OWNER_USERNAME = "owner"
OWNER_PASSWORD = "owner1234!"
OWNER_FULLNAME = "System Owner"


async def seed():
    async with AsyncSessionLocal() as session:
        for role_data in ROLES:
            existing = await session.execute(
                select(Role).where(Role.name == role_data["name"])
            )
            if existing.scalar_one_or_none() is None:
                role = Role(id=uuid.uuid4(), **role_data)
                session.add(role)
                print(f"  Created role: {role_data['name']}")
            else:
                print(f"  Role exists: {role_data['name']}")

        await session.commit()

        result = await session.execute(select(Role).where(Role.name == "owner"))
        owner_role = result.scalar_one()

        existing_user = await session.execute(
            select(User).where(User.email == OWNER_EMAIL)
        )
        if existing_user.scalar_one_or_none() is None:
            user = User(
                id=uuid.uuid4(),
                email=OWNER_EMAIL,
                username=OWNER_USERNAME,
                hashed_password=hash_password(OWNER_PASSWORD),
                full_name=OWNER_FULLNAME,
                is_active=True,
                role_id=owner_role.id,
            )
            session.add(user)
            await session.commit()
            print(f"  Created owner: {OWNER_EMAIL}")
        else:
            print(f"  Owner exists: {OWNER_EMAIL}")

        await _upsert_default_taxonomy(session)
        print("  Ensured default platforms + niches (incl. Celebrity Gossip, Luxury Designer Goods).")

        ro = await seed_revenue_os_playbook(session)
        print(f"  Revenue OS playbook: niches +{ro['niches']} offers +{ro['offers']} funnels +{ro['funnels']} products +{ro['products']}")

        init_n = await initialize_flags(session)
        max_n = await apply_max_revenue_profile(session)
        await session.commit()
        print(f"  Feature flags: initialized {init_n} missing; max-revenue profile applied ({max_n} flags on).")

    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(seed())
