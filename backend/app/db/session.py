import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria

from app.config import Settings
from app.models.base import TenantScopedMixin

settings = Settings()

engine = create_async_engine(
    settings.database_url,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    echo=settings.app_env == "development",
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@event.listens_for(Session, "do_orm_execute")
def _apply_tenant_filter(execute_state: ORMExecuteState) -> None:
    """Inject tenant_id WHERE clause into every SELECT on TenantScopedMixin tables.

    Callers set tenant_id via: async with get_session(tenant_id) as session: ...
    Seed scripts and admin workers pass tenant_id=None to bypass the filter.
    """
    if not execute_state.is_select:
        return
    tenant_id: uuid.UUID | None = execute_state.session.info.get("tenant_id")
    if tenant_id is None:
        return
    criteria = with_loader_criteria(
        TenantScopedMixin,
        lambda cls: cls.tenant_id == tenant_id,  # noqa: B023
        include_aliases=True,
    )
    execute_state.user_defined_options = (  # type: ignore[misc]
        *execute_state.user_defined_options,
        criteria,  # type: ignore[arg-type]
    )


@asynccontextmanager
async def get_session(
    tenant_id: uuid.UUID | None = None,
) -> AsyncGenerator[AsyncSession, None]:
    """Async context manager yielding a session with tenant isolation applied.

    Pass tenant_id=None only for seed scripts, migrations, and internal workers.
    """
    async with AsyncSessionLocal() as session:
        session.info["tenant_id"] = tenant_id
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
