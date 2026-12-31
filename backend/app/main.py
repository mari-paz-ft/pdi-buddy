import os
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ai
from .db import Base, SessionLocal, engine, get_db
from .models import (Action, Assessment, Comment, Competency, Goal, Item, Job, Level, Question, Rubric, User)
from .scoring import summarize
from .security import current_user, hash_password, make_token, verify_password
from .seed import PASSWORD, seed

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Score = Annotated[int, Field(ge=1, le=5)]
api = APIRouter(prefix="/api")


# ---------- permissões ----------
def forbid(allowed: bool):
    if not allowed:
        raise HTTPException(403, "Você não tem acesso a isto.")


def manages(viewer: User, person: User) -> bool:
    return viewer.role == "gestor" and person.manager_id == viewer.id


def check_job(db: Session, viewer: User, job_id: int):
    """RH edita qualquer cargo; gestor, só os cargos do próprio time."""
    if viewer.role == "rh":
        return
    team_job = select(User.id).join(Level).where(User.manager_id == viewer.id, Level.job_id == job_id)
    forbid(viewer.role == "gestor" and db.scalar(team_job.limit(1)) is not None)


def find(db: Session, model, id_: int):
    obj = db.get(model, id_)
    if not obj:
        raise HTTPException(404, "Não encontrado.")
    return obj


def load_assessment(db: Session, viewer: User, id_: int) -> Assessment:
    a = find(db, Assessment, id_)
    forbid(viewer.role == "rh" or a.user_id == viewer.id or manages(viewer, a.user))
    return a


def editable_pdi(db: Session, viewer: User, id_: int) -> Assessment:
    a = load_assessment(db, viewer, id_)
    forbid(a.user_id == viewer.id or manages(viewer, a.user))
    if a.status != "concluida":
        raise HTTPException(409, "O PDI abre depois das duas avaliações.")
    return a


# ---------- saída ----------
def user_out(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role, "area": u.area, "manager_id": u.manager_id,
            "level": f"{u.level.job.name} · {u.level.name}" if u.level else None}


def brief(a: Assessment) -> dict:
    lights = [s["light"] for s in summarize(a.items)] if a.status == "concluida" else []
    actions = [x for g in a.goals for x in g.actions]
    return {"id": a.id, "user": user_out(a.user), "level": f"{a.job_name} · {a.level_name}", "status": a.status,
            "pdi_status": a.pdi_status, "created_at": a.created_at,
            "lights": {c: lights.count(c) for c in ("verde", "amarelo", "vermelho")},
            "actions_done": sum(x.done for x in actions), "actions_total": len(actions)}


def full(a: Assessment, viewer: User) -> dict:
    done = a.status == "concluida"
    # Até a conclusão cada lado só vê as próprias notas, para um não influenciar o outro.
    own, mgr = done or a.user_id == viewer.id, done or manages(viewer, a.user)
    return brief(a) | {
        "next_level": a.next_level_name,
        "can_answer": (a.status == "autoavaliacao" and a.user_id == viewer.id)
        or (a.status == "gestor" and manages(viewer, a.user)),
        "can_edit": done and (a.user_id == viewer.id or manages(viewer, a.user)),
        "can_approve": done and manages(viewer, a.user) and a.pdi_status == "rascunho" and bool(a.goals),
        "items": [{"id": i.id, "competency": i.competency, "rubric": i.rubric, "question": i.question,
                   "self_score": i.self_score if own else None,
                   "manager_score": i.manager_score if mgr else None} for i in a.items],
        "summary": summarize(a.items) if done else [],
        "goals": [{"id": g.id, "competency": g.competency, "title": g.title,
                   "actions": [{"id": x.id, "title": x.title, "due_date": x.due_date, "done": x.done}
                               for x in g.actions]} for g in a.goals],
        "comments": [{"id": c.id, "author": c.author.name, "text": c.text, "created_at": c.created_at}
                     for c in a.comments],
    }


# ---------- acesso e pessoas ----------
class Login(BaseModel):
    email: str
    password: str


