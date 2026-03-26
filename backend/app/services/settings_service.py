import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_setting import SystemSetting
from app.services import settings_crypto

MASK_CHAR = "\u2022"
MASK_LENGTH = 8
VISIBLE_TAIL = 4


def mask_secret_value(value: dict) -> dict:
    if not isinstance(value, dict):
        return value
    masked = {}
    for k, v in value.items():
        if isinstance(v, str):
            if len(v) > VISIBLE_TAIL:
                masked[k] = MASK_CHAR * MASK_LENGTH + v[-VISIBLE_TAIL:]
            else:
                masked[k] = MASK_CHAR * MASK_LENGTH
        else:
            masked[k] = v
    return masked


def get_effective_value(setting: SystemSetting) -> dict:
    """Return decrypted JSON for secrets; plain `value` for non-secrets."""
    if setting.encrypted_value:
        try:
            return settings_crypto.decrypt_json_payload(setting.encrypted_value)
        except Exception:
            return {}
    # Legacy plaintext secret rows (pre-migration)
    if setting.is_secret and isinstance(setting.value, dict) and not setting.value.get("_encrypted"):
        return dict(setting.value)
    if isinstance(setting.value, dict) and setting.value.get("_encrypted") is True:
        return {}
    return setting.value if isinstance(setting.value, dict) else {}


def setting_to_dict(setting: SystemSetting, hide_secrets: bool = True) -> dict:
    eff = get_effective_value(setting)
    if setting.is_secret and hide_secrets:
        value = mask_secret_value(eff)
    else:
        value = eff
    return {
        "id": setting.id,
        "key": setting.key,
        "value": value,
        "category": setting.category,
        "description": setting.description,
        "is_secret": setting.is_secret,
        "created_at": setting.created_at,
        "updated_at": setting.updated_at,
    }


def _apply_secret_payload(setting: SystemSetting, plain: dict) -> None:
    setting.encrypted_value = settings_crypto.encrypt_json_payload(plain)
    setting.value = {"_encrypted": True}


def _clear_secret_payload(setting: SystemSetting, plain: dict) -> None:
    setting.encrypted_value = None
    setting.value = plain


def _persist_setting_value(
    setting: SystemSetting,
    value: dict,
    *,
    is_secret: bool,
) -> None:
    """Write value + encrypted_value based on is_secret and masked UI payloads."""
    if is_secret and _is_masked(value):
        return
    if is_secret:
        _apply_secret_payload(setting, value)
    else:
        _clear_secret_payload(setting, value)


async def get_all_settings(
    session: AsyncSession,
    category: str | None = None,
    page: int = 1,
    per_page: int = 50,
) -> tuple[list[SystemSetting], int]:
    count_stmt = select(func.count(SystemSetting.id))
    data_stmt = select(SystemSetting).order_by(SystemSetting.category, SystemSetting.key)

    if category:
        count_stmt = count_stmt.where(SystemSetting.category == category)
        data_stmt = data_stmt.where(SystemSetting.category == category)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    data_stmt = data_stmt.offset(offset).limit(per_page)
    result = await session.execute(data_stmt)
    return result.scalars().all(), total


async def get_setting_by_key(session: AsyncSession, key: str) -> SystemSetting | None:
    stmt = select(SystemSetting).where(SystemSetting.key == key)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_setting_by_id(session: AsyncSession, setting_id: uuid.UUID) -> SystemSetting | None:
    stmt = select(SystemSetting).where(SystemSetting.id == setting_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_raw_value(session: AsyncSession, key: str):
    setting = await get_setting_by_key(session, key)
    if setting is None:
        return None
    return get_effective_value(setting)


async def upsert_setting(
    session: AsyncSession,
    key: str,
    value: dict,
    category: str = "general",
    description: str | None = None,
    is_secret: bool = False,
) -> SystemSetting:
    existing = await get_setting_by_key(session, key)
    if existing:
        if not (is_secret and _is_masked(value)):
            _persist_setting_value(existing, value, is_secret=is_secret)
        existing.category = category
        if description is not None:
            existing.description = description
        existing.is_secret = is_secret
        await session.commit()
        await session.refresh(existing)
        return existing

    new_row = SystemSetting(
        key=key,
        value={},
        encrypted_value=None,
        category=category,
        description=description,
        is_secret=is_secret,
    )
    if is_secret:
        _persist_setting_value(new_row, value, is_secret=True)
    else:
        new_row.value = value
    session.add(new_row)
    await session.commit()
    await session.refresh(new_row)
    return new_row


async def update_setting_record(
    session: AsyncSession,
    setting: SystemSetting,
    *,
    value: dict | None = None,
    category: str | None = None,
    description: str | None = None,
    is_secret: bool | None = None,
) -> SystemSetting:
    """PUT /settings/{id} — handles encrypted secrets and masked no-op updates."""
    final_secret = setting.is_secret if is_secret is None else is_secret

    if value is not None:
        if final_secret and _is_masked(value):
            pass
        else:
            _persist_setting_value(setting, value, is_secret=final_secret)
    elif is_secret is not None and is_secret != setting.is_secret:
        plain = get_effective_value(setting)
        if is_secret:
            _apply_secret_payload(setting, plain)
        else:
            _clear_secret_payload(setting, plain)
        setting.is_secret = is_secret
    elif is_secret is not None:
        setting.is_secret = is_secret

    if category is not None:
        setting.category = category
    if description is not None:
        setting.description = description

    await session.commit()
    await session.refresh(setting)
    return setting


async def delete_setting_by_id(session: AsyncSession, setting_id: uuid.UUID) -> bool:
    stmt = delete(SystemSetting).where(SystemSetting.id == setting_id)
    result = await session.execute(stmt)
    await session.commit()
    return result.rowcount > 0


async def delete_setting_by_key(session: AsyncSession, key: str) -> bool:
    stmt = delete(SystemSetting).where(SystemSetting.key == key)
    result = await session.execute(stmt)
    await session.commit()
    return result.rowcount > 0


def _is_masked(value: dict) -> bool:
    if not isinstance(value, dict):
        return False
    for v in value.values():
        if isinstance(v, str) and MASK_CHAR in v:
            return True
    return False
