# Observatorio do Emprego Brasil (CAGED 2025-2026)

Dashboard de alta performance para analise do mercado de trabalho brasileiro utilizando microdados do **Novo CAGED**. Desenvolvido com foco em Data Science, Engenharia de Dados e Forecasting.

https://d3q65lmbdbgw7yh3iywkz7.streamlit.app

![Status](https://img.shields.io/badge/Status-Concluido-success?style=for-the-badge)
![Tech](https://img.shields.io/badge/Tech-Streamlit%20%7C%20Pandas%20%7C%20Prophet%20%7C%20Parquet-blue?style=for-the-badge)

## 🚀 Funcionalidades
- **Pipeline ETL Otimizado:** Ingestao de microdados e conversao para formato Parquet (80% mais leve que CSV).
- **Visao 360 do Emprego:** Analises regionais (UFs), setoriais (CNAE), salariais e demograficas.
- **Inteligencia Preditiva:** Previsao de tendencia de saldo de empregos usando o modelo **Prophet (Meta)**.
- **Design Cyber Emerald:** Interface moderna em Dark Mode com foco em UX executiva.

## 📂 Estrutura do Projeto
- `app.py`: Ponto de entrada do dashboard Streamlit.
- `src/`: Modulos de processamento (`data_loader.py`), visualizacao (`eda.py`) e forecasting (`forecasting.py`).
- `data/`: Diretorios para dados brutos (`raw/`) e processados (`processed/`).
- `requirements.txt`: Dependencias do projeto.

## 📊 Como usar dados reais
O projeto inicia com dados sinteticos para demonstração. Para usar os dados oficiais do Ministerio do Trabalho:

1. **Baixe os dados:**
   ```bash
   python src/downloader.py
   ```
2. **Extraia os arquivos:** Caso os arquivos venham em `.7z`, extraia o arquivo `.txt` de dentro deles para a pasta `data/raw/`.
3. **Inicie o Dashboard:**
   ```bash
   streamlit run app.py
   ```
   *O sistema detectara os arquivos .txt e fara a conversão automática para Parquet no primeiro carregamento.*

## 🛠️ Requisitos
- Python 3.10+
- Pandas, PyArrow, Plotly, Streamlit, Prophet

---
*Projeto desenvolvido como parte do Portfólio de IA e Dados.*
