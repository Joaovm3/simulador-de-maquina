"""
Gera especificação textual de uma máquina de dois registradores:
  MÁQUINA = ( M^2, I, O, <Funções de entrada>, <Funções de saída>, {Operações}, {Testes} )

• Conjuntos:
    M = {0, 1, ..., m_max}
    I = {0, 1, ..., i_max}
    O = {0, 1, ..., o_max}
  com m_max, i_max, o_max ∈ [1, 16]

• Biblioteca de componentes (pré-definidos) — selecione quais incluir.
  As operações usam aritmética saturante no intervalo permitido (piso=0, teto=m_max).

Modo de uso:
  - Interativo:  python3 gera_maquina.py
  - Não interativo (exemplo):
        python3 gera_maquina.py \
          --nome dois_reg --mem 8 --inp 8 --out 8 \
          --in-fns armazenar_a,armazenar_b \
          --out-fns retorna_a,retorna_b \
          --ops adiciona_a,subtrai_a,adiciona_b,subtrai_b \
          --tests a_zero,b_zero,a_igual_b
"""

from dataclasses import dataclass
from typing import Dict, List, Callable, Tuple, Optional
import argparse
import sys
import textwrap

# ---------------------------------------------------------------------
# Catálogo (pré-definido) de funções/operadores/testes
# ---------------------------------------------------------------------

@dataclass(frozen=True)
class EntradaFn:  # I -> M^2
    name: str
    desc_template: str  # usa {I},{M2}
    def render(self, I: str, M2: str) -> str:
        return self.desc_template.format(I=I, M2=M2)

@dataclass(frozen=True)
class SaidaFn:  # M^2 -> O
    name: str
    desc_template: str  # usa {M2},{O}, talvez {M}
    def render(self, M2: str, O: str, M: str) -> str:
        return self.desc_template.format(M2=M2, O=O, M=M)

@dataclass(frozen=True)
class Operacao:  # M^2 -> M^2
    name: str
    desc_template: str  # usa {M2}, {sat}
    def render(self, M2: str, sat: str) -> str:
        return self.desc_template.format(M2=M2, sat=sat)

@dataclass(frozen=True)
class Teste:  # M^2 -> {verdadeiro, falso}
    name: str
    desc_template: str  # usa {M2}
    def render(self, M2: str) -> str:
        return self.desc_template.format(M2=M2)

# Funções de entrada (I -> M^2)
ENTRADA_FNS: Dict[str, EntradaFn] = {
    "armazenar_a": EntradaFn(
        "armazenar_a",
        "armazenar_a: {I} → {M2} é a função de entrada tal que, ∀x∈{I}:  armazenar_a(x) = (x, 0)."
    ),
    "armazenar_b": EntradaFn(
        "armazenar_b",
        "armazenar_b: {I} → {M2} é a função de entrada tal que, ∀x∈{I}:  armazenar_b(x) = (0, x)."
    ),
    "duplicar": EntradaFn(
        "duplicar",
        "duplicar: {I} → {M2} é a função de entrada tal que, ∀x∈{I}:  duplicar(x) = (x, x)."
    ),
    "zerar": EntradaFn(
        "zerar",
        "zerar: {I} → {M2} é a função de entrada tal que, ∀x∈{I}:  zerar(x) = (0, 0)."
    ),
}

# Funções de saída (M^2 -> O)
SAIDA_FNS: Dict[str, SaidaFn] = {
    "retorna_a": SaidaFn(
        "retorna_a",
        "retorna_a: {M2} → {O} é a função de saída tal que, ∀(a,b)∈{M2}:  retorna_a(a,b) = a."
    ),
    "retorna_b": SaidaFn(
        "retorna_b",
        "retorna_b: {M2} → {O} é a função de saída tal que, ∀(a,b)∈{M2}:  retorna_b(a,b) = b."
    ),
    "soma": SaidaFn(
        "soma",
        "soma: {M2} → {O} é a função de saída tal que, ∀(a,b)∈{M2}:  soma(a,b) = a+b (se a+b>{M}ₘₐₓ, considere truncar/ajustar conforme o contexto)."
    ),
    "max": SaidaFn(
        "max",
        "max: {M2} → {O} tal que, ∀(a,b)∈{M2}:  max(a,b) = maior(a,b)."
    ),
    "min": SaidaFn(
        "min",
        "min: {M2} → {O} tal que, ∀(a,b)∈{M2}:  min(a,b) = menor(a,b)."
    ),
}

