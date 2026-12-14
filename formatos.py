"""
Funções de apoio: formatação de valores para a tela (filtros do Jinja)
e leitura/validação dos campos dos formulários.
"""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import request, url_for

# Os cargos ficam gravados em inglês, como vieram do CSV
CARGOS = {"Director": "Direção", "Writer": "Roteiro"}
PAPEIS = {"Director": "Diretor(a)", "Writer": "Roteirista"}


# -------------------------------------------------------------
# Filtros usados nos templates
# -------------------------------------------------------------
def numero(v):
    """33600 -> 33.600"""
    if v is None or v == "":
        return "—"
    return f"{int(v):,}".replace(",", ".")


def dinheiro(v):
    """165000000.00 -> 165.000.000"""
    if v is None:
        return "—"
    v = Decimal(v)
    inteiro = int(v)
    centavos = int((v - inteiro) * 100)
    texto = f"{inteiro:,}".replace(",", ".")
    return f"{texto},{centavos:02d}" if centavos else texto


def nota(v):
    """Decimal('8.7') -> 8,7"""
    if v is None:
        return "—"
    return f"{Decimal(v):.1f}".replace(".", ",")


def data_br(v):
    if not v:
        return "—"
    if isinstance(v, (date, datetime)):
        return v.strftime("%d/%m/%Y")
    return str(v)


def cargo(v):
    return CARGOS.get(v, v)


def papel(v):
    return PAPEIS.get(v, v)


def efeito(tabela, qtd, singular, plural, regra):
    """Uma linha do quadro "O que mais muda no banco" da página de exclusão."""
    if qtd:
        frase = (singular if qtd == 1 else plural).format(n=numero(qtd))
    else:
        frase = "nenhum registro ligado"
    return {"tabela": tabela, "qtd": qtd, "frase": frase, "regra": regra}


def registrar_filtros(app):
    app.add_template_filter(numero)
    app.add_template_filter(dinheiro)
    app.add_template_filter(nota)
    app.add_template_filter(data_br)
    app.add_template_filter(cargo)
    app.add_template_filter(papel)

    @app.template_global()
    def url_com(**novos):
        """URL da página atual trocando alguns parâmetros (usada na paginação e nos filtros)."""
        args = request.args.to_dict()
        args.update(novos)
        args = {k: v for k, v in args.items() if v not in (None, "")}
        return url_for(request.endpoint, **(request.view_args or {}), **args)


# -------------------------------------------------------------
# Leitura dos formulários
# -------------------------------------------------------------
class Formulario:
    """Lê os campos de request.form, valida e junta os erros num dicionário."""

    def __init__(self, dados):
        self.dados = dados
        self.erros = {}
        self.valores = {}

    def texto(self, campo, obrigatorio=False, maximo=None):
        v = (self.dados.get(campo) or "").strip()
        if obrigatorio and not v:
            self.erros[campo] = "Preencha este campo."
        elif maximo and len(v) > maximo:
            self.erros[campo] = f"Use no máximo {maximo} caracteres."
        self.valores[campo] = v or None
        return v or None

    def inteiro(self, campo, minimo=None, maximo=None, obrigatorio=False):
        bruto = (self.dados.get(campo) or "").strip()
        if not bruto:
            if obrigatorio:
                self.erros[campo] = "Preencha este campo."
            self.valores[campo] = None
            return None
        try:
            v = int(bruto)
        except ValueError:
            self.erros[campo] = "Digite um número inteiro."
            self.valores[campo] = bruto
            return None
        if (minimo is not None and v < minimo) or (maximo is not None and v > maximo):
            self.erros[campo] = f"Use um valor entre {minimo} e {maximo}."
        self.valores[campo] = v
        return v

    def decimal(self, campo, minimo=None, maximo=None, obrigatorio=False):
        bruto = (self.dados.get(campo) or "").strip()
        if not bruto:
            if obrigatorio:
                self.erros[campo] = "Preencha este campo."
            self.valores[campo] = None
            return None
        normalizado = bruto
        if "," in normalizado:  # formato brasileiro: 1.500.000,50
            normalizado = normalizado.replace(".", "").replace(",", ".")
        try:
            v = Decimal(normalizado)
        except InvalidOperation:
            self.erros[campo] = "Digite um número válido."
            self.valores[campo] = bruto
            return None
        if (minimo is not None and v < minimo) or (maximo is not None and v > maximo):
            self.erros[campo] = f"Use um valor entre {minimo} e {maximo}."
        self.valores[campo] = v
        return v

    def data(self, campo):
        bruto = (self.dados.get(campo) or "").strip()
        if not bruto:
            self.valores[campo] = None
            return None
        try:
            v = datetime.strptime(bruto, "%Y-%m-%d").date()
        except ValueError:
            self.erros[campo] = "Data inválida."
            self.valores[campo] = bruto
            return None
        self.valores[campo] = v
        return v

    def duracao(self, campo):
        """Aceita '1h 38m', '1h38m', '98m', '98' (minutos) ou '1:38' e grava como '1h 38m'."""
        bruto = (self.dados.get(campo) or "").strip()
        if not bruto:
            self.valores[campo] = None
            return None
        v = normalizar_duracao(bruto)
        if v is None:
            self.erros[campo] = "Use o formato 1h 38m (ou só os minutos, ex.: 98)."
            self.valores[campo] = bruto
            return None
        self.valores[campo] = v
        return v

    @property
    def ok(self):
        return not self.erros


def normalizar_duracao(texto):
    t = texto.strip().lower().replace(" ", "")
    horas = minutos = None
    m = re.fullmatch(r"(\d+)h(?:(\d+)m(?:in)?)?", t)
    if m:
        horas, minutos = int(m.group(1)), int(m.group(2) or 0)
    elif re.fullmatch(r"\d+(?:m|min)?", t):
        total = int(re.match(r"\d+", t).group())
        horas, minutos = divmod(total, 60)
    elif re.fullmatch(r"\d+:\d{1,2}", t):
        h, mi = t.split(":")
        horas, minutos = int(h), int(mi)
    if horas is None or minutos >= 60 or (horas == 0 and minutos == 0):
        return None
    if horas and minutos:
        return f"{horas}h {minutos}m"
    if horas:
        return f"{horas}h"
    return f"{minutos}m"


ID_FILME = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
