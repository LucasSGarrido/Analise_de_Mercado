"""
Script de download automatico dos microdados do Novo CAGED.
Conecta ao FTP do Ministério do Trabalho e baixa os arquivos de 2025 e 2026.
"""

import os
import ftplib
from pathlib import Path

# Configuracoes do FTP
FTP_HOST = "ftp.mtps.gov.br"
FTP_DIR_BASE = "pdet/microdados/NOVO CAGED/MOVIMENTACOES/"
LOCAL_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

def baixar_caged():
    # Garantir que o diretorio local existe
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    
    print(f"--- Iniciando Download do Novo CAGED ---")
    print(f"Servidor: {FTP_HOST}")
    print(f"Destino: {LOCAL_DIR}\n")

    try:
        # Conectar ao FTP com encoding latin-1 para evitar erros de acentuacao
        ftp = ftplib.FTP(FTP_HOST)
        ftp.encoding = "latin-1" 
        ftp.login() 
        
        # Tentar navegar ate a pasta base passo a passo com descoberta
        def entrar_na_pasta(nome_alvo):
            arquivos = ftp.nlst()
            for f in arquivos:
                if nome_alvo.upper() in f.upper():
                    ftp.cwd(f)
                    return True
            return False

        print(">> Navegando no servidor...")
        if not entrar_na_pasta("pdet"): print("Erro pdet"); return
        if not entrar_na_pasta("microdados"): print("Erro microdados"); return
        if not entrar_na_pasta("NOVO CAGED"): print("Erro NOVO CAGED"); return
        
        for ano in ["2025", "2026"]:
            print(f">> Entrando no ano {ano}...")
            try:
                ftp.cwd(ano)
                meses = [m for m in ftp.nlst() if m.isdigit()] # Pega pastas como '202501'
                
                if not meses:
                    print(f"   [!] Nenhuma pasta de mes encontrada em {ano}.")
                    ftp.cwd("..")
                    continue
                
                # Vamos baixar apenas o mes mais recente para teste
                mes_recente = sorted(meses)[-1]
                print(f"   >> Entrando no mes {mes_recente}...")
                ftp.cwd(mes_recente)
                
                arquivos = ftp.nlst()
                # Procura o arquivo que contem 'MOV' (Movimentacao)
                arquivos_caged = [f for f in arquivos if "MOV" in f.upper() and (".7z" in f.lower() or ".txt" in f.lower())]
                
                if not arquivos_caged:
                    print(f"   [!] Arquivo de dados nao encontrado em {mes_recente}.")
                else:
                    arq = arquivos_caged[0]
                    local_file = LOCAL_DIR / arq
                    if local_file.exists():
                        print(f"   [-] {arq} ja existe. Pulando.")
                    else:
                        print(f"   [+] Baixando {arq}...", end=" ", flush=True)
                        with open(local_file, "wb") as f:
                            ftp.retrbinary(f"RETR {arq}", f.write)
                        print("Concluido!")
                
                ftp.cwd("../..") # Volta para NOVO CAGED
                    
            except Exception as e:
                print(f"   [!] Erro ao processar ano {ano}: {e}")
                ftp.cwd("/pdet/microdados/NOVO CAGED/") # Reset de seguranca


        
        ftp.quit()
        print(f"\n--- Processo Finalizado ---")
        print(f"Arquivos baixados em: {LOCAL_DIR}")
        print(f"OBS: Se os arquivos forem .7z, voce precisara extrair o .txt de dentro deles.")

    except Exception as e:
        print(f"\n[ERRO CRITICO] Nao foi possivel conectar ao FTP: {e}")
        print("Dica: Verifique sua conexao ou tente novamente mais tarde (servidores do gov as vezes caem).")

if __name__ == "__main__":
    baixar_caged()
