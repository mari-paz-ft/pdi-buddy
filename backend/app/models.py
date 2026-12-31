from datetime import date, datetime, timezone

from sqlalchemy import ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Job(Base):
    """Cargo."""
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    levels: Mapped[list["Level"]] = relationship(back_populates="job", order_by="Level.rank")
    competencies: Mapped[list["Competency"]] = relationship(back_populates="job", order_by="Competency.id")


class Level(Base):
    """Senioridade dentro de um cargo; rank maior = mais sênior."""
    __tablename__ = "levels"
    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"))
    name: Mapped[str]
    rank: Mapped[int]
    job: Mapped[Job] = relationship(back_populates="levels")
    rubrics: Mapped[list["Rubric"]] = relationship(back_populates="level", order_by="Rubric.competency_id")


class Competency(Base):
    __tablename__ = "competencies"
    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id"))
    name: Mapped[str]
    job: Mapped[Job] = relationship(back_populates="competencies")


class Rubric(Base):
    """O que se espera de uma competência em uma senioridade."""
    __tablename__ = "rubrics"
    __table_args__ = (UniqueConstraint("level_id", "competency_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    level_id: Mapped[int] = mapped_column(ForeignKey("levels.id"))
    competency_id: Mapped[int] = mapped_column(ForeignKey("competencies.id"))
    description: Mapped[str] = mapped_column(Text)
    min_score: Mapped[float] = mapped_column(default=3.5)
    level: Mapped[Level] = relationship(back_populates="rubrics")
    competency: Mapped[Competency] = relationship()
    questions: Mapped[list["Question"]] = relationship(cascade="all, delete-orphan", order_by="Question.id")


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    rubric_id: Mapped[int] = mapped_column(ForeignKey("rubrics.id"))
    text: Mapped[str] = mapped_column(Text)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str]  # colaborador | gestor | rh
    area: Mapped[str]
    manager_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    level_id: Mapped[int | None] = mapped_column(ForeignKey("levels.id"))
    level: Mapped[Level | None] = relationship()


class Assessment(Base):
    """Um ciclo de avaliação e o PDI que nasce dele."""
    __tablename__ = "assessments"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    job_name: Mapped[str]
    level_name: Mapped[str]
    next_level_name: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="autoavaliacao")  # autoavaliacao | gestor | concluida
    pdi_status: Mapped[str] = mapped_column(default="rascunho")  # rascunho | aprovado
    created_at: Mapped[datetime] = mapped_column(default=now)
    user: Mapped[User] = relationship()
    items: Mapped[list["Item"]] = relationship(order_by="Item.id")
    goals: Mapped[list["Goal"]] = relationship(order_by="Goal.id")
    comments: Mapped[list["Comment"]] = relationship(order_by="Comment.id")


class Item(Base):
    """Cópia da questão e da rubrica: editar a rubrica depois não altera avaliações abertas."""
    __tablename__ = "items"
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"))
    competency: Mapped[str]
    rubric: Mapped[str] = mapped_column(Text)
    next_rubric: Mapped[str | None] = mapped_column(Text)
    min_score: Mapped[float]
    question: Mapped[str] = mapped_column(Text)
    self_score: Mapped[int | None]
    manager_score: Mapped[int | None]


class Goal(Base):
    __tablename__ = "goals"
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"))
    competency: Mapped[str]
    title: Mapped[str] = mapped_column(Text)
    actions: Mapped[list["Action"]] = relationship(cascade="all, delete-orphan", order_by="Action.id")


class Action(Base):
    __tablename__ = "actions"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id"))
    title: Mapped[str] = mapped_column(Text)
    due_date: Mapped[date | None]
    done: Mapped[bool] = mapped_column(default=False)


class Comment(Base):
    __tablename__ = "comments"
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"))
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=now)
    author: Mapped[User] = relationship()
