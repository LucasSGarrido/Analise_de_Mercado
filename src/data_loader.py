"""
Carregamento e processamento de dados do Novo CAGED.

Este modulo implementa o pipeline ETL:
1. Leitura dos arquivos .txt (delimitados por ;)
2. Selecao das colunas relevantes
3. Conversao de tipos e limpeza
4. Consolidacao em Parquet para performance
"""

import os
from pathlib import Path
from typing import Optional

import pandas as pd
import numpy as np


# Colunas que vamos manter do Novo CAGED (layout oficial)
COLUNAS_UTILIZADAS = [
    "competenciamov",     # YYYYMM da movimentacao
    "regiao",             # Codigo da regiao
    "uf",                 # Codigo UF (IBGE)
    "municipio",          # Codigo municipio (IBGE)
    "secao",              # Secao CNAE 2.0 (letra)
    "subclasse",          # Subclasse CNAE 2.0 (7 digitos)
    "saldomovimentacao",  # +1 = admissao, -1 = desligamento
    "cbo2002ocupacao",    # Codigo CBO (6 digitos)
    "categoria",          # Tipo: CLT, temporario, etc
    "graudeinstrucao",    # Escolaridade
    "idade",              # Idade do trabalhador
    "sexo",               # 1=Homem, 3=Mulher
    "racacor",            # Raca/cor
    "salario",            # Salario de contratacao/desligamento
    "tamestabjan",        # Tamanho do estabelecimento
    "tipomovimentacao",   # Tipo de admissao/desligamento
    "fonte",              # 1=CAGED, 2=eSocial
]

# Mapeamentos de codigos para nomes
UF_NOMES = {
    11: "Rondonia", 12: "Acre", 13: "Amazonas", 14: "Roraima",
    15: "Para", 16: "Amapa", 17: "Tocantins",
    21: "Maranhao", 22: "Piaui", 23: "Ceara",
    24: "Rio Grande do Norte", 25: "Paraiba", 26: "Pernambuco",
    27: "Alagoas", 28: "Sergipe", 29: "Bahia",
    31: "Minas Gerais", 32: "Espirito Santo", 33: "Rio de Janeiro",
    35: "Sao Paulo",
    41: "Parana", 42: "Santa Catarina", 43: "Rio Grande do Sul",
    50: "Mato Grosso do Sul", 51: "Mato Grosso", 52: "Goias",
    53: "Distrito Federal",
}

REGIAO_NOMES = {
    1: "Norte", 2: "Nordeste", 3: "Sudeste", 4: "Sul", 5: "Centro-Oeste",
}

SEXO_NOMES = {1: "Masculino", 3: "Feminino"}

GRAU_INSTRUCAO = {
    1: "Analfabeto",
    2: "Fundamental Incompleto",
    3: "Fundamental Incompleto",
    4: "Fundamental Completo",
    5: "Medio Incompleto",
    6: "Medio Completo",
    7: "Superior Incompleto",
    8: "Superior Completo",
    9: "Mestrado",
    10: "Doutorado",
    80: "Pos-Graduacao",
}

RACA_COR = {
    1: "Branca", 2: "Preta", 3: "Amarela",
    4: "Parda", 6: "Indigena", 9: "Nao Informado",
}

SECAO_CNAE = {
    "A": "Agricultura e Pecuaria",
    "B": "Industrias Extrativas",
    "C": "Industrias de Transformacao",
    "D": "Eletricidade e Gas",
    "E": "Agua e Saneamento",
    "F": "Construcao",
    "G": "Comercio",
    "H": "Transporte e Armazenagem",
    "I": "Alojamento e Alimentacao",
    "J": "Informacao e Comunicacao",
    "K": "Ativ. Financeiras e Seguros",
    "L": "Atividades Imobiliarias",
    "M": "Ativ. Profissionais e Tecnicas",
    "N": "Ativ. Administrativas",
    "O": "Administracao Publica",
    "P": "Educacao",
    "Q": "Saude e Servicos Sociais",
    "R": "Artes e Esportes",
    "S": "Outras Atividades de Servicos",
    "T": "Servicos Domesticos",
    "U": "Organismos Internacionais",
}


def ler_arquivo_caged(filepath: str, encoding: str = "utf-8") -> pd.DataFrame:
    """Le um arquivo .txt do Novo CAGED e retorna DataFrame filtrado.

    Args:
        filepath: Caminho para o arquivo .txt
        encoding: Encoding do arquivo (default utf-8)

    Returns:
        DataFrame com colunas selecionadas e tipos otimizados
    """
    # Ler com tipos otimizados para economizar memoria
    dtypes = {
        "competenciamov": "int32",
        "regiao": "int8",
        "uf": "int8",
        "municipio": "int32",
        "secao": "str",
        "subclasse": "int32",
        "saldomovimentacao": "int8",
        "cbo2002ocupacao": "int32",
        "categoria": "int8",
        "graudeinstrucao": "int8",
        "idade": "int8",
        "sexo": "int8",
        "racacor": "int8",
        "salario": "float32",
        "tamestabjan": "int16",
        "tipomovimentacao": "int16",
        "fonte": "int8",
    }

    try:
        df = pd.read_csv(
            filepath,
            sep=";",
            encoding=encoding,
            usecols=lambda c: c.lower().replace(" ", "") in [
                col.lower() for col in COLUNAS_UTILIZADAS
            ],
            dtype={k: v for k, v in dtypes.items()},
            low_memory=False,
        )
    except (UnicodeDecodeError, ValueError):
        # Fallback para latin-1 caso o encoding seja diferente
        df = pd.read_csv(
            filepath,
            sep=";",
            encoding="latin-1",
            low_memory=False,
        )

    # Normalizar nomes de colunas (remover espacos, lowercase)
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "")

    # Filtrar apenas as colunas que existem no arquivo
    colunas_existentes = [c for c in COLUNAS_UTILIZADAS if c in df.columns]
    df = df[colunas_existentes].copy()

    return df


def processar_todos_os_meses(data_dir: str) -> pd.DataFrame:
    """Processa todos os arquivos .txt encontrados em data/raw/.

    Percorre a arvore de diretorios buscando arquivos CAGEDMOV*.txt
    e os concatena em um unico DataFrame.

    Args:
        data_dir: Diretorio raiz onde estao os arquivos (data/raw/)

    Returns:
        DataFrame consolidado de todos os meses
    """
    raw_path = Path(data_dir)
    all_files = sorted(raw_path.rglob("CAGEDMOV*.txt"))

    if not all_files:
        # Tentar tambem arquivos .csv caso o usuario tenha convertido
        all_files = sorted(raw_path.rglob("*.txt"))

    if not all_files:
        raise FileNotFoundError(
            f"Nenhum arquivo CAGED encontrado em {raw_path}. "
            "Baixe os microdados de ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED/"
        )

    frames = []
    for f in all_files:
        print(f"Processando: {f.name} ...", end=" ")
        try:
            df = ler_arquivo_caged(str(f))
            frames.append(df)
            print(f"OK ({len(df):,} linhas)")
        except Exception as e:
            print(f"ERRO: {e}")

    if not frames:
        raise ValueError("Nenhum arquivo foi processado com sucesso.")

    df_all = pd.concat(frames, ignore_index=True)
    return df_all


