import os

os.environ.update(DATABASE_URL="sqlite://", SEED_DEMO="1", ANTHROPIC_API_KEY="", JWT_SECRET="x" * 40)

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.main import app
from app.scoring import light


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c


def auth(client, who):
    r = client.post("/api/login", json={"email": f"{who}@exemplo.com", "password": "pdi12345"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def assessment_of(client, headers, name):
    return next(a for a in client.get("/api/assessments", headers=headers).json() if a["user"]["name"].startswith(name))


@pytest.mark.parametrize("score,color", [(3.5, "verde"), (3.49, "amarelo"), (2.5, "amarelo"), (2.49, "vermelho")])
def test_light_limits(score, color):
    assert light(score, 3.5) == color


def test_login_and_token_required(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer nada"}).status_code == 401
    assert client.post("/api/login", json={"email": "rh@exemplo.com", "password": "errada"}).status_code == 401


def test_full_cycle(client):
    bruno, boss = auth(client, "bruno"), auth(client, "gestor")
    a = client.get(f"/api/assessments/{assessment_of(client, bruno, 'Bruno')['id']}", headers=bruno).json()
    url = f"/api/assessments/{a['id']}"
    ids = [i["id"] for i in a["items"]]
    assert client.post(f"{url}/answers", headers=boss, json={"scores": {i: 3 for i in ids}}).status_code == 403
    assert client.post(f"{url}/answers", headers=bruno, json={"scores": {ids[0]: 3}}).status_code == 422
    assert client.post(f"{url}/answers", headers=bruno, json={"scores": {i: 6 for i in ids}}).status_code == 422
    assert client.post(f"{url}/suggestions", headers=bruno, json={}).status_code == 409
    client.post(f"{url}/answers", headers=bruno, json={"scores": {i: 4 for i in ids}})
    seen = client.get(url, headers=boss).json()
    assert all(i["self_score"] is None for i in seen["items"])  # gestor avalia sem ver as notas
    scores = {i: 5 if n < 2 else 2 if n < 4 else 1 for n, i in enumerate(ids)}
    pdi = client.post(f"{url}/answers", headers=boss, json={"scores": scores}).json()
    assert [s["light"] for s in pdi["summary"]] == ["verde", "amarelo", "amarelo", "amarelo"]
    assert pdi["summary"][0]["target"] == "proximo_nivel"
    assert pdi["summary"][0]["focus"] == pdi["summary"][0]["next_rubric"]
    assert pdi["summary"][1]["focus"] == pdi["summary"][1]["rubric"]

    idea = client.post(f"{url}/suggestions", headers=bruno, json={}).json()
    assert idea["source"] == "modelo" and len(idea["goals"]) == 3
    goal = idea["goals"][0] | {"actions": [{"title": t} for t in idea["goals"][0]["actions"]]}
    assert client.post(f"{url}/approve", headers=boss).status_code == 409
    pdi = client.post(f"{url}/goals", headers=bruno, json=goal).json()
    assert client.post(f"{url}/approve", headers=bruno).status_code == 403
    assert client.post(f"{url}/approve", headers=boss).json()["pdi_status"] == "aprovado"
    action = pdi["goals"][0]["actions"][0]["id"]
    out = client.patch(f"/api/actions/{action}", headers=bruno, json={"done": True}).json()
    assert out["actions_done"] == 1 and out["pdi_status"] == "aprovado"
    out = client.delete(f"/api/goals/{pdi['goals'][0]['id']}", headers=bruno).json()
    assert out["goals"] == [] and out["pdi_status"] == "rascunho"


def test_people_cannot_see_each_other(client):
    ana, bruno = auth(client, "ana"), auth(client, "bruno")
    id_ = assessment_of(client, ana, "Ana")["id"]
    assert client.get(f"/api/assessments/{id_}", headers=bruno).status_code == 403
    for path in ("users", "jobs", "dashboard"):
        assert client.get(f"/api/{path}", headers=bruno).status_code == 403


def test_rubric_permissions_and_snapshot(client):
    rh, boss, ana, bruno = (auth(client, w) for w in ("rh", "gestor", "ana", "bruno"))
    other = client.post("/api/jobs", headers=rh, json={"name": "Produto", "levels": ["Pleno"]}).json()
    assert client.post(f"/api/jobs/{other['id']}/competencies", headers=boss, json={"name": "X"}).status_code == 403
    jobs = client.get("/api/jobs", headers=boss).json()
    assert [j["name"] for j in jobs] == ["Desenvolvimento Backend"]
    url = f"/api/levels/{jobs[0]['levels'][0]['id']}/rubrics/{jobs[0]['competencies'][0]['id']}"
    body = {"description": "Nova rubrica", "min_score": 4, "questions": ["Nova questão?"]}
    assert client.put(url, headers=ana, json=body).status_code == 403
    saved = client.put(url, headers=boss, json=body).json()
    assert saved["levels"][0]["rubrics"][0]["questions"] == ["Nova questão?"]
    draft = client.post(f"{url}/questions", headers=boss, json={"description": "Faz A. Faz B."}).json()
    assert draft["source"] == "modelo" and len(draft["questions"]) == 2
    a = client.get(f"/api/assessments/{assessment_of(client, bruno, 'Bruno')['id']}", headers=bruno).json()
    assert a["items"][0]["rubric"] != "Nova rubrica"


def test_rh_dashboard_and_users(client):
    rh = auth(client, "rh")
    area = client.get("/api/dashboard", headers=rh).json()["areas"][0]
    assert (area["people"], area["autoavaliacao"], area["gestor"], area["concluida"]) == (3, 1, 1, 1)
    assert (area["verde"], area["amarelo"], area["vermelho"]) == (2, 1, 1)
    new = {"name": "Davi", "email": "Davi@exemplo.com", "password": "12345678", "role": "colaborador", "area": "Produto"}
    created = client.post("/api/users", headers=rh, json=new)
    assert created.status_code == 201 and "password_hash" not in created.json()
    assert client.post("/api/users", headers=rh, json=new).status_code == 409
    assert client.post("/api/assessments", headers=rh, json={"user_id": created.json()["id"]}).status_code == 409
