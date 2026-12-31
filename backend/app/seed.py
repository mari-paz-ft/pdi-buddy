"""Dados fictícios de demonstração. Só roda com o banco vazio."""
from sqlalchemy import select

from .models import Assessment, Competency, Job, Level, Question, Rubric, User
from .security import hash_password

PASSWORD = "pdi12345"
RUBRICS = {
    "Qualidade técnica": [
        "Entrega tarefas bem definidas com testes básicos. Corrige o código a partir das revisões",
        "Entrega funcionalidades completas com testes automatizados. Identifica riscos técnicos antes de começar",
        "Define padrões técnicos adotados pelo time. Conduz decisões de arquitetura avaliando custos e benefícios",
    ],
    "Autonomia": [
        "Pede ajuda no momento certo. Cumpre o combinado em tarefas acompanhadas",
        "Planeja e conclui entregas sem acompanhamento diário. Negocia prazos quando o escopo muda",
        "Transforma problemas ambíguos em planos de trabalho. Remove impedimentos do time",
    ],
    "Comunicação": [
        "Informa o andamento das tarefas com clareza. Registra dúvidas e decisões",
        "Explica decisões técnicas para pessoas de outras áreas. Dá feedback respeitoso e específico",
        "Alinha expectativas entre áreas. Facilita conversas difíceis até uma decisão",
    ],
    "Colaboração": [
        "Participa das revisões de código. Compartilha o que aprende",
        "Apoia colegas menos experientes. Contribui para melhorar os processos do time",
        "Mentora colegas com planos de evolução. Influencia práticas de outros times",
    ],
}


def seed(db, start_assessment):
    if db.scalar(select(User.id).limit(1)):
        return
    job = Job(name="Desenvolvimento Backend")
    job.levels = [Level(name=n, rank=i) for i, n in enumerate(["Júnior", "Pleno", "Sênior"], 1)]
    db.add(job)
    for name, texts in RUBRICS.items():
        comp = Competency(name=name, job=job)
        for level, text in zip(job.levels, texts):
            level.rubrics.append(Rubric(competency=comp, description=text, min_score=3.5, questions=[
                Question(text=f"Com que consistência isto acontece no dia a dia: “{p.strip()}”?") for p in text.split(".")]))
    pw = hash_password(PASSWORD)
    rh = User(name="Rita Demo", email="rh@exemplo.com", role="rh", area="Pessoas", password_hash=pw)
    boss = User(name="Guto Demo", email="gestor@exemplo.com", role="gestor", area="Tecnologia", password_hash=pw)
    db.add_all([rh, boss])
    db.flush()
    people = [User(name=f"{n} Demo", email=f"{n.lower()}@exemplo.com", role="colaborador", area="Tecnologia",
                   password_hash=pw, manager_id=boss.id, level=job.levels[lv])
              for n, lv in [("Ana", 1), ("Bruno", 0), ("Carla", 1)]]
    db.add_all(people)
    db.flush()
    ana, bruno, carla = [start_assessment(db, p) for p in people]
    for item, own, mgr in zip(ana.items, [4, 4, 3, 3, 3, 2, 4, 5], [4, 5, 3, 3, 1, 1, 4, 4]):
        item.self_score, item.manager_score = own, mgr
    ana.status = "concluida"
    for item in carla.items:
        item.self_score = 4
    carla.status = "gestor"
    db.commit()
