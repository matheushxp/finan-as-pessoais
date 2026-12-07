from datetime import date
from decimal import Decimal

import pytest

from financas.consultas import (
    contas_com_saldo,
    gastos_do_mes,
    saldo_da_conta,
    total_por_categoria,
)
from financas.models import Categoria, Conta, Transacao

RECEITA = Transacao.Tipo.RECEITA
DESPESA = Transacao.Tipo.DESPESA


@pytest.fixture
def cenario():
    """Cria um cenário com 2 contas, 3 categorias e 5 transações."""
    nubank = Conta.objects.create(nome="Nubank", saldo_inicial=Decimal("1000"))
    itau = Conta.objects.create(nome="Itaú")
    salario = Categoria.objects.create(nome="Salário")
    mercado = Categoria.objects.create(nome="Mercado")
    lazer = Categoria.objects.create(nome="Lazer")

    def transacao(conta, categoria, valor, tipo, data):
        Transacao.objects.create(
            conta=conta,
            categoria=categoria,
            descricao=f"{categoria.nome} {data}",
            valor=Decimal(valor),
            tipo=tipo,
            data=data,
        )

    transacao(nubank, salario, "3000", RECEITA, date(2026, 11, 5))
    transacao(nubank, mercado, "200.50", DESPESA, date(2026, 11, 10))
    transacao(nubank, lazer, "100", DESPESA, date(2026, 11, 20))
    transacao(nubank, mercado, "50", DESPESA, date(2026, 10, 15))  # outro mês
    transacao(itau, mercado, "30", DESPESA, date(2026, 11, 12))

    return {"nubank": nubank, "itau": itau}


@pytest.mark.django_db
class TestSaldoDaConta:
    def test_saldo_inicial_mais_receitas_menos_despesas(self, cenario):
        # 1000 + 3000 - 200.50 - 100 - 50
        assert saldo_da_conta(cenario["nubank"]) == Decimal("3649.50")

    def test_saldo_pode_ficar_negativo(self, cenario):
        assert saldo_da_conta(cenario["itau"]) == Decimal("-30")

    def test_conta_sem_transacoes_tem_saldo_inicial(self):
        caixa = Conta.objects.create(nome="Caixa", saldo_inicial=Decimal("500"))
        assert saldo_da_conta(caixa) == Decimal("500")

    def test_retorna_decimal(self, cenario):
        assert isinstance(saldo_da_conta(cenario["nubank"]), Decimal)

    def test_faz_uma_unica_consulta(self, cenario, django_assert_num_queries):
        with django_assert_num_queries(1):
            saldo_da_conta(cenario["nubank"])


@pytest.mark.django_db
class TestContasComSaldo:
    def test_cada_conta_tem_atributo_saldo(self, cenario):
        saldos = {conta.nome: conta.saldo for conta in contas_com_saldo()}
        assert saldos == {"Nubank": Decimal("3649.50"), "Itaú": Decimal("-30")}

    def test_inclui_conta_sem_transacoes(self, cenario):
        Conta.objects.create(nome="Caixa", saldo_inicial=Decimal("500"))
        saldos = {conta.nome: conta.saldo for conta in contas_com_saldo()}
        assert saldos["Caixa"] == Decimal("500")

    def test_faz_uma_unica_consulta_para_todas_as_contas(self, cenario, django_assert_num_queries):
        with django_assert_num_queries(1):
            [conta.saldo for conta in contas_com_saldo()]


@pytest.mark.django_db
class TestGastosDoMes:
    def test_soma_apenas_despesas_do_mes(self, cenario):
        # 200.50 + 100 + 30 (a receita e a despesa de outubro ficam de fora)
        assert gastos_do_mes(2026, 11) == Decimal("330.50")

    def test_outro_mes(self, cenario):
        assert gastos_do_mes(2026, 10) == Decimal("50")

    def test_mes_sem_gastos_retorna_zero(self, cenario):
        resultado = gastos_do_mes(2026, 1)
        assert resultado == Decimal("0")
        assert isinstance(resultado, Decimal)


@pytest.mark.django_db
class TestTotalPorCategoria:
    def test_despesas_do_mes_agrupadas_por_categoria(self, cenario):
        assert total_por_categoria(2026, 11) == {
            "Mercado": Decimal("230.50"),
            "Lazer": Decimal("100"),
        }

    def test_mes_sem_gastos_retorna_dicionario_vazio(self, cenario):
        assert total_por_categoria(2026, 1) == {}
