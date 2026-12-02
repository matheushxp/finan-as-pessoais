from datetime import date
from decimal import Decimal

import pytest
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError

from financas.models import Categoria, Conta, Transacao


@pytest.fixture
def conta():
    return Conta.objects.create(nome="Nubank")


@pytest.fixture
def categoria():
    return Categoria.objects.create(nome="Mercado")


def dados_transacao(conta, categoria, **extras):
    dados = {
        "conta": conta,
        "categoria": categoria,
        "descricao": "Compra do mês",
        "valor": Decimal("150.75"),
        "tipo": Transacao.Tipo.DESPESA,
        "data": date(2026, 11, 1),
    }
    dados.update(extras)
    return dados


@pytest.mark.django_db
class TestConta:
    def test_str_retorna_nome(self, conta):
        assert str(conta) == "Nubank"

    def test_saldo_inicial_padrao_eh_zero(self, conta):
        conta.refresh_from_db()
        assert conta.saldo_inicial == Decimal("0")

    def test_criada_em_preenchido_automaticamente(self, conta):
        assert conta.criada_em is not None


@pytest.mark.django_db
class TestCategoria:
    def test_str_retorna_nome(self, categoria):
        assert str(categoria) == "Mercado"

    def test_nome_deve_ser_unico(self, categoria):
        with pytest.raises(IntegrityError):
            Categoria.objects.create(nome="Mercado")


@pytest.mark.django_db
class TestTransacao:
    def test_str(self, conta, categoria):
        t = Transacao.objects.create(**dados_transacao(conta, categoria))
        assert str(t) == "Compra do mês (150.75)"

    def test_tipos(self):
        assert Transacao.Tipo.RECEITA == "R"
        assert Transacao.Tipo.DESPESA == "D"

    def test_valor_sem_perda_de_precisao(self, conta, categoria):
        t = Transacao.objects.create(
            **dados_transacao(conta, categoria, valor=Decimal("1234567890.12"))
        )
        t.refresh_from_db()
        assert t.valor == Decimal("1234567890.12")

    def test_transacao_valida_passa_na_validacao(self, conta, categoria):
        Transacao(**dados_transacao(conta, categoria)).full_clean()

    def test_valor_minimo_eh_um_centavo(self, conta, categoria):
        t = Transacao(**dados_transacao(conta, categoria, valor=Decimal("0")))
        with pytest.raises(ValidationError):
            t.full_clean()

    def test_conta_acessa_suas_transacoes(self, conta, categoria):
        Transacao.objects.create(**dados_transacao(conta, categoria))
        assert conta.transacoes.count() == 1

    def test_apagar_conta_apaga_transacoes(self, conta, categoria):
        Transacao.objects.create(**dados_transacao(conta, categoria))
        conta.delete()
        assert Transacao.objects.count() == 0

    def test_nao_pode_apagar_categoria_em_uso(self, conta, categoria):
        Transacao.objects.create(**dados_transacao(conta, categoria))
        with pytest.raises(ProtectedError):
            categoria.delete()

    def test_ordenadas_da_mais_recente_para_mais_antiga(self, conta, categoria):
        antiga = Transacao.objects.create(
            **dados_transacao(conta, categoria, data=date(2026, 1, 1))
        )
        nova = Transacao.objects.create(**dados_transacao(conta, categoria, data=date(2026, 6, 1)))
        assert list(Transacao.objects.all()) == [nova, antiga]


@pytest.mark.parametrize("model", [Conta, Categoria, Transacao])
def test_models_registrados_no_admin(model):
    assert admin.site.is_registered(model)
