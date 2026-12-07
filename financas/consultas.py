"""Consultas sobre as finanças, calculadas dentro do banco de dados.

Regra de ouro deste módulo: somas e agrupamentos são feitos pelo banco (com
aggregate/annotate), e não com loops em Python. Assim cada função faz poucas
consultas, não importa quantas transações existam.
"""

from decimal import Decimal

from django.db.models import DecimalField, F, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce

from .models import Conta, Transacao

# Zero no formato de dinheiro. Usado pelo Coalesce: quando não há nada para
# somar, o Sum devolve None, e o Coalesce troca esse None por zero.
# O output_field diz ao Django que o resultado é um Decimal com 2 casas.
ZERO = Value(Decimal("0"), output_field=DecimalField(max_digits=12, decimal_places=2))


def _soma_por_tipo(tipo: str, caminho: str = "") -> Coalesce:
    """Monta a expressão "soma dos valores de um tipo, ou zero se não houver nenhum".

    `caminho` é o prefixo para chegar até a transação. Ele fica vazio quando a
    consulta já parte das transações, e vale "transacoes__" quando parte da
    Conta (usando o related_name definido no model).
    """
    return Coalesce(
        Sum(f"{caminho}valor", filter=Q(**{f"{caminho}tipo": tipo})),
        ZERO,
    )


def saldo_da_conta(conta: Conta) -> Decimal:
    """saldo_inicial + soma das receitas - soma das despesas dessa conta."""
    # Uma única consulta calcula as duas somas ao mesmo tempo, graças ao
    # filter=Q(...) dentro de cada Sum. O aggregate devolve um dicionário.
    somas = conta.transacoes.aggregate(
        receitas=_soma_por_tipo(Transacao.Tipo.RECEITA),
        despesas=_soma_por_tipo(Transacao.Tipo.DESPESA),
    )
    return conta.saldo_inicial + somas["receitas"] - somas["despesas"]


def contas_com_saldo() -> QuerySet[Conta]:
    """Todas as contas, cada uma com um atributo extra `.saldo`.

    Usa annotate em vez de chamar saldo_da_conta() em um loop: o loop faria
    1 consulta por conta (o problema N+1), e aqui é 1 consulta para todas.
    """
    caminho = "transacoes__"
    return Conta.objects.annotate(
        saldo=F("saldo_inicial")
        + _soma_por_tipo(Transacao.Tipo.RECEITA, caminho)
        - _soma_por_tipo(Transacao.Tipo.DESPESA, caminho)
    )


def _despesas_do_mes(ano: int, mes: int) -> QuerySet[Transacao]:
    """Filtro reaproveitado pelas duas funções abaixo."""
    return Transacao.objects.filter(
        tipo=Transacao.Tipo.DESPESA,
        data__year=ano,
        data__month=mes,
    )


def gastos_do_mes(ano: int, mes: int) -> Decimal:
    """Soma de todas as despesas do mês (de todas as contas)."""
    resultado = _despesas_do_mes(ano, mes).aggregate(total=Coalesce(Sum("valor"), ZERO))
    return resultado["total"]


def total_por_categoria(ano: int, mes: int) -> dict[str, Decimal]:
    """Despesas do mês agrupadas por categoria: {"Mercado": Decimal(...), ...}

    values("categoria__nome") seguido de annotate(...) vira um GROUP BY no SQL:
    uma linha por categoria, com a soma das despesas dela.
    """
    linhas = (
        _despesas_do_mes(ano, mes)
        .values("categoria__nome")
        .annotate(total=Sum("valor"))
        .order_by("-total")
    )
    return {linha["categoria__nome"]: linha["total"] for linha in linhas}
