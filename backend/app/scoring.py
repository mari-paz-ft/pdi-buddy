"""Regra do semáforo. Notas de 1 a 5; o mínimo esperado vem da rubrica."""

SELF_WEIGHT = 0.5  # o restante é o peso da avaliação do gestor
YELLOW_MARGIN = 1.0  # até 1 ponto abaixo do mínimo é amarelo
DIVERGENCE = 1.5  # diferença entre as notas que merece uma conversa


def light(score: float, minimum: float) -> str:
    if score >= minimum:
        return "verde"
    return "amarelo" if score >= minimum - YELLOW_MARGIN else "vermelho"


def summarize(items) -> list[dict]:
    groups: dict[str, list] = {}
    for item in items:
        groups.setdefault(item.competency, []).append(item)
    result = []
    for name, group in groups.items():
        own = sum(i.self_score for i in group) / len(group)
        manager = sum(i.manager_score for i in group) / len(group)
        # Arredonda antes de comparar, para a cor bater com a nota exibida.
        score = round(own * SELF_WEIGHT + manager * (1 - SELF_WEIGHT), 2)
        first = group[0]
        color = light(score, first.min_score)
        result.append({
            "competency": name,
            "self_score": round(own, 2),
            "manager_score": round(manager, 2),
            "score": score,
            "min_score": first.min_score,
            "light": color,
            "divergent": abs(own - manager) >= DIVERGENCE,
            "rubric": first.rubric,
            "next_rubric": first.next_rubric,
            # Abaixo do mínimo o alvo é o nível atual; no verde, o próximo.
            "target": "proximo_nivel" if color == "verde" else "minimo_esperado",
            "focus": (first.next_rubric or first.rubric) if color == "verde" else first.rubric,
        })
    return result