# Operações (M^2 -> M^2), com aritmética saturante
OPS: Dict[str, Operacao] = {
    "adiciona_a": Operacao(
        "adiciona_a",
        "adiciona_a: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  adiciona_a(a,b) = ({sat}↑(a+1), b)."
    ),
    "subtrai_a": Operacao(
        "subtrai_a",
        "subtrai_a: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  subtrai_a(a,b) = ({sat}↓(a-1), b)."
    ),
    "adiciona_b": Operacao(
        "adiciona_b",
        "adiciona_b: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  adiciona_b(a,b) = (a, {sat}↑(b+1))."
    ),
    "subtrai_b": Operacao(
        "subtrai_b",
        "subtrai_b: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  subtrai_b(a,b) = (a, {sat}↓(b-1))."
    ),
    "troca": Operacao(
        "troca",
        "troca: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  troca(a,b) = (b, a)."
    ),
    "zera_a": Operacao(
        "zera_a",
        "zera_a: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  zera_a(a,b) = (0, b)."
    ),
    "zera_b": Operacao(
        "zera_b",
        "zera_b: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  zera_b(a,b) = (a, 0)."
    ),
    "transf_a_para_b": Operacao(
        "transf_a_para_b",
        "transf_a_para_b: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  transf_a_para_b(a,b) = (0, {sat}↑(b+a))."
    ),
    "transf_b_para_a": Operacao(
        "transf_b_para_a",
        "transf_b_para_a: {M2} → {M2} tal que, ∀(a,b)∈{M2}:  transf_b_para_a(a,b) = ({sat}↑(a+b), 0)."
    ),
}

# Testes (M^2 -> {verdadeiro, falso})
TESTES: Dict[str, Teste] = {
    "a_zero": Teste(
        "a_zero",
        "a_zero: {M2} → {{ verdadeiro, falso }} tal que, ∀(a,b)∈{M2}:  a_zero(a,b)=verdadeiro se a=0; falso, caso contrário."
    ),
    "b_zero": Teste(
        "b_zero",
        "b_zero: {M2} → {{ verdadeiro, falso }} tal que, ∀(a,b)∈{M2}:  b_zero(a,b)=verdadeiro se b=0; falso, caso contrário."
    ),
    "a_igual_b": Teste(
        "a_igual_b",
        "a_igual_b: {M2} → {{ verdadeiro, falso }} tal que, ∀(a,b)∈{M2}:  a_igual_b(a,b)=verdadeiro se a=b; falso, caso contrário."
    ),
    "a_menor_b": Teste(
        "a_menor_b",
        "a_menor_b: {M2} → {{ verdadeiro, falso }} tal que, ∀(a,b)∈{M2}:  a_menor_b(a,b)=verdadeiro se a<b; falso, caso contrário."
    ),
    "b_menor_a": Teste(
        "b_menor_a",
        "b_menor_a: {M2} → {{ verdadeiro, falso }} tal que, ∀(a,b)∈{M2}:  b_menor_a(a,b)=verdadeiro se b<a; falso, caso contrário."
    ),
}

# ---------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------

def clamp_desc(m_max: int) -> str:
    return (f"↑,↓ denotam saturação em [0,{m_max}] "
            f"(isto é, x↑ = min(x,{m_max}) e x↓ = max(x,0))")

def lista_rotulada(opcoes: List[str]) -> str:
    return "\n".join(f"[{i+1}] {name}" for i, name in enumerate(opcoes))

