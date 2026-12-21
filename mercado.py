import sqlite3
def mostrar_produtos():
    conexao = sqlite3.connect("mercado.db")
    cursor = conexao.cursor()
    cursor.execute("SELECT nome, preco, quantidade FROM produtos")
    for nome, preco, quantidade in cursor.fetchall():
        print(nome, preco, quantidade)
    conexao.close()

def vender(caixa):
    produto_escolhido = input("Qual produto foi vendido? ")
    quantidade_vendida = int(input("Quantas unidades? "))
    conexao = sqlite3.connect("mercado.db")
    cursor = conexao.cursor()
    cursor.execute("SELECT preco, quantidade FROM produtos WHERE nome = ?", (produto_escolhido,))
    resultado = cursor.fetchone()
    if resultado == None:
        print("Produto não encontrado.")
    else:
        preco, quantidade = resultado
        if quantidade_vendida <= quantidade:
            cursor.execute("UPDATE produtos SET quantidade = quantidade - ? WHERE nome = ?", (quantidade_vendida, produto_escolhido))
            conexao.commit()
            caixa = caixa + preco * quantidade_vendida
        else:
            print("Estoque insuficiente.")
    conexao.close()
    print("caixa do dia: ", caixa)
    return caixa
def salvar_caixa(caixa):
    conexao = sqlite3.connect("mercado.db")
    cursor = conexao.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS caixa (id INTEGER PRIMARY KEY, valor REAL)")
    cursor.execute("INSERT OR IGNORE INTO caixa (id, valor) VALUES (1, ?)", (caixa,))
    cursor.execute("UPDATE caixa SET valor = ? WHERE id = 1", (caixa,))
    conexao.commit()
    conexao.close()

def carregar_caixa():
    conexao = sqlite3.connect("mercado.db")
    cursor = conexao.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS caixa (id INTEGER PRIMARY KEY, valor REAL)")
    cursor.execute("INSERT OR IGNORE INTO caixa (id, valor) VALUES (1, 51.8)")
    conexao.commit()
    cursor.execute("SELECT valor FROM caixa WHERE id = 1")
    valor = cursor.fetchone()[0]
    conexao.close()
    return valor

caixa = carregar_caixa()
def cadastrar_produto():
    nome = input("Nome do produto: ")
    preco = float(input("Preço do produto: "))
    quantidade = int(input("Quantidade em estoque: "))
    conexao = sqlite3.connect("mercado.db")
    cursor = conexao.cursor()
    cursor.execute("INSERT INTO produtos (nome, preco, quantidade) VALUES (?, ?, ?)", (nome, preco, quantidade))
    conexao.commit()
    conexao.close()
    print("Produto cadastrado.")
def entrada_estoque():
    nome = input("Nome do produto: ")
    quantidade = int(input("Quantidade que chegou: "))
    conexao = sqlite3.connect("mercado.db")
    cursor = conexao.cursor()
    cursor.execute("UPDATE produtos SET quantidade = quantidade + ? WHERE nome = ?", (quantidade, nome))
    conexao.commit()
    if cursor.rowcount == 0:
        print("Produto não encontrado.")
    else:
        print("Estoque atualizado.")
    conexao.close()
def fechar_caixa(caixa):
    print("Total vendido hoje: ", caixa)
    confirmacao = input("Fechar o caixa e zerar para amanhã? (s/n) ")
    if confirmacao == "s":
        print("Caixa fechado.")
        return 0
    else:
        print("Fechamento cancelado.")
        return caixa
while True:
    print("1 - Ver produtos")
    print ("2 - Vender")
    print ("3 - Ver caixa do dia")
    print("4 - Cadastrar produto")
    print("5 - entrada de estoque")
    print("6 - fechar caixa do dia")
    print("7 - Sair")
    
    opcao = input("escolha uma opção: ")
    if opcao == "1":
        mostrar_produtos()
    elif opcao == "2":
        caixa = vender(caixa)
        salvar_caixa(caixa)
    elif opcao == "3":
        print("caixa do dia: ", caixa)  # Imprimindo o valor total arrecadado com as vendas
    elif opcao == "4":
        cadastrar_produto()
        salvar_caixa(caixa)
    elif opcao == "5":
        entrada_estoque()
        salvar_caixa(caixa)
    elif opcao == "6":
        caixa = fechar_caixa(caixa)
        salvar_caixa(caixa)
    elif opcao == "7":
        print("Saindo...")
        break
    else:
        print("Opção inválida")