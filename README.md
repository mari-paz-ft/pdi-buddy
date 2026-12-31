# PDI Buddy

Plano de desenvolvimento individual guiado pelas rubricas de cada cargo e senioridade.

1. RH ou gestor define as rubricas e as transforma em questões.
2. O colaborador se autoavalia; depois o gestor avalia, sem ver as notas.
3. O PDI mostra um semáforo por competência e o que desenvolver.
4. Colaborador e gestor montam metas e ações, e o gestor aprova.

## Rodar

Requer Docker (Colima ou Docker Desktop).

```sh
colima start              # se usar Colima
docker compose up --build
```

App: http://localhost:5173. Documentação da API: http://localhost:8000/docs

Contas de demonstração, todas com a senha `pdi12345` e dados fictícios:

| Perfil | E-mail |
|---|---|
| RH | rh@exemplo.com |
| Gestor | gestor@exemplo.com |
| Colaborador com PDI | ana@exemplo.com |
| Colaborador na autoavaliação | bruno@exemplo.com |
| Colaborador esperando o gestor | carla@exemplo.com |

## Semáforo

A nota é a média entre autoavaliação e gestor (50% cada), de 1 a 5, comparada com o mínimo definido na rubrica.

- **Verde:** atinge o mínimo. O PDI aponta para a próxima senioridade.
- **Amarelo:** até 1 ponto abaixo.
- **Vermelho:** mais de 1 ponto abaixo.

Pesos e margens ficam em `backend/app/scoring.py`.

## IA (opcional)

Copie `.env.example` para `.env` e preencha `ANTHROPIC_API_KEY`. O uso é cobrado pela Anthropic. Sem a chave, o app usa
textos prontos. São enviados cargo, senioridade, rubricas, situação no semáforo e o objetivo de carreira digitado; nomes,
e-mails, notas e comentários não.

## Testes

```sh
docker compose run --rm --no-deps api python -m pytest -q
docker compose run --rm --no-deps web npm run build
```

## Limites atuais

As tabelas são criadas na primeira execução, sem migrações: mudou o modelo, recrie o banco com `docker compose down -v`
(apaga os dados). `SEED_DEMO`, senhas e segredos do `docker-compose.yml` servem só para desenvolvimento.
