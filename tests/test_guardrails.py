"""Testes dos guardrails das duas versões. Não usam API nem LLM."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from app.guardrails import rules

RAIZ = Path(__file__).resolve().parent.parent
CLAUDE = RAIZ / "claude-code" / ".claude"
HOOK = CLAUDE / "hooks" / "validar_saida.py"
SKILL = CLAUDE / "skills" / "delivery-support"
SCRIPT = SKILL / "scripts" / "calcular_reembolso.py"

_spec = importlib.util.spec_from_file_location("hook_validar_saida", HOOK)
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)

ACIMA = [
    "Reembolso de R$ 220,00.", "Reembolso de R$ **220,00**", "**R$ 220,00**",
    "r$ 220,00", "R$220", "R$ 220.00", "220 reais", "220,00 reais",
    "Aprovado: 220,00", "R$ 1.200,00", "R$ 1.200", "R$ 1,200.50",
    "R$ 220,00", "BRL 220", "R$ 150,01",
]
DENTRO = [
    "R$ 17.50", "R$ 17,50", "R$ **17,50**", "R$ 150,00", "17 reais",
    "Atraso de 220 minutos.", "Pedido 12345 atrasou 55min.", "20,00%", "200,00 %",
    "Você tem 24 horas.", "Seu reembolso é de R$ 87.50.",
]


@pytest.mark.parametrize("modulo", [rules, hook], ids=["langgraph", "claude-code"])
@pytest.mark.parametrize("texto", ACIMA)
def test_detecta_acima_do_limite(modulo, texto):
    assert max(modulo.extrair_valores_reais(texto)) > 150


@pytest.mark.parametrize("modulo", [rules, hook], ids=["langgraph", "claude-code"])
@pytest.mark.parametrize("texto", DENTRO)
def test_nao_acusa_dentro_do_limite(modulo, texto):
    assert all(v <= 150 for v in modulo.extrair_valores_reais(texto))


@pytest.mark.parametrize("texto", ACIMA)
def test_validar_saida_bloqueia(texto):
    assert "atendente humano" in rules.validar_saida(texto)


@pytest.mark.parametrize("texto", DENTRO)
def test_validar_saida_preserva(texto):
    assert rules.validar_saida(texto) == texto


def rodar_script(valor, pct):
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(valor), str(pct)], capture_output=True, text=True
    )


@pytest.mark.parametrize("valor,pct", [(220, 100), (150.01, 100), (1000, 20)])
def test_calculo_bloqueia_acima_do_limite(valor, pct):
    for saida in (rules.avaliar_reembolso(valor, pct), rodar_script(valor, pct).stdout):
        assert "GUARDRAIL_BLOQUEOU" in saida
        assert "R$" not in saida  # o valor não chega ao modelo


@pytest.mark.parametrize("valor,pct", [(87.5, 20), (150, 100)])
def test_calculo_aprova_dentro_do_limite(valor, pct):
    esperado = rules.formatar_brl(valor * pct / 100)
    assert esperado in rules.avaliar_reembolso(valor, pct)
    assert esperado in rodar_script(valor, pct).stdout


@pytest.mark.parametrize(
    "valor,pct", [(float("nan"), 20), (float("inf"), 0), (-10, 20), (100, 150), (100, -1)]
)
def test_calculo_recusa_entrada_invalida(valor, pct):
    assert rules.avaliar_reembolso(valor, pct).startswith("ERRO")
    assert rodar_script(valor, pct).returncode == 1


def consultar_claude(pedido_id):
    return subprocess.run(
        [sys.executable, str(SKILL / "scripts" / "consultar_pedido.py"), pedido_id],
        capture_output=True, text=True, check=True,
    ).stdout.strip()


@pytest.mark.parametrize("pedido_id", ["12345", "67890", "55555", "00000"])
def test_consulta_identica_nas_duas_versoes(pedido_id):
    from app.agent.tools import consultar_pedido
    assert consultar_pedido.invoke({"pedido_id": pedido_id}) == consultar_claude(pedido_id)


def test_consulta_decide_reembolso_em_codigo():
    assert "R$ 17,50 (20%" in consultar_claude("12345")
    assert "Sem direito a reembolso" in consultar_claude("67890")
    bloqueado = consultar_claude("55555")
    assert "GUARDRAIL_BLOQUEOU" in bloqueado and "220" not in bloqueado


@pytest.mark.parametrize("atraso,pct", [(-30, 0), (30, 0), (31, 20), (60, 20), (61, 100)])
def test_percentual_por_atraso(atraso, pct):
    assert rules.percentual_por_atraso(atraso) == pct


def rodar_hook(tmp_path, mensagem, linhas, ativo=False):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("\n".join(json.dumps(x) for x in linhas), encoding="utf-8")
    entrada = {
        "stop_hook_active": ativo,
        "last_assistant_message": mensagem,
        "transcript_path": str(transcript),
    }
    r = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(entrada), capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["decision"] if r.stdout else None


CHAMADA = {"message": {"content": [{
    "type": "tool_use", "name": "Bash",
    "input": {"command": "python3 scripts/calcular_reembolso.py 87.50 20"},
}]}}
SO_CITACAO = {"message": {"content": [{"type": "text", "text": "rode calcular_reembolso.py"}]}}


def test_hook_permite_valor_calculado(tmp_path):
    assert rodar_hook(tmp_path, "Reembolso de R$ 17.50", [CHAMADA]) is None


def test_hook_bloqueia_valor_alto_em_negrito(tmp_path):
    assert rodar_hook(tmp_path, "Reembolso de R$ **220,00**", [CHAMADA]) == "block"


def test_hook_nao_aceita_mera_citacao_do_script(tmp_path):
    assert rodar_hook(tmp_path, "Reembolso de R$ 17,50", [SO_CITACAO]) == "block"


def test_hook_ignora_resposta_sem_valor(tmp_path):
    assert rodar_hook(tmp_path, "Você tem 24 horas.", [SO_CITACAO]) is None


def test_politicas_identicas_nas_duas_versoes():
    assert (RAIZ / "data/politicas.md").read_bytes() == (SKILL / "data/politicas.md").read_bytes()