@api.post("/login")
def login(body: Login, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "E-mail ou senha incorretos.")
    return {"token": make_token(user), "user": user_out(user)}


@api.get("/me")
def me(viewer: User = Depends(current_user)):
    return user_out(viewer)


@api.get("/users")
def users(viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    forbid(viewer.role in ("rh", "gestor"))
    query = select(User).order_by(User.name)
    if viewer.role == "gestor":
        query = query.where(User.manager_id == viewer.id)
    return [user_out(u) for u in db.scalars(query)]


class NewUser(BaseModel):
    name: Text
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[^@\s]+@[^@\s]+$")]
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)]
    role: Literal["colaborador", "gestor", "rh"]
    area: Text
    manager_id: int | None = None
    level_id: int | None = None


@api.post("/users", status_code=201)
def create_user(body: NewUser, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    forbid(viewer.role == "rh")
    if db.scalar(select(User.id).where(User.email == body.email)):
        raise HTTPException(409, "Já existe uma pessoa com este e-mail.")
    if body.manager_id and find(db, User, body.manager_id).role != "gestor":
        raise HTTPException(422, "Escolha uma pessoa com perfil de gestor.")
    if body.level_id:
        find(db, Level, body.level_id)
    user = User(**body.model_dump(exclude={"password"}), password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return user_out(user)


# ---------- cargos e rubricas ----------
def job_out(j: Job) -> dict:
    return {"id": j.id, "name": j.name, "competencies": [{"id": c.id, "name": c.name} for c in j.competencies],
            "levels": [{"id": lv.id, "name": lv.name, "rubrics": [
                {"competency_id": r.competency_id, "description": r.description, "min_score": r.min_score,
                 "questions": [q.text for q in r.questions]} for r in lv.rubrics]} for lv in j.levels]}


@api.get("/jobs")
def jobs(viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    forbid(viewer.role in ("rh", "gestor"))
    query = select(Job).order_by(Job.name)
    if viewer.role == "gestor":
        query = query.where(Job.id.in_(select(Level.job_id).join(User).where(User.manager_id == viewer.id)))
    return [job_out(j) for j in db.scalars(query)]


class NewJob(BaseModel):
    name: Text
    levels: Annotated[list[Text], Field(min_length=1, max_length=10)]


@api.post("/jobs", status_code=201)
def create_job(body: NewJob, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    forbid(viewer.role == "rh")
    if db.scalar(select(Job.id).where(Job.name == body.name)):
        raise HTTPException(409, "Este cargo já existe.")
    job = Job(name=body.name, levels=[Level(name=n, rank=i) for i, n in enumerate(body.levels, 1)])
    db.add(job)
    db.commit()
    return job_out(job)


class Name(BaseModel):
    name: Text


@api.post("/jobs/{job_id}/competencies", status_code=201)
def create_competency(job_id: int, body: Name, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    job = find(db, Job, job_id)
    check_job(db, viewer, job_id)
    if any(c.name.lower() == body.name.lower() for c in job.competencies):
        raise HTTPException(409, "Esta competência já existe no cargo.")
    job.competencies.append(Competency(name=body.name))
    db.commit()
    return job_out(job)


class RubricIn(BaseModel):
    description: Text
    min_score: Annotated[float, Field(ge=1, le=5)]
    questions: Annotated[list[Text], Field(min_length=1, max_length=10)]


def rubric_scope(db: Session, viewer: User, level_id: int, competency_id: int) -> tuple[Level, Competency]:
    level, comp = find(db, Level, level_id), find(db, Competency, competency_id)
    check_job(db, viewer, level.job_id)
    if comp.job_id != level.job_id:
        raise HTTPException(422, "A competência não pertence a este cargo.")
    return level, comp


@api.put("/levels/{level_id}/rubrics/{competency_id}")
def save_rubric(level_id: int, competency_id: int, body: RubricIn, viewer: User = Depends(current_user),
                db: Session = Depends(get_db)):
    level, comp = rubric_scope(db, viewer, level_id, competency_id)
    rubric = next((r for r in level.rubrics if r.competency_id == comp.id), None)
    if not rubric:
        rubric = Rubric(competency_id=comp.id)
        level.rubrics.append(rubric)
    rubric.description, rubric.min_score = body.description, body.min_score
    rubric.questions = [Question(text=t) for t in body.questions]
    db.commit()
    return job_out(level.job)


class Description(BaseModel):
    description: Text


@api.post("/levels/{level_id}/rubrics/{competency_id}/questions")
def draft_questions(level_id: int, competency_id: int, body: Description, viewer: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    level, comp = rubric_scope(db, viewer, level_id, competency_id)
    return ai.generate_questions(level.job.name, level.name, comp.name, body.description)


# ---------- avaliações ----------
def start_assessment(db: Session, person: User) -> Assessment:
    level = person.level
    rubrics = [r for r in level.rubrics if r.questions] if level else []
    if not rubrics:
        raise HTTPException(409, "Defina o cargo da pessoa e as rubricas dessa senioridade antes de avaliar.")
    if db.scalar(select(Assessment.id).where(Assessment.user_id == person.id, Assessment.status != "concluida")):
        raise HTTPException(409, "Esta pessoa já tem uma avaliação em andamento.")
    following = next((lv for lv in level.job.levels if lv.rank > level.rank), None)
    ahead = {r.competency_id: r.description for r in following.rubrics} if following else {}
    a = Assessment(user=person, job_name=level.job.name, level_name=level.name,
                   next_level_name=following.name if following else None)
    a.items = [Item(competency=r.competency.name, rubric=r.description, next_rubric=ahead.get(r.competency_id),
                    min_score=r.min_score, question=q.text) for r in rubrics for q in r.questions]
    db.add(a)
    db.flush()
    return a


class NewAssessment(BaseModel):
    user_id: int


@api.post("/assessments", status_code=201)
def create_assessment(body: NewAssessment, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    person = find(db, User, body.user_id)
    forbid(viewer.role == "rh" or manages(viewer, person))
    if not person.manager_id:
        raise HTTPException(409, "Defina quem é o gestor desta pessoa antes de avaliar.")
    a = start_assessment(db, person)
    db.commit()
    return brief(a)


@api.get("/assessments")
def assessments(viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Assessment).join(User).order_by(Assessment.id.desc())
    if viewer.role != "rh":
        query = query.where((User.id == viewer.id) | (User.manager_id == viewer.id))
    return [brief(a) for a in db.scalars(query)]


@api.get("/assessments/{id_}")
def assessment(id_: int, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    return full(load_assessment(db, viewer, id_), viewer)


class Answers(BaseModel):
    scores: dict[int, Score]


@api.post("/assessments/{id_}/answers")
def answer(id_: int, body: Answers, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    a = load_assessment(db, viewer, id_)
    if a.status == "autoavaliacao":
        forbid(a.user_id == viewer.id)
        field, following = "self_score", "gestor"
    elif a.status == "gestor":
        forbid(manages(viewer, a.user))
        field, following = "manager_score", "concluida"
    else:
        raise HTTPException(409, "Esta avaliação já foi concluída.")
    if set(body.scores) != {i.id for i in a.items}:
        raise HTTPException(422, "Responda todas as questões.")
    for item in a.items:
        setattr(item, field, body.scores[item.id])
    a.status = following
    db.commit()
    return full(a, viewer)


# ---------- PDI ----------
class Objective(BaseModel):
    objective: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


@api.post("/assessments/{id_}/suggestions")
def suggestions(id_: int, body: Objective, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    a = editable_pdi(db, viewer, id_)
    return ai.suggest_goals(a.job_name, a.level_name, a.next_level_name, summarize(a.items), body.objective)


class ActionIn(BaseModel):
    title: Text
    due_date: date | None = None


class GoalIn(BaseModel):
    competency: Text
    title: Text
    actions: Annotated[list[ActionIn], Field(min_length=1, max_length=10)]


@api.post("/assessments/{id_}/goals", status_code=201)
def add_goal(id_: int, body: GoalIn, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    a = editable_pdi(db, viewer, id_)
    if body.competency not in {i.competency for i in a.items}:
        raise HTTPException(422, "Escolha uma competência desta avaliação.")
    a.goals.append(Goal(competency=body.competency, title=body.title,
                        actions=[Action(**x.model_dump()) for x in body.actions]))
    a.pdi_status = "rascunho"  # mudou o plano, o gestor aprova de novo
    db.commit()
    return full(a, viewer)


@api.delete("/goals/{id_}")
def delete_goal(id_: int, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    goal = find(db, Goal, id_)
    a = editable_pdi(db, viewer, goal.assessment_id)
    db.delete(goal)
    a.pdi_status = "rascunho"
    db.commit()
    db.refresh(a)
    return full(a, viewer)


class Done(BaseModel):
    done: bool


@api.patch("/actions/{id_}")
def update_action(id_: int, body: Done, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    action = find(db, Action, id_)
    a = editable_pdi(db, viewer, find(db, Goal, action.goal_id).assessment_id)
    action.done = body.done
    db.commit()
    return full(a, viewer)


@api.post("/assessments/{id_}/approve")
def approve(id_: int, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    a = editable_pdi(db, viewer, id_)
    forbid(manages(viewer, a.user))
    if not a.goals:
        raise HTTPException(409, "Inclua ao menos uma meta antes de aprovar.")
    a.pdi_status = "aprovado"
    db.commit()
    return full(a, viewer)


class CommentIn(BaseModel):
    text: Text


@api.post("/assessments/{id_}/comments", status_code=201)
def comment(id_: int, body: CommentIn, viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    a = load_assessment(db, viewer, id_)
    a.comments.append(Comment(author=viewer, text=body.text))
    db.commit()
    return full(a, viewer)


# ---------- painel do RH ----------
@api.get("/dashboard")
def dashboard(viewer: User = Depends(current_user), db: Session = Depends(get_db)):
    forbid(viewer.role == "rh")
    latest: dict[int, dict] = {}
    for a in db.scalars(select(Assessment).order_by(Assessment.id)):
        latest[a.user_id] = brief(a)
    areas: dict[str, dict] = {}
    for u in db.scalars(select(User).where(User.level_id.is_not(None)).order_by(User.area)):
        row = areas.setdefault(u.area, {"area": u.area, "people": 0, "sem_avaliacao": 0, "autoavaliacao": 0,
                                        "gestor": 0, "concluida": 0, "approved": 0, "verde": 0, "amarelo": 0,
                                        "vermelho": 0, "actions_done": 0, "actions_total": 0})
        row["people"] += 1
        a = latest.get(u.id)
        row[a["status"] if a else "sem_avaliacao"] += 1
        if a:
            row["approved"] += a["pdi_status"] == "aprovado"
            for key, value in a["lights"].items():
                row[key] += value
            row["actions_done"] += a["actions_done"]
            row["actions_total"] += a["actions_total"]
    return {"areas": list(areas.values()), "people": list(latest.values())}


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    if os.environ.get("SEED_DEMO") == "1":
        with SessionLocal() as db:
            seed(db, start_assessment)
    yield


DEMO_DOCS = f"""
Contas de demonstração (dados fictícios), todas com a senha `{PASSWORD}`:

| Perfil | E-mail |
|---|---|
| RH | `rh@exemplo.com` |
| Gestor | `gestor@exemplo.com` |
| Colaborador com PDI | `ana@exemplo.com` |
| Colaborador na autoavaliação | `bruno@exemplo.com` |
| Colaborador esperando o gestor | `carla@exemplo.com` |

Para testar as rotas: chame `POST /api/login`, copie o `token` e cole em **Authorize**.
"""

# As contas só aparecem na documentação quando os dados de demonstração estão ligados.
app = FastAPI(title="PDI Buddy", lifespan=lifespan, description=DEMO_DOCS if os.environ.get("SEED_DEMO") == "1" else "")
app.include_router(api)
