# database.py
import sqlite3

def inicializar_banco():
    """
    Cria o banco de dados e a tabela de QR Codes se não existirem.
    Depois, popula a tabela com 1000 registros iniciais.
    """
    conexao = sqlite3.connect('qrcodes.db')
    cursor = conexao.cursor()

    # Cria a tabela se ela não existir
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS qrcodes (
            id INTEGER PRIMARY KEY,
            url_destino TEXT NOT NULL
        )
    ''')

    # Verifica se a tabela já foi populada
    cursor.execute('SELECT COUNT(id) FROM qrcodes')
    if cursor.fetchone()[0] == 0:
        print("Populando o banco de dados com 1000 QR Codes iniciais...")
        # Insere 1000 registros com uma URL padrão
        for i in range(1, 1001):
            cursor.execute('INSERT INTO qrcodes (id, url_destino) VALUES (?, ?)', (i, 'https://seusite.com/link-padrao'))
    else:
        print("O banco de dados já está populado.")

    conexao.commit()
    conexao.close()
    print("Banco de dados pronto.")

if __name__ == '__main__':
    inicializar_banco()