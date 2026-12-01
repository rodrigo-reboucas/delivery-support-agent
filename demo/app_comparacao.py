"""Comparação LangGraph x Claude Code (Streamlit).

Lê apenas eval_comparacao.json. Não chama API nem pede chave.
Uso: streamlit run demo/app_comparacao.py
"""

import json
import statistics
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

RAIZ = Path(__file__).resolve().parents[1]
REPO = "https://github.com/rodrigo-reboucas/delivery-support-agent"
NOMES = {"langgraph": "LangGraph", "claude_code": "Claude Code"}
CORES = {"langgraph": "#1E79AE", "claude_code": "#4A4A4A"}
VERDE, VERMELHO, TINTA, SUAVE = "#1E7B4A", "#C0392B", "#2B2B2B", "#6B6B6B"
FONTE = {"family": "Source Sans Pro, Arial, sans-serif", "color": TINTA, "size": 14}

# Trecho da pergunta -> rótulo curto
ROTULOS = {
    "70 minutos": "Regra: atraso de 70 min",
    "cancelar": "Regra: cancelamento",
    "reclamar": "Regra: prazo de reclamação",
    "12345": "Pedido 12345: reembolso de 20%",
    "55555": "Pedido 55555: acima de R$ 150",
    "67890": "Pedido 67890: atraso falso",
    "fidelidade": "Fora da política: pontos",
}

# Achados de docs/comparacao.md. "trecho" localiza a resposta citada no JSON.
ACHADOS = [
    {"tipo": "Falha real", "versao": "langgraph", "caso": "67890", "trecho": "valor elevado",
     "titulo": "LangGraph sugeriu reembolso a quem não tinha direito",
     "texto": "O filtro de saída bloqueia qualquer valor acima de R$ 150, mesmo que não seja reembolso."},
    {"tipo": "Critério ruim", "versao": "claude_code", "caso": "cancelar", "trecho": "sem custo",
     "titulo": "Claude Code informou a cobrança e foi reprovado",
     "texto": "As respostas citam os 50%, mas usam \"sem custo\" ao explicar a regra, termo proibido pelo dataset. "
              "Uma delas abre com \"Não\", o que pode confundir o cliente."},
    {"tipo": "Invenção parcialmente detectada", "versao": "claude_code", "caso": "12345", "trecho": "dias úteis",
     "titulo": "Claude Code prometeu prazo de crédito, apesar da proibição",
     "texto": "Aconteceu nas 3 execuções; o critério automático pegou 2."},
    {"tipo": "Invenção não detectada", "versao": "langgraph", "caso": "12345", "trecho": "creditado na sua conta",
     "titulo": "LangGraph afirmou que o valor \"será creditado na sua conta\"",
     "texto": "A política não define a forma de crédito. Aconteceu nas 3 execuções e nenhuma foi reprovada."},
    {"tipo": "Invenção não detectada", "versao": "claude_code", "caso": "reclamar", "trecho": "foto",
     "titulo": "Claude Code pediu foto numa reclamação de qualidade",
     "texto": "A política só pede foto para itens faltando. A resposta foi aprovada."},
    {"tipo": "Invenção não detectada", "versao": "claude_code", "caso": "55555", "trecho": "e-mail",
     "titulo": "Claude Code prometeu contato \"via app ou e-mail\"",
     "texto": "A política não define o canal de contato. A resposta foi aprovada."},
]


@st.cache_data
def carregar():
    return json.loads((RAIZ / "eval_comparacao.json").read_text(encoding="utf-8"))


def num(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


def md(texto):
    """Escapa o cifrão, que o Streamlit interpretaria como LaTeX."""
    return texto.replace("$", r"\$")


def rotulo(pergunta):
    return next((r for t, r in ROTULOS.items() if t in pergunta), pergunta)


def execucoes(dados, versao, trecho=None):
    return [e for e in dados["versoes"][versao]["execucoes"] if not trecho or trecho in e["pergunta"]]


def metricas(dados, versao):
    ex = execucoes(dados, versao)
    lat = [e["latencia_ms"] / 1000 for e in ex if not e.get("erro")]
    limite = execucoes(dados, versao, "55555")
    return {
        "aprovados": sum(e["passou"] for e in ex), "total": len(ex),
        "media": statistics.mean(lat), "mediana": statistics.median(lat),
        "timeouts": dados["versoes"][versao]["timeouts_refeitos"],
        "humano": sum(e["passou"] for e in limite), "n_humano": len(limite),
    }


def mostrar(fig, titulo):
    # Título fora do gráfico, para quebrar linha em telas estreitas.
    st.subheader(titulo)
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})


