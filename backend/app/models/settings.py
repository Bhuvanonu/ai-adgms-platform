"""SystemSetting ORM model."""

from typing import Any, Dict, Optional

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import JSONVariant, TimestampMixin


class SystemSetting(Base, TimestampMixin):
    """Institution-wide configurable settings (college info, logo, academic defaults)."""

    __tablename__ = "system_settings"
    __table_args__ = (
        CheckConstraint(
            "category IN ('general','institution','academic','security','ai','export')",
            name="ck_system_settings_category",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    value_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=True)
    category: Mapped[str] = mapped_column(
        String(60), default="general", server_default=text("'general'"), nullable=False, index=True
    )
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_public: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    def __repr__(self) -> str:
        return f"<SystemSetting key={self.key!r} category={self.category!r}>"
