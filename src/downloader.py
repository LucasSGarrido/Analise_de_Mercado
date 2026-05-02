"""
Script de download automatico dos microdados do Novo CAGED.
Conecta ao FTP do Ministério do Trabalho e baixa os arquivos de 2025 e 2026.
"""

import os
import ftplib
from pathlib import Path

# Configuracoes do FTP
FTP_HOST = "ftp.mtps.gov.br"
FTP_DIR_BASE = "/pdet/microdados/NOVO CAGED/MOVIMENTACOES/"
LOCAL_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

def baixar_caged():
    # Garantir que o diretorio local existe
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    
    print(f"--- Iniciando Download do Novo CAGED ---")
    print(f"Servidor: {FTP_HOST}")
    print(f"Destino: {LOCAL_DIR}\n")

    try:
        # Conectar ao FTP
        ftp = ftplib.FTP(FTP_HOST)
        ftp.login() # Login anonimo
        
        for ano in ["2025", "2026"]:
            dir_ano = f"{FTP_DIR_BASE}{ano}/"
            print(f">> Acessando pasta do ano {ano}...")
            
            try:
                ftp.cwd(dir_ano)
                arquivos = ftp.nlst()
                
                # Filtrar apenas arquivos de movimentacao (.7z ou .txt)
                arquivos_caged = [f for f in arquivos if "CAGEDMOV" in f.upper()]
                
                if not arquivos_caged:
                    print(f"   [!] Nenhum arquivo encontrado para o ano {ano}.")
                    continue
                
                for arq in arquivos_caged:
                    local_file = LOCAL_DIR / arq
                    
                    # Pular se ja existir
                    if local_file.exists():
                        print(f"   [-] {arq} ja existe localmente. Pulando.")
                        continue
                    
                    print(f"   [+] Baixando {arq}...", end=" ", flush=True)
                    with open(local_file, "wb") as f:
                        ftp.retrbinary(f"RETR {arq}", f.write)
                    print("Concluido!")
                    
            except Exception as e:
                print(f"   [!] Erro ao acessar ano {ano}: {e}")
        
        ftp.quit()
        print(f"\n--- Processo Finalizado ---")
        print(f"Arquivos baixados em: {LOCAL_DIR}")
        print(f"OBS: Se os arquivos forem .7z, voce precisara extrair o .txt de dentro deles.")

    except Exception as e:
        print(f"\n[ERRO CRITICO] Nao foi possivel conectar ao FTP: {e}")
        print("Dica: Verifique sua conexao ou tente novamente mais tarde (servidores do gov as vezes caem).")

if __name__ == "__main__":
    baixar_caged()