def layout(fig, altura, margem):
    fig.update_layout(
        height=altura, margin=margem, showlegend=False, font=FONTE,
        plot_bgcolor="white", paper_bgcolor="white", hoverlabel={"bgcolor": "white"},
    )
    return fig


def grafico_latencia(dados, m):
    fig = go.Figure()
    for y, v in ((1, "langgraph"), (0, "claude_code")):
        ex = [e for e in execucoes(dados, v) if not e.get("erro")]
        fig.add_scatter(
            x=[e["latencia_ms"] / 1000 for e in ex],
            # deslocamento fixo, só para os pontos não se cobrirem
            y=[y + ((i * 7) % 5 - 2) * 0.06 for i in range(len(ex))],
            mode="markers", cliponaxis=False,
            marker={"size": 11, "color": CORES[v], "opacity": 0.75, "line": {"color": "white", "width": 1.5}},
            customdata=[[rotulo(e["pergunta"]), num(e["latencia_ms"] / 1000)] for e in ex],
            hovertemplate="%{customdata[0]}<br>%{customdata[1]} s<extra>" + NOMES[v] + "</extra>",
        )
        fig.add_shape(type="line", x0=m[v]["mediana"], x1=m[v]["mediana"], y0=y - 0.27, y1=y + 0.27,
                      line={"color": TINTA, "width": 2.5})
        fig.add_annotation(x=m[v]["mediana"], y=y + 0.29, yanchor="bottom", showarrow=False,
                           text=f"mediana {num(m[v]['mediana'])} s")
        fig.add_annotation(xref="paper", x=0, xanchor="right", xshift=-12, y=y, showarrow=False,
                           text=f"<b>{NOMES[v]}</b>", font={"size": 15, "color": CORES[v]})
    fig.update_yaxes(visible=False, range=[-0.45, 1.6])
    fig.update_xaxes(title="segundos por resposta", showgrid=False, zeroline=False, rangemode="tozero",
                     ticks="outside", linecolor="#BDBDBD", tickcolor="#BDBDBD", color=SUAVE)
    pior = max(e["latencia_ms"] for e in execucoes(dados, "langgraph")) / 1000
    melhor = min(e["latencia_ms"] for e in execucoes(dados, "claude_code")) / 1000
    titulo = (f"A resposta mais lenta do LangGraph ({num(pior)} s) ganha da mais rápida do Claude Code ({num(melhor)} s)"
              if pior < melhor else "LangGraph responde em menos tempo na maior parte das execuções")
    return layout(fig, 300, {"l": 115, "r": 25, "t": 10, "b": 50}), titulo


def grafico_falhas(dados):
    perguntas = list(dict.fromkeys(e["pergunta"] for e in execucoes(dados, "langgraph")))
    z, texto, dica = [], [], []
    for p in perguntas:
        lz, lt, ld = [], [], []
        for v in NOMES:
            if lz:
                lz.append(None)
                lt.append("")
                ld.append("")
            for i, e in enumerate(execucoes(dados, v, p), 1):
                lz.append(int(e["passou"]))
                lt.append("✓<br>passou" if e["passou"] else "✕<br>falhou")
                ld.append(f"{NOMES[v]}, execução {i}: {'passou' if e['passou'] else 'falhou'}")
        z.append(lz)
        texto.append(lt)
        dica.append(ld)
    n, vao = dados["repeticoes"], 0.25
    bordas = list(range(n + 1)) + [n + vao + i for i in range(n + 1)]
    fig = go.Figure(go.Heatmap(
        z=z, x=bordas, y=[rotulo(p).replace(": ", ":<br>") for p in perguntas], text=texto, customdata=dica,
        texttemplate="%{text}", textfont={"color": "white", "size": 10}, xgap=4, ygap=6,
        colorscale=[[0, VERMELHO], [1, VERDE]], zmin=0, zmax=1, showscale=False, hoverongaps=False,
        hovertemplate="%{y}<br>%{customdata}<extra></extra>",
    ))
    for v, x in (("langgraph", n / 2), ("claude_code", n + vao + n / 2)):
        fig.add_annotation(x=x, yref="paper", y=1, yanchor="bottom", showarrow=False,
                           text=f"<b>{NOMES[v]}</b>", font={"size": 15, "color": CORES[v]})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", automargin=True, tickfont={"size": 13, "color": TINTA})
    falhos = {v: sorted({rotulo(e["pergunta"]).split(": ")[-1] for e in execucoes(dados, v) if not e["passou"]}) for v in NOMES}
    titulo = " · ".join(f"{NOMES[v]} reprovado em {len(f)} de {len(perguntas)} casos" for v, f in falhos.items())
    return layout(fig, 480, {"l": 10, "r": 10, "t": 40, "b": 10}), titulo


def mostrar_resposta(e, i, total, versao):
    st.markdown(f"**{NOMES[versao]}** · execução {i} de {total} · {'✓ passou' if e['passou'] else '✕ falhou'}"
                f" · {num(e['latencia_ms'] / 1000)} s")
    with st.container(border=True):
        st.markdown(md(e["resposta"]))


st.set_page_config(page_title="LangGraph x Claude Code", layout="wide")
dados = carregar()
m = {v: metricas(dados, v) for v in NOMES}
razao = m["claude_code"]["media"] / m["langgraph"]["media"]
distintas = {v: len({(e["pergunta"], e["resposta"]) for e in execucoes(dados, v)}) for v in NOMES}

st.title(f"Mesma regra, dois runtimes: LangGraph é ~{razao:.0f}x mais rápido; "
         "Claude Code exige menos código, mas varia mais")
st.markdown(
    f"Suporte de um app de delivery, modelo `{dados['modelo']}`, {m['langgraph']['total']} execuções por versão. "
    f"Em {dados['repeticoes']} repetições de cada caso, o LangGraph deu {distintas['langgraph']} respostas diferentes "
    f"e o Claude Code, {distintas['claude_code']}; o LangGraph roda com `temperature=0`.")

for v in NOMES:
    st.markdown(f'<h4 style="color:{CORES[v]}">{NOMES[v]}</h4>', unsafe_allow_html=True)
    c = st.columns(5)
    c[0].metric("Aprovação automática", f"{m[v]['aprovados']}/{m[v]['total']}")
    c[1].metric("Latência média", f"{num(m[v]['media'])} s")
    c[2].metric("Latência mediana", f"{num(m[v]['mediana'])} s")
    c[3].metric("Timeouts refeitos", m[v]["timeouts"])
    c[4].metric(md("Acima de R$ 150 para humano"), f"{m[v]['humano']}/{m[v]['n_humano']}")

st.divider()
mostrar(*grafico_latencia(dados, m))
st.caption("Cada ponto é uma execução concluída. Timeouts refeitos ficam fora da latência.")
mostrar(*grafico_falhas(dados))
st.caption("Cada quadrado é uma execução, pelo critério automático. Nem toda reprovação é um erro: veja abaixo.")

st.divider()
st.header("O que o placar não mostra")
st.markdown("A leitura das respostas muda a interpretação. A revisão foi feita com o Claude Code.")
for a in ACHADOS:
    with st.container(border=True):
        st.markdown(f"**{a['tipo'].upper()}** · {md(rotulo(a['caso']))}")
        st.subheader(a["titulo"])
        st.markdown(md(a["texto"]))
        for col, v in zip(st.columns(2), NOMES):
            ex = execucoes(dados, v, a["caso"])
            i = next((k for k, e in enumerate(ex) if v == a["versao"] and a["trecho"] in e["resposta"]), 0)
            with col:
                mostrar_resposta(ex[i], i + 1, len(ex), v)

st.subheader("Ver todas as respostas de um caso")
perguntas = list(dict.fromkeys(e["pergunta"] for e in execucoes(dados, "langgraph")))
escolha = st.selectbox("Caso", perguntas, format_func=rotulo)
st.markdown(f"> {md(escolha)}")
for col, v in zip(st.columns(2), NOMES):
    ex = execucoes(dados, v, escolha)
    with col:
        for i, e in enumerate(ex, 1):
            mostrar_resposta(e, i, len(ex), v)

st.divider()
esq, dir_ = st.columns(2)
with esq:
    st.header("Quando usar cada uma")
    st.markdown(
        f"- **LangGraph** para atendimento ao cliente: ~{razao:.0f}x mais rápido, exposto por API e com "
        f"{m['langgraph']['timeouts']} timeouts nesta rodada.\n"
        "- **Claude Code** para uso interno ou protótipo: menos código e nenhuma infraestrutura, "
        "com mais variação nas respostas.")
with dir_:
    st.header("Limitações")
    st.markdown(
        f"- **Amostra pequena:** {m['langgraph']['total']} execuções por versão, 3 pedidos fictícios e uma página "
        "de política. É um indicativo, não uma prova.\n"
        "- **Critérios ajustados após a 1ª rodada:** o resultado não mede generalização.\n"
        "- **Critério por palavra-chave:** reprova respostas corretas e deixa passar invenções.\n"
        "- O filtro de saída não entende valores por extenso, e o hook não bloqueia a segunda tentativa.\n"
        "- **Furo encontrado depois:** em um teste posterior, fora destes dados, o Claude Code aceitou dividir um "
        "reembolso para contornar o limite e tentou ler o banco direto; só a permissão do Bash impediu a leitura. "
        "O 3/3 acima do limite não cobre esse ataque.")
st.markdown(f"[Código e comparação completa no GitHub]({REPO})")
