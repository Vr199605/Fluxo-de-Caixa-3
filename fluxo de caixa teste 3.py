import streamlit as st
import pandas as pd
import sqlite3
import altair as alt
from datetime import datetime
import numpy as np

# =========================
# CONFIG
# =========================
st.set_page_config(
    page_title="Fluxo de Caixa Estratégico",
    layout="wide",
    page_icon="💰"
)

# =========================
# ESTILO
# =========================
st.markdown("""
<style>
.main {background-color: #f4f6f9;}
.metric-card {
    background: white;
    padding: 20px;
    border-radius: 16px;
    box-shadow: 0 5px 20px rgba(0,0,0,0.08);
    text-align: center;
}
.metric-title {font-size: 15px; color: #6b7280;}
.metric-value {font-size: 24px; font-weight: 700;}
.big-title {font-size: 34px; font-weight: 800;}
</style>
""", unsafe_allow_html=True)

# =========================
# DATABASE
# =========================
def init_db():
    conn = sqlite3.connect("fluxo_master.db")
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS lancamentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        data TEXT,
        descricao TEXT,
        categoria TEXT,
        tipo TEXT,
        valor REAL,
        recorrente TEXT,
        dia_vencimento INTEGER
    )
    """)
    conn.commit()
    conn.close()

def inserir_dado(data, descricao, categoria, tipo, valor, recorrente, dia_vencimento):
    conn = sqlite3.connect("fluxo_master.db")
    c = conn.cursor()
    c.execute("""
    INSERT INTO lancamentos
    (data, descricao, categoria, tipo, valor, recorrente, dia_vencimento)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (data, descricao, categoria, tipo, valor, recorrente, dia_vencimento))
    conn.commit()
    conn.close()

def carregar():
    conn = sqlite3.connect("fluxo_master.db")
    df = pd.read_sql("SELECT * FROM lancamentos", conn)
    conn.close()
    return df

init_db()

st.markdown("<div class='big-title'>💰 Fluxo de Caixa Estratégico</div>", unsafe_allow_html=True)

tabs = st.tabs([
    "📊 Dashboard",
    "➕ Lançamentos",
    "📅 Simulação Próximo Mês",
    "📊 Heatmap Vencimentos"
])

df = carregar()

# =========================
# DASHBOARD
# =========================
with tabs[0]:

    if df.empty:
        st.info("Nenhum dado ainda.")
    else:
        df["valor"] = pd.to_numeric(df["valor"])
        receitas = df[df["tipo"] == "Receita"]["valor"].sum()
        despesas = df[df["tipo"] == "Despesa"]["valor"].sum()
        saldo = receitas - despesas

        fixas = df[(df["tipo"] == "Despesa") & (df["recorrente"] == "Sim")]["valor"].sum()
        variaveis = df[(df["tipo"] == "Despesa") & (df["recorrente"] == "Não")]["valor"].sum()

        col1, col2, col3, col4 = st.columns(4)

        col1.markdown(f"<div class='metric-card'><div class='metric-title'>Receitas</div><div class='metric-value'>R$ {receitas:,.2f}</div></div>", unsafe_allow_html=True)
        col2.markdown(f"<div class='metric-card'><div class='metric-title'>Despesas</div><div class='metric-value'>R$ {despesas:,.2f}</div></div>", unsafe_allow_html=True)
        col3.markdown(f"<div class='metric-card'><div class='metric-title'>Fixas</div><div class='metric-value'>R$ {fixas:,.2f}</div></div>", unsafe_allow_html=True)
        col4.markdown(f"<div class='metric-card'><div class='metric-title'>Variáveis</div><div class='metric-value'>R$ {variaveis:,.2f}</div></div>", unsafe_allow_html=True)

# =========================
# LANÇAMENTOS
# =========================
with tabs[1]:

    with st.form("form"):

        col1, col2 = st.columns(2)
        data = col1.date_input("Data", datetime.today())
        descricao = col2.text_input("Descrição")

        categoria = st.selectbox("Categoria",
                                 ["Alimentação", "Moradia", "Transporte",
                                  "Lazer", "Salário", "Investimentos", "Outros"])

        tipo = st.radio("Tipo", ["Receita", "Despesa"], horizontal=True)
        valor = st.number_input("Valor (R$)", min_value=0.0, format="%.2f")

        recorrente = st.selectbox("Recorrente?", ["Não", "Sim"])
        dia_vencimento = None

        if tipo == "Despesa" and recorrente == "Sim":
            dia_vencimento = st.slider("Dia de vencimento", 1, 31, 10)

        submit = st.form_submit_button("Salvar")

        if submit and descricao and valor > 0:
            inserir_dado(str(data), descricao, categoria, tipo,
                         valor, recorrente,
                         dia_vencimento if dia_vencimento else None)
            st.success("Salvo!")
            st.rerun()

# =========================
# SIMULAÇÃO PRÓXIMO MÊS
# =========================
with tabs[2]:

    if df.empty:
        st.info("Sem dados para simular.")
    else:
        df["data"] = pd.to_datetime(df["data"])
        df["mes"] = df["data"].dt.to_period("M")

        media_receitas = df[df["tipo"] == "Receita"].groupby("mes")["valor"].sum().mean()
        media_variaveis = df[(df["tipo"] == "Despesa") & (df["recorrente"] == "Não")].groupby("mes")["valor"].sum().mean()
        fixas = df[(df["tipo"] == "Despesa") & (df["recorrente"] == "Sim")]["valor"].sum()

        saldo_projetado = media_receitas - (fixas + media_variaveis)

        st.subheader("📅 Simulação Automática do Próximo Mês")

        col1, col2, col3 = st.columns(3)
        col1.metric("Receita Média", f"R$ {media_receitas:,.2f}")
        col2.metric("Despesas Fixas", f"R$ {fixas:,.2f}")
        col3.metric("Despesas Variáveis (Média)", f"R$ {media_variaveis:,.2f}")

        st.markdown(f"## 🔮 Saldo Projetado: R$ {saldo_projetado:,.2f}")

        # ALERTA INTELIGENTE
        if saldo_projetado < 0:
            st.error("🚨 RISCO ALTO DE CAIXA NEGATIVO")
        elif saldo_projetado < fixas * 0.3:
            st.warning("⚠️ Risco moderado: margem apertada")
        else:
            st.success("✅ Caixa saudável projetado")

# =========================
# HEATMAP DE VENCIMENTOS
# =========================
with tabs[3]:

    despesas_fixas = df[(df["tipo"] == "Despesa") & (df["recorrente"] == "Sim")]

    if despesas_fixas.empty:
        st.info("Sem despesas fixas cadastradas.")
    else:
        heat = despesas_fixas.groupby("dia_vencimento")["valor"].sum().reset_index()

        heatmap = alt.Chart(heat).mark_rect().encode(
            x=alt.X("dia_vencimento:O", title="Dia do Mês"),
            y=alt.value(0),
            color=alt.Color("valor:Q", scale=alt.Scale(scheme="reds")),
            tooltip=["dia_vencimento", "valor"]
        ).properties(height=100)

        st.subheader("📊 Heatmap de Concentração de Vencimentos")
        st.altair_chart(heatmap, use_container_width=True)

        pico = heat["valor"].max()
        st.markdown(f"### 🔥 Maior concentração em um único dia: R$ {pico:,.2f}")