def parse_multiescolha(s: str, universo: List[str]) -> List[str]:
    """Aceita '1,3-5,7' ou nomes separados por vírgula."""
    s = s.strip()
    if not s:
        return []
    escolhidos: List[str] = []
    itens = [p.strip() for p in s.split(",")]
    for it in itens:
        if "-" in it and it.replace("-", "").replace(" ", "").isdigit():
            a, b = [int(x) for x in it.split("-")]
            for k in range(a, b+1):
                if 1 <= k <= len(universo):
                    escolhidos.append(universo[k-1])
        elif it.isdigit():
            k = int(it)
            if 1 <= k <= len(universo):
                escolhidos.append(universo[k-1])
        else:
            # tratar como nome literal
            if it in universo:
                escolhidos.append(it)
    # remover duplicatas preservando ordem
    seen = set()
    out = []
    for x in escolhidos:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out

# ---------------------------------------------------------------------
# Geração do texto
# ---------------------------------------------------------------------

def gerar_texto(
    nome: str,
    m_max: int, i_max: int, o_max: int,
    in_fns: List[str],
    out_fns: List[str],
    ops: List[str],
    testes: List[str],
) -> str:

    M  = f"M = {{0, 1, ..., {m_max}}}"
    I  = f"I = {{0, 1, ..., {i_max}}}"
    O  = f"O = {{0, 1, ..., {o_max}}}"
    M2 = "M^2"
    sat = "sat"

    cabeca = f"{nome} = ({M2}, I, O, " \
             f"{', '.join(in_fns) if in_fns else '∅'}, " \
             f"{', '.join(out_fns) if out_fns else '∅'}, " \
             f"{{{', '.join(ops)}}}, " \
             f"{{{', '.join(testes)}}})"

    onde = "onde:\n" \
           f"{M} é o conjunto de valores de memória por registrador;\n" \
           f"{I} é o conjunto de valores de entrada;\n" \
           f"{O} é o conjunto de valores de saída;\n" \
           f"{M2} = M × M.\n"

    satnota = f"Convenção: {clamp_desc(m_max)}."

    # blocos de definições
    defs = []

    # Entrada
    for f in in_fns:
        defs.append( ENTRADA_FNS[f].render(I=I, M2=M2) )

    # Saída
    for f in out_fns:
        defs.append( SAIDA_FNS[f].render(M2=M2, O=O, M='M') )

    # Operações
    for op in ops:
        defs.append( OPS[op].render(M2=M2, sat="sat") )

    # Testes
    for t in testes:
        defs.append( TESTES[t].render(M2=M2) )

    corpo = "\n\n".join(defs)

    # nota explicando 'sat'
    if any(x in ops for x in ("adiciona_a","subtrai_a","adiciona_b","subtrai_b","transf_a_para_b","transf_b_para_a")):
        corpo += "\n\n" + f"Nota ({sat}): {clamp_desc(m_max)}"

    texto = cabeca + "\n\n" + onde + "\n" + corpo
    return textwrap.dedent(texto).strip()

# ---------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------

def run_interativo():
    print("\nGerador de Máquina (dois registradores) — Formato textual\n")

    nome = input("Nome da máquina (ex.: dois_reg): ").strip() or "maquina"

    def pede_nat(rotulo: str) -> int:
        while True:
            try:
                v = int(input(f"{rotulo} (1..16): ").strip())
                if 1 <= v <= 16: return v
            except Exception:
                pass
            print("Valor inválido. Informe um inteiro entre 1 e 16.")
    m_max = pede_nat("Conjunto de valores de memória (máximo M)")
    i_max = pede_nat("Conjunto de valores de entrada (máximo I)")
    o_max = pede_nat("Conjunto de valores de saída (máximo O)")

    # Escolha de funções/ops/testes
    def escolhe(rotulo: str, universo: Dict[str, object], minimo: int = 0) -> List[str]:
        nomes = list(universo.keys())
        print(f"\n{rotulo}:")
        print(lista_rotulada(nomes))
        print("Digite números, intervalos ou nomes separados por vírgula (ex.: 1,3-5,7).")
        s = input("Sua seleção: ")
        escolhidos = parse_multiescolha(s, nomes)
        if len(escolhidos) < minimo:
            print(f"Selecione ao menos {minimo}.")
            return escolhe(rotulo, universo, minimo)
        return escolhidos

    in_fns = escolhe("Funções de ENTRADA (I→M^2)", ENTRADA_FNS)
    out_fns = escolhe("Funções de SAÍDA (M^2→O)", SAIDA_FNS)
    ops     = escolhe("OPERAÇÕES (M^2→M^2) — mínimo 4", OPS, minimo=4)
    testes  = escolhe("TESTES (M^2→{verdadeiro,falso}) — mínimo 3", TESTES, minimo=3)

    print("\n" + "="*72 + "\n")
    texto = gerar_texto(nome, m_max, i_max, o_max, in_fns, out_fns, ops, testes)
    print(texto)
    print("\n" + "="*72 + "\n")
    print("Copie o bloco acima para seu relatório/arquivo. Fim.")

def run_flags():
    # Filter out the -f argument added by the Colab kernel
    if "-f" in sys.argv:
        sys.argv = sys.argv[:sys.argv.index("-f")] + sys.argv[sys.argv.index("-f")+2:]

    parser = argparse.ArgumentParser(description="Gerador de máquina (texto matemático).")
    parser.add_argument("--nome", default="maquina")
    parser.add_argument("--mem", type=int, required=False, help="m_max em [1,16]")
    parser.add_argument("--inp", type=int, required=False, help="i_max em [1,16]")
    parser.add_argument("--out", dest="out_", type=int, required=False, help="o_max em [1,16]")
    parser.add_argument("--in-fns", default="", help="lista: armazenar_a,armazenar_b,duplicar,zerar")
    parser.add_argument("--out-fns", default="", help="lista: retorna_a,retorna_b,soma,max,min")
    parser.add_argument("--ops", default="", help="mínimo 4 — vide catálogo em código")
    parser.add_argument("--tests", default="", help="mínimo 3 — vide catálogo em código")
    parser.add_argument("--catalogo", action="store_true", help="Mostra os nomes válidos e sai.")
    args = parser.parse_args()

    if args.catalogo:
        print("Entrada (I→M^2):", ", ".join(ENTRADA_FNS.keys()))
        print("Saída   (M^2→O):", ", ".join(SAIDA_FNS.keys()))
        print("Operações       :", ", ".join(OPS.keys()))
        print("Testes          :", ", ".join(TESTES.keys()))
        sys.exit(0)

    if args.mem is None or args.inp is None or args.out_ is None:
        print("Sem todos os parâmetros numéricos. Entrando no modo interativo...\n")
        return run_interativo()

    for label, v in (("mem", args.mem), ("inp", args.inp), ("out", args.out_)):
        if not (1 <= v <= 16):
            raise SystemExit(f"--{label} deve estar em [1,16].")

    def split_ok(s: str) -> List[str]:
        s = s.strip()
        if not s: return []
        return [x.strip() for x in s.split(",") if x.strip()]

    in_fns = split_ok(args.in_fns)
    out_fns = split_ok(args.out_fns)
    ops = split_ok(args.ops)
    testes = split_ok(args.tests)

    if len(ops) < 4:
        raise SystemExit("Erro: --ops deve incluir ao menos 4 nomes válidos.")
    if len(testes) < 3:
        raise SystemExit("Erro: --tests deve incluir ao menos 3 nomes válidos.")

    # valida nomes
    for x in in_fns:
        if x not in ENTRADA_FNS: raise SystemExit(f"Entrada inválida: {x}")
    for x in out_fns:
        if x not in SAIDA_FNS: raise SystemExit(f"Saída inválida: {x}")
    for x in ops:
        if x not in OPS: raise SystemExit(f"Operação inválida: {x}")
    for x in testes:
        if x not in TESTES: raise SystemExit(f"Teste inválida: {x}")

    texto = gerar_texto(args.nome, args.mem, args.inp, args.out_, in_fns, out_fns, ops, testes)
    print(texto)

if __name__ == "__main__":
    # Se flags suficientes foram dadas, usa-as; senão, cai no modo interativo.
    try:
        run_flags()
    except SystemExit as e:
        # argparse usará SystemExit para mensagens; deixe propagar
        raise
    except Exception as ex:
        print(f"Erro: {ex}")
        sys.exit(1)