def enriquecer_dados(df: pd.DataFrame) -> pd.DataFrame:
    """Adiciona colunas derivadas e traduz codigos para nomes.

    Args:
        df: DataFrame bruto do CAGED

    Returns:
        DataFrame enriquecido com nomes legíveis e colunas extras
    """
    df = df.copy()

    # Extrair ano e mes da competencia
    if "competenciamov" in df.columns:
        comp = df["competenciamov"].astype(str)
        df["ano"] = comp.str[:4].astype("int16")
        df["mes"] = comp.str[4:6].astype("int8")
        df["competencia"] = pd.to_datetime(
            comp, format="%Y%m", errors="coerce"
        )

    # Mapear nomes
    if "uf" in df.columns:
        df["uf_nome"] = df["uf"].map(UF_NOMES).fillna("Desconhecido")
    if "regiao" in df.columns:
        df["regiao_nome"] = df["regiao"].map(REGIAO_NOMES).fillna("Desconhecido")
    if "sexo" in df.columns:
        df["sexo_nome"] = df["sexo"].map(SEXO_NOMES).fillna("Nao Informado")
    if "graudeinstrucao" in df.columns:
        df["escolaridade"] = df["graudeinstrucao"].map(GRAU_INSTRUCAO).fillna("Nao Informado")
    if "racacor" in df.columns:
        df["raca_nome"] = df["racacor"].map(RACA_COR).fillna("Nao Informado")
    if "secao" in df.columns:
        df["setor"] = df["secao"].map(SECAO_CNAE).fillna("Outros")

    # Classificar tipo de movimentacao
    if "saldomovimentacao" in df.columns:
        df["tipo"] = df["saldomovimentacao"].map(
            {1: "Admissao", -1: "Desligamento"}
        ).fillna("Outro")

    # Faixa etaria
    if "idade" in df.columns:
        bins = [0, 17, 24, 34, 44, 54, 64, 120]
        labels = ["Ate 17", "18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
        df["faixa_etaria"] = pd.cut(
            df["idade"], bins=bins, labels=labels, right=True
        )

    return df


def salvar_parquet(df: pd.DataFrame, output_path: str) -> str:
    """Salva o DataFrame consolidado em formato Parquet.

    Args:
        df: DataFrame a ser salvo
        output_path: Caminho de saida (.parquet)

    Returns:
        Caminho do arquivo salvo
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(str(out), engine="pyarrow", index=False)
    return str(out)


def carregar_parquet(parquet_path: str) -> pd.DataFrame:
    """Carrega o arquivo Parquet consolidado.

    Args:
        parquet_path: Caminho do arquivo .parquet

    Returns:
        DataFrame pronto para analise
    """
    return pd.read_parquet(parquet_path, engine="pyarrow")


def gerar_dados_exemplo(output_path: str, n_registros: int = 500_000) -> str:
    """Gera um dataset sintetico que replica a estrutura do Novo CAGED.

    Usado para desenvolvimento e testes quando os dados reais
    nao estao disponiveis (FTP restrito ao Brasil).

    Args:
        output_path: Caminho de saida
        n_registros: Quantidade de registros a gerar

    Returns:
        Caminho do arquivo salvo
    """
    np.random.seed(42)

    # Gerar competencias (Jan/2025 a Mar/2026)
    competencias = []
    for ano in [2025, 2026]:
        meses_no_ano = 12 if ano == 2025 else 3
        for mes in range(1, meses_no_ano + 1):
            competencias.append(int(f"{ano}{mes:02d}"))

    ufs = list(UF_NOMES.keys())
    regioes = list(REGIAO_NOMES.keys())
    secoes = list(SECAO_CNAE.keys())

    # Distribuicao realista: mais movimentacoes em SP, MG, RJ
    uf_weights = np.array([
        1 if u not in [35, 31, 33, 41, 43, 29, 26] else
        (8 if u == 35 else 4 if u in [31, 33] else 2)
        for u in ufs
    ], dtype=float)
    uf_weights /= uf_weights.sum()

    # Distribuicao realista: mais admissoes que desligamentos em 2025
    # Pesos por mes (nao precisam somar 1 — normalizamos abaixo)
    comp_weights = np.array([
        # 2025: jan-dez
        65, 65, 68, 68, 68, 65, 65, 65, 68, 68, 65, 75,
        # 2026: jan-mar
        68, 68, 69,
    ], dtype=float)
    comp_weights /= comp_weights.sum()

    df = pd.DataFrame({
        "competenciamov": np.random.choice(competencias, n_registros, p=comp_weights),
        "regiao": np.random.choice(regioes, n_registros, p=[0.08, 0.22, 0.38, 0.18, 0.14]),
        "uf": np.random.choice(ufs, n_registros, p=uf_weights),
        "municipio": np.random.randint(1100015, 5300108, n_registros),
        "secao": np.random.choice(secoes, n_registros, p=np.array([
            4, 1, 12, 0.5, 1, 8, 18,
            6, 8, 3, 2, 0.5, 4, 10,
            2, 4, 4, 1, 3, 2, 0.5,
        ]) / np.array([
            4, 1, 12, 0.5, 1, 8, 18,
            6, 8, 3, 2, 0.5, 4, 10,
            2, 4, 4, 1, 3, 2, 0.5,
        ]).sum()),
        "subclasse": np.random.randint(111301, 9999999, n_registros),
        "saldomovimentacao": np.random.choice([1, -1], n_registros, p=[0.55, 0.45]),
        "cbo2002ocupacao": np.random.choice(
            [411010, 521110, 782510, 514320, 313210, 252305, 142210,
             422105, 716610, 414105, 513205, 784205, 223505, 351505,
             354205, 391125, 421105, 262410, 322205, 711125],
            n_registros,
        ),
        "categoria": np.random.choice([1, 2, 3, 4], n_registros, p=[0.85, 0.08, 0.05, 0.02]),
        "graudeinstrucao": np.random.choice(
            [1, 2, 4, 5, 6, 7, 8, 9, 10],
            n_registros,
            p=[0.02, 0.08, 0.10, 0.12, 0.35, 0.08, 0.18, 0.04, 0.03],
        ),
        "idade": np.clip(np.random.normal(32, 10, n_registros).astype(int), 16, 70),
        "sexo": np.random.choice([1, 3], n_registros, p=[0.58, 0.42]),
        "racacor": np.random.choice([1, 2, 4, 9], n_registros, p=[0.40, 0.12, 0.40, 0.08]),
        "salario": 0, # Placeholder
        "tamestabjan": np.random.choice(
            [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
            n_registros,
            p=[0.05, 0.15, 0.15, 0.15, 0.12, 0.10, 0.08, 0.08, 0.07, 0.05],
        ),
        "tipomovimentacao": np.random.choice(
            [10, 20, 30, 40, 50, 60, 70, 80, 90],
            n_registros,
            p=[0.35, 0.15, 0.05, 0.10, 0.05, 0.10, 0.05, 0.10, 0.05],
        ),
        "fonte": np.random.choice([1, 2], n_registros, p=[0.15, 0.85]),
    })

    # --- SALARIOS REALISTAS ---
    # Multiplicadores por escolaridade (Base R$ 1.412)
    instrucao_mult = {
        1: 1.0, 2: 1.1, 3: 1.1, 4: 1.2, 5: 1.3,
        6: 1.6, 7: 1.8, 8: 3.5, 9: 5.0, 10: 7.0, 80: 4.5
    }
    # Multiplicadores por setor
    setor_mult = {
        "K": 2.2, "J": 2.0, "M": 1.8, "Q": 1.6, "D": 1.7, # Financeiro, TI, Saude, Energia
        "G": 1.1, "I": 1.0, "S": 1.1, "F": 1.2, "A": 1.0 # Comercio, Alojamento, Construcao, Agro
    }

    m_inst = df["graudeinstrucao"].map(instrucao_mult).fillna(1.2).values
    m_setor = df["secao"].map(setor_mult).fillna(1.2).values

    # Base log-normal com variabilidade
    salario_base = 1412.0
    noise = np.random.lognormal(0, 0.25, n_registros)
    df["salario"] = (salario_base * m_inst * m_setor * noise).clip(1412, 80000).round(2)


    # Garantir tipos compactos
    df["competenciamov"] = df["competenciamov"].astype("int32")
    df["regiao"] = df["regiao"].astype("int8")
    df["uf"] = df["uf"].astype("int8")
    df["municipio"] = df["municipio"].astype("int32")
    df["saldomovimentacao"] = df["saldomovimentacao"].astype("int8")
    df["cbo2002ocupacao"] = df["cbo2002ocupacao"].astype("int32")
    df["categoria"] = df["categoria"].astype("int8")
    df["graudeinstrucao"] = df["graudeinstrucao"].astype("int8")
    df["idade"] = df["idade"].astype("int8")
    df["sexo"] = df["sexo"].astype("int8")
    df["racacor"] = df["racacor"].astype("int8")
    df["salario"] = df["salario"].astype("float32")
    df["tamestabjan"] = df["tamestabjan"].astype("int16")
    df["tipomovimentacao"] = df["tipomovimentacao"].astype("int16")
    df["fonte"] = df["fonte"].astype("int8")

    # Enriquecer com nomes
    df = enriquecer_dados(df)

    return salvar_parquet(df, output_path)


# Dicionario de CBOs mais comuns (top 20 do CAGED)
CBO_NOMES = {
    411010: "Auxiliar de Escritorio",
    521110: "Vendedor de Comercio Varejista",
    782510: "Motorista de Caminhao",
    514320: "Faxineiro",
    313210: "Tecnico em Contabilidade",
    252305: "Advogado",
    142210: "Gerente de Producao",
    422105: "Recepcionista",
    716610: "Pedreiro",
    414105: "Almoxarife",
    513205: "Cozinheiro",
    784205: "Embalador a Mao",
    223505: "Cirurgiao Dentista",
    351505: "Tecnico em Informatica",
    354205: "Agente de Vendas",
    391125: "Operador de Producao",
    421105: "Caixa",
    262410: "Jornalista",
    322205: "Tecnico em Enfermagem",
    711125: "Soldador",
}
