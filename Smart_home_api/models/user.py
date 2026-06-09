import enum
from sqlalchemy import String, Enum, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class UserRole(enum.Enum):
    admin = "admin"
    user = "user"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False, default=UserRole.user)
    password: Mapped[str] = mapped_column(String, nullable=False)

    devices: Mapped[list["Device"]] = relationship("Device", back_populates="owner")
    scenarios: Mapped[list["Scenario"]] = relationship("Scenario", back_populates="owner")
