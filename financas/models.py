from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Conta(models.Model):
    nome = models.CharField(max_length=100)
    saldo_inicial = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    criada_em = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nome


class Categoria(models.Model):
    nome = models.CharField(max_length=50, unique=True)
    descricao = models.TextField(blank=True)

    def __str__(self):
        return self.nome


class Transacao(models.Model):
    class Tipo(models.TextChoices):
        RECEITA = "R", "Receita"
        DESPESA = "D", "Despesa"

    conta = models.ForeignKey(Conta, on_delete=models.CASCADE, related_name="transacoes")
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="transacoes")
    descricao = models.CharField(max_length=200)
    valor = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    tipo = models.CharField(max_length=1, choices=Tipo.choices)
    data = models.DateField()
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data"]

    def __str__(self):
        return f"{self.descricao} ({self.valor})"
