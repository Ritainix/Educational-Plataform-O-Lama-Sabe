import sqlite3

# Conectar ao banco de dados
conn = sqlite3.connect('c:/Users/ritam/Documents/PlataformaEducacao/BD/tabelas2.db')

# Criar um cursor
cursor = conn.cursor()

# Inserir dados na tabela exercises
insert_exercises = """
INSERT INTO exercises (question, answer, sheet_id)
VALUES (?, ?, ?)
"""

# Dados dos exercícios
exercises_data = [
    ("Defina como é formada uma rede de computadores.","Uma rede de computadores é formada por um conjunto de módulos processadores capazes de trocar informações e compartilhar recursos interligados por um sistema de comunicação.",81),
    ("Quais são as topologias de redes existentes em redes geograficamente distribuídas(WANs)?"," as redes WAN fazem uso da topologia em malha, nesta topologia cada host é conectado a todas os outros. Em uma rede do tipo malha completa não há necessidade de decisões de por onde encaminhar a mensagem (roteamento). Como desvantagem pode ser citado a grande quantidade de ligações (custo).",81),
    (
        "Faça a conversão de binário para decimal e para hexadecimal do seguinte valor : 100101",
        "Decimal: 37, Binário: 100101, Hexadecimal: 25 ",
        79
    ),
    ("O que significa HTML?", "Hyper Text Markup Language",82),
    ("Como se cria uma lista com item marcados por bullets em HTML?", "<ul>", 82),
    ("A Internet está hoje disponível em todos os continentes.Dá exemplos de serviços que usam serviços disponibilizados sobre a Internet."," A World Wide Web (WWW), correio electrónico, a transferência e partilha de ficheiros",82)
   
]

# Inserir os dados
try:
    cursor.executemany(insert_exercises, exercises_data)
    conn.commit()
    print("Exercícios inseridos")
except sqlite3.Error as e:
    print(f"Erro ao inserir exercícios: {e}")
finally:
    conn.close()