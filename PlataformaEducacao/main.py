import asyncio
import os
from typing import List
import httpx
import logging
import sqlite3
from fastapi import FastAPI, Query, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi_login import LoginManager
from fastapi_login.exceptions import InvalidCredentialsException
import inspect
import nest_asyncio
from lightrag import LightRAG, QueryParam
from lightrag.llm.ollama import ollama_model_complete, ollama_embed
from lightrag.utils import EmbeddingFunc
from dotenv import load_dotenv
import secrets
from datetime import timedelta
from fastapi.security import OAuth2PasswordRequestForm
from starlette.responses import RedirectResponse
from recommendations import content_filtering, get_top_10_resources, get_top_10_books, get_top_10_videos, get_top_10_documents, get_top_10_exercises, evaluate_recommendations
import bcrypt
import hashlib 
from fastapi import Depends
import re



#------------------CONFIGURAÇÕES INICIAIS---------------------

#---MUDAR CONFORME O PC---
db_path = 'c:/Users/ritam/Documents/PlataformaEducacao/BD/tabelas2.db'

#----GROQ----
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY is not set in the environment variables")

async def groq_model_complete(prompt: str, hashing_kv=None, **kwargs) -> str:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "llama-3.3-70b-versatile",
        #llama-3.3-70b-versatile llama-3.2-11b-vision-preview qwen-2.5-32b
        "messages": [{"role": "user", "content": f"Responda apenas em português de Portugal. Inclui a fonte em hiperligação no texto ao responder{prompt}"}],
        "temperature": 0.7, #0,7
        "max_tokens": 1024,
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:  # Set a timeout of 10 seconds
            response = await client.post(url, json=payload, headers=headers)
        if (response.status_code == 200):
            return response.json()["choices"][0]["message"]["content"]
        else:
            return f"Erro: {response.status_code}, {response.text}"
    except httpx.ReadTimeout:
        return "Erro: A solicitação ao modelo Groq excedeu o tempo limite."
    
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY is not set in the environment variables")

async def groq_model_exc(prompt: str, hashing_kv=None, **kwargs) -> str:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "llama-3.3-70b-versatile",
        #llama-3.3-70b-versatile llama-3.2-11b-vision-preview qwen-2.5-32b
        "messages": [{"role": "user", "content": f"Responda apenas em português de Portugal.{prompt}"}],
        "temperature": 0.7, #0,7
        "max_tokens": 1024,
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:  # Set a timeout of 10 seconds
            response = await client.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"]
        else:
            return f"Erro: {response.status_code}, {response.text}"
    except httpx.ReadTimeout:
        return "Erro: A solicitação ao modelo Groq excedeu o tempo limite."



#----LOGIN KEY----
nest_asyncio.apply()
SECRET = secrets.token_hex(32)
print(f"🔍 SECRET_KEY carregada: {SECRET}")

class NotAuthenticatedException(Exception):
    pass

manager = LoginManager(SECRET, "/login", use_cookie=True, default_expiry=timedelta(hours=12), not_authenticated_exception=NotAuthenticatedException)
manager.cookie_name = "auth"

#----FASTAPI----
app = FastAPI()

#----HTML CSS----
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

app.mount("/images", StaticFiles(directory="images"), name="images")


#-------------LOGIN LOADER----------------
class User:
    def __init__(self, username):
        self.username = username
    def get_username(self):
        return self.username

@manager.user_loader()
def load_user(username: str):
    hashed_username = hashlib.sha256(username.encode('utf-8')).hexdigest()
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT username, name FROM users WHERE username = ?", (hashed_username,))
    user = cursor.fetchone()
    conn.close()
    if user:
        return User(user[0])
    return None

#--------------------LIGHTRAG----------------------
#----CRIAR DIRETORIO----
WORKING_DIR = "./dickens2"
logging.basicConfig(format="%(levelname)s:%(message)s", level=logging.INFO)

if not os.path.exists(WORKING_DIR):
    os.mkdir(WORKING_DIR)
    print(f"Diretório {WORKING_DIR} criado.")
else:
    print(f"Diretório {WORKING_DIR} já existe.")

#----RAG----
#from lightrag.kg.shared_storage import initialize_pipeline_status
#async def initialize_rag():
#    rag = LightRAG(
#        working_dir=WORKING_DIR,
#        llm_model_func=groq_model_complete,
#        #llm_model_max_async=4,
#        #llm_model_max_token_size=32768,
#        embedding_func=EmbeddingFunc(
#            embedding_dim=768,
#            max_token_size=8192,
#            func=lambda texts: ollama_embed(
#                texts, embed_model="nomic-embed-text", host="http://localhost:11434"
#            ),
#        ),
#    )
#
#    await rag.initialize_storages()
#    await initialize_pipeline_status()
#
#    return rag
#rag = asyncio.run(initialize_rag())

rag = LightRAG(
    working_dir=WORKING_DIR,
    llm_model_func=groq_model_complete,
    llm_model_name="llama-3.3-70b-versatile",
    embedding_func=EmbeddingFunc(
        embedding_dim=768,
        max_token_size=8192,
        func=lambda texts: ollama_embed(
            texts, embed_model="nomic-embed-text", host="http://localhost:11434"
        ),
    ),
)

async def load_documents():
    if not os.path.exists(os.path.join(WORKING_DIR, "vdb_entities.json")):
        #dados da bd
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM resources")
        resources = cursor.fetchall()
        conn.close()
        for resource in resources:
            title, type, description, link = resource[1], resource[2], resource[3], resource[4]
            await rag.ainsert(f"{title} {type} {description} {link}")
            print(f"Recurso {title} lido e indexado.")

        #docs
        plaintext_dir = "c:/Users/ritam/Documents/PlataformaEducacao/documentos/plaintext"
        if os.path.exists(plaintext_dir):
            for filename in os.listdir(plaintext_dir):
                if filename.endswith(".txt"):
                    file_path = os.path.join(plaintext_dir, filename)
                    with open(file_path, "r", encoding="utf-8") as file:
                        content = file.read()
                        await rag.ainsert(content)
                        print(f"Documento {filename} lido e indexado.")
        else:
            print(f"Diretório {plaintext_dir} não encontrado")
    else:
        print("Dados já carregados")


#------------------ROTAS,LOGIN, REGISTO E FUNÇÕES ---------------------
@app.on_event("startup")
async def startup_event():
    await load_documents()

print(f"🔍 Documentos carregados: {rag.working_dir}")
test_query = rag.query("Lista todos os conteúdos disponíveis", param=QueryParam(mode="local"))

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return FileResponse("static/favicon.ico")

@app.get("/", response_class=HTMLResponse)
def read_root(request: Request):
    top_resources = get_top_10_resources(db_path)
    top_liked = [
        {
            "title": f"-{resource['title']}",
            "likes": resource['likes']
        }
        for resource in top_resources
    ]

    return templates.TemplateResponse("index.html", {
        "request": request,
        "top_liked": top_liked
    })

@app.get("/copy", response_class=HTMLResponse)
def read_root(request: Request,user=Depends(manager)):
    if not user:
        raise HTTPException(status_code=401, detail="Não autenticado")
        user = None
    top_resources = get_top_10_resources(db_path) 
    top_liked = [
        {
            "title": f"-{resource['title']}",
            "likes": resource['likes']
        }
        for resource in top_resources
    ]

    return templates.TemplateResponse("indexcopy.html", {
        "request": request,
        "top_liked": top_liked,
        "user": user
    })

@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})


def is_valid_username(username):
    #letras, números, underscore, 3-20
    return bool(re.match(r"^[A-Za-z0-9_]{3,20}$", username))

def is_valid_name(name):
    #letras, espaços, acentos, 2-50
    return bool(re.match(r"^[A-Za-zÀ-ÿ\s'-]{2,50}$", name))

def is_valid_password(password):
    #1 letra, 1 número, 6-20 caracteres
    return bool(re.match(r'^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d!@#$%^&*()_+\-=\[\]{};\'\\:"|<,./<>?]{6,20}$', password))

def strip_html(text):
    return re.sub(r'<.*?>', '', text)

@app.post("/register_action")
async def register_action(request: Request):
    form_data = await request.form()
    completename = form_data.get("completename")
    username = form_data.get("username")
    psw = form_data.get("psw")
    psw2 = form_data.get("psw2")

    completename = strip_html(completename)
    username = strip_html(username)

    if not is_valid_name(completename):
        return RedirectResponse(url="/register?message=Nome inválido.", status_code=303)
    if not is_valid_username(username):
        return RedirectResponse(url="/register?message=Nome de Utilizador inválido.", status_code=303)
    if not is_valid_password(psw):
        return RedirectResponse(url="/register?message=A palavra-passe deve ter entre 6 e 20 caracteres. Pelo menos uma letra e um número.", status_code=303)

    recommendations_preference = form_data.get("recommendations_preference", "0")
    recommendations_preference = 1 if recommendations_preference == "1" else 0

    if psw != psw2:
        return RedirectResponse(url="/register?message=As palavras-passe não coincidem. Tenta novamente.", status_code=303)
    if completename == "" or username == "" or psw == "" or psw2 == "":
        return RedirectResponse(url="/register?message=Por favor, preencha todos os campos vazios.", status_code=303)
    if len(psw) < 6 or len(psw) > 20:
        return RedirectResponse(url="/register?message=A palavra-passe deve ter entre 6 e 20 caracteres.", status_code=303)

    
    hashed_name = hashlib.sha256(completename.encode('utf-8')).hexdigest()
    hashed_username = hashlib.sha256(username.encode('utf-8')).hexdigest()
    hashed_password = bcrypt.hashpw(psw.encode('utf-8'), bcrypt.gensalt())

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO users (name, username, password, recommendations_preference)
            VALUES (?, ?, ?, ?)
        """, (hashed_name, hashed_username, hashed_password, recommendations_preference))
        conn.commit()
    except sqlite3.IntegrityError:
        return RedirectResponse(url="/register?message=Nome de utilizador já existe.", status_code=303)
    finally:
        conn.close()

    return RedirectResponse(url="/login", status_code=303)

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login")
def login(data: OAuth2PasswordRequestForm = Depends()):
    username = data.username
    password = data.password
    hashed_username = hashlib.sha256(username.encode('utf-8')).hexdigest()
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT username, password FROM users WHERE username = ?", (hashed_username,))
        user = cursor.fetchone()
    except Exception as e:
        conn.close()
        return RedirectResponse(url=f"/login?message=Erro ao aceder à base de dados: {str(e)}", status_code=302)
    finally:
        conn.close()

    if not user:
        return RedirectResponse(url="/login?message=Utilizador não encontrado.", status_code=302)

    if not bcrypt.checkpw(password.encode('utf-8'), user[1]):
        return RedirectResponse(url="/login?message=Palavra-passe incorreta.", status_code=302)

    access_token = manager.create_access_token(data={"sub": username})
    response = RedirectResponse(url="/bot", status_code=302)
    manager.set_cookie(response, access_token)
    return response

#manda para o login se não estiver autenticado
@app.exception_handler(NotAuthenticatedException)
def auth_exception_handler(request: Request, exc: NotAuthenticatedException):
    """
    Redirect the user to the login page if not logged in
    """
    return RedirectResponse(url="/login")

@app.get("/logout")
def logout(request: Request):
    response = RedirectResponse(url="/login")
    manager.set_cookie(response, "")
    return response

@app.get("/bot", response_class=HTMLResponse)
def bot_page(request: Request, user=Depends(manager)):
    if not user:
        raise HTTPException(status_code=401, detail="Não autenticado")

    hashed_username = hashlib.sha256(user.username.encode('utf-8')).hexdigest()
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT sender, message, timestamp FROM chat_messages
            WHERE username = ?
            ORDER BY timestamp ASC
        """, (hashed_username,))
        chat_history = cursor.fetchall()
    except Exception as e:
        conn.close()
        return templates.TemplateResponse("bot.html", {
            "request": request,
            "user": user,
            "chat_history": [],
            "intro_message": f"Erro ao aceder ao histórico: {str(e)}"
        })
    finally:
        conn.close()
    formatted_history = [
        {"sender": row[0], "message": row[1], "timestamp": row[2]} for row in chat_history
    ]
    return templates.TemplateResponse("bot.html", {
        "request": request,
        "user": user,
        "chat_history": formatted_history,
        "intro_message": f"Olá! Eu sou o Tuga, o teu tutor lama virtual. Estou aqui para te ajudar a aprender e recomendar-te conteúdos disponíveis com base nas tuas preferências. Para veres os comandos disponíveis escreve 'Ajuda-me Tuga'."
    })


@app.post("/chat")
async def chat(request: Request, user=Depends(manager)):
    if not user:
        raise HTTPException(status_code=401, detail="Não autenticado")

    data = await request.json()
    user_message = data.get("message")
    #print(f"Mensagem recebida: {user_message}")
    bot_response = await query_bot(user_message, user=user)
    #print(f"Resposta do bot: {bot_response}")

    hashed_username = hashlib.sha256(user.username.encode('utf-8')).hexdigest()
    #guardar para usar no histórico
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO chat_messages (username, sender, message) VALUES (?, ?, ?)
    """, (hashed_username, 'user', user_message))
    cursor.execute("""
        INSERT INTO chat_messages (username, sender, message) VALUES (?, ?, ?)
    """, (hashed_username, 'bot', bot_response))
    conn.commit()
    conn.close()

    return JSONResponse(content={"response": bot_response})
        
async def query_bot(message: str, user=None) -> str:
    if "validar exercício" in message.lower():
        try:
            parts = message.split(":")
            exercise_id = int(parts[1].strip())
            user_answer = parts[2].strip()

            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT question, answer FROM exercises WHERE id = ?
            """, (exercise_id,))
            exercise = cursor.fetchone()
            conn.close()

            if not exercise:
                return "Exercício não encontrado. Verifique o ID do exercício."

            question, correct_answer = exercise
            correct_answer = correct_answer.strip()

            prompt = f"""
                        Pergunta: {question}
                        Resposta correta: {correct_answer}
                        Resposta: {user_answer}
                        Indica se está correta ou incorreta. 
                        Responde em Português de Portugal.
            """
            feedback = await groq_model_exc(prompt)
            return feedback
        except (IndexError, ValueError):
            return "Formato inválido. Use o formato: 'Validar exercício: <ID>: <resposta>'."
        
    if "ajuda-me tuga" in message.lower():
        return "Comandos disponíveis: \n\n'**recomenda vídeos**' \n\n'**recomenda livros**' \n\n'**recomenda documentos**' \n\n'**recomenda exercícios**' \n\n'**recomenda**' \n\n "


    if re.fullmatch(r"recomenda vídeos", message.strip().lower()):
        if user:
            recommendations = content_filtering(user.username, db_path)
            if not recommendations:
                # Retorna o Top 10 vídeos mais curtidos
                return get_top_10_videos(db_path)
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            query = f"SELECT title, link FROM resources WHERE id IN ({','.join(['?'] * len(recommendations))}) AND type = 'Vídeo' LIMIT 10"
            cursor.execute(query, recommendations)
            recs = cursor.fetchall()
            conn.close()
            if not recs:
                #se a lista de recomendações estiver vazia, retorna o Top 10
                return get_top_10_videos(db_path)
            response_text = "Aqui estão alguns vídeos recomendados com base nos seus gostos:\n"
            for title, link in recs:
                response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
            return response_text

    elif re.fullmatch(r"recomenda livros", message.strip().lower()):
        if user:
            recommendations = content_filtering(user.username, db_path)
            if not recommendations:
                return get_top_10_books(db_path)
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            query = f"SELECT title, link FROM resources WHERE id IN ({','.join(['?'] * len(recommendations))}) AND type = 'Livro' LIMIT 10"
            cursor.execute(query, recommendations)
            recs = cursor.fetchall()
            conn.close()
            if not recs:
                return get_top_10_books(db_path)
            response_text = "Aqui estão alguns livros recomendados com base nos seus gostos:\n"
            for title, link in recs:
                response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
            return response_text

    elif re.fullmatch(r"recomenda documentos", message.strip().lower()):
        if user:
            recommendations = content_filtering(user.username, db_path)
            if not recommendations:
                return get_top_10_documents(db_path)
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            query = f"SELECT title, link FROM resources WHERE id IN ({','.join(['?'] * len(recommendations))}) AND type = 'Documento' LIMIT 10"
            cursor.execute(query, recommendations)
            recs = cursor.fetchall()
            conn.close()
            if not recs:
                return get_top_10_documents(db_path)
            response_text = "Aqui estão alguns documentos recomendados com base nos seus gostos:\n"
            for title, link in recs:
                response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
            return response_text

    elif re.fullmatch(r"recomenda exercícios", message.strip().lower()):
        if user:
            recommendations = content_filtering(user.username, db_path)
            if not recommendations:
                return get_top_10_exercises(db_path)
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            query = f"SELECT title, link FROM resources WHERE id IN ({','.join(['?'] * len(recommendations))}) AND type = 'Exercícios' LIMIT 10"
            cursor.execute(query, recommendations)
            recs = cursor.fetchall()
            conn.close()
            if recs == []:
                print("Recomendações vazias, retornando o Top 10 exercícios.")
                return get_top_10_exercises(db_path)
            response_text = "Aqui estão algumas fichas de exercícios recomendados com base nos seus gostos:\n"
            for title, link in recs:
                response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
            return response_text

    elif re.fullmatch(r"recomenda", message.strip().lower()):
        if user:
            recommendations = content_filtering(user.username, db_path)
            if not recommendations:
                top_resources = get_top_10_resources(db_path)
                response_text = "Ainda não gostou de nenhum conteúdo, estes são os preferidos dos utilizadores:\n"
                for resource in top_resources:
                    response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
                return response_text
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            query = f"SELECT title, link FROM resources WHERE id IN ({','.join(['?'] * len(recommendations))}) LIMIT 10"
            cursor.execute(query, recommendations)
            recs = cursor.fetchall()
            conn.close()
            response_text = "Aqui estão alguns conteúdos recomendados com base nos seus gostos:\n"
            for title, link in recs:
                response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
            return response_text

    #pesquisa com LightRAG
    print(f"🔍 Consultando o modelo com: {message}")
    param_local = QueryParam(mode="local")
    response_local = rag.query(message, param=param_local)
    if response_local:
        print(f"🔹 Resposta local: {response_local}")
        return response_local

    print("🔍 Nenhuma resposta local encontrada. Buscando fontes externas...")
    param_external = QueryParam(mode="hybrid")
    response_external = rag.query(message, param=param_external)
    if inspect.isasyncgen(response_external):
        async for chunk in response_external:
            if chunk:
                print(f"🔹 Chunk recebido: {chunk}")
                return chunk
    else:
        if response_external:
            print(f"🔹 Resposta externa: {response_external}")
            return response_external

    fallback_response = await groq_model_complete(message)
    print(f"🔸 Resposta fallback: {fallback_response}")
    return fallback_response

    

@app.get("/conteudo", response_class=HTMLResponse)
def conteudo_page(request: Request, user=Depends(manager)):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    #verifica se escolheu recomendação variada
    cursor.execute("""
        SELECT recommendations_preference FROM users WHERE username = ?
    """, (user.username,))
    preference = int(cursor.fetchone()[0])

    recommendations = content_filtering(user.username, db_path)

    cursor.execute("""
        SELECT resource_id FROM user_likes WHERE username = ?
    """, (user.username,))
    relevant = [row[0] for row in cursor.fetchall()]

    likes_count = len(relevant)

    #avaliar as recomendações se existirem
    if recommendations:
        total_items = cursor.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        metrics = evaluate_recommendations(recommendations, relevant, total_items=total_items)
        print("Métricas calculadas:", metrics)

        cursor.execute("""
            INSERT INTO recommendation_metrics (username, precision, recall, f1_score, accuracy, n_likes)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user.username, metrics['precision'], metrics['recall'], metrics['f1_score'], metrics['accuracy'], likes_count))
        conn.commit()

    #mostrar o conteúdo
    if preference == 0:  #não variado
        if recommendations:
            cursor.execute(f"""
                SELECT r.id, r.title, r.link, r.type
                FROM resources r
                WHERE r.id IN ({','.join(['?'] * len(recommendations))})
                  AND r.id NOT IN (
                      SELECT resource_id FROM user_likes WHERE username = ?
                  )
                LIMIT 10
            """, (*recommendations, user.username))
            resources = cursor.fetchall()
        else:
            #resources = get_top_10_resources(db_path) #não dá não sei pk
            cursor.execute("""
                SELECT r.id, r.title, r.link, r.type, COUNT(ul.id) AS n_likes
                FROM resources r
                LEFT JOIN user_likes ul ON r.id = ul.resource_id
                GROUP BY r.id
                ORDER BY n_likes DESC
                LIMIT 10
            """)
            resources = cursor.fetchall()
    else:
        #selecionou variado
        if recommendations:
            cursor.execute(f"""
                SELECT r.id, r.title, r.link, r.type
                FROM resources r
                WHERE r.id IN ({','.join(['?'] * len(recommendations))})
                  AND r.id NOT IN (
                      SELECT resource_id FROM user_likes WHERE username = ?
                  )
                LIMIT 10
            """, (*recommendations, user.username))
            recommended_resources = cursor.fetchall()
        
            cursor.execute("""
                SELECT r.id, r.title, r.link, r.type
                FROM resources r
                WHERE r.id NOT IN (
                    SELECT resource_id FROM user_likes WHERE username = ?
                )
                ORDER BY RANDOM()
                LIMIT 5
            """,(user.username,))
            random_resources = cursor.fetchall()
        else:
            recommended_resources = []
            cursor.execute("""
                SELECT r.id, r.title, r.link, r.type
                FROM resources r
                WHERE r.id NOT IN (
                    SELECT resource_id FROM user_likes WHERE username = ?
                )
                ORDER BY RANDOM()
                LIMIT 10
            """, (user.username,))
            random_resources = cursor.fetchall()
        resources = recommended_resources + random_resources[:15]  # Limitar a 10 no total
    conn.close()

    recommendations_data = [
        {"id": row[0], "title": row[1], "link": row[2], "type": row[3]}
        for row in resources
    ]

    grouped = {}
    for rec in recommendations_data:
        grouped.setdefault(rec["type"], []).append(rec)
    type_order = ["Vídeo", "Livro", "Documento", "Exercício"]
    grouped_ordered = []
    for t in type_order:
        if t in grouped:
            grouped_ordered.extend(grouped[t])
    #outros tipos que não da lista fica no fim
    for t in grouped:
        if t not in type_order:
            grouped_ordered.extend(grouped[t])

    return templates.TemplateResponse("conteudo.html", {
        "request": request,
        "user": user,
        "recommendations": grouped_ordered
    })

@app.post("/like")
async def like_resource(request: Request, user=Depends(manager)):
    data = await request.json()
    resource_id = data.get("resource_id")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        #verifica se já tem gosto
        cursor.execute("""
            SELECT 1 FROM user_likes WHERE username = ? AND resource_id = ?
        """, (user.username, resource_id))
        existing_like = cursor.fetchone()

        if existing_like:
            cursor.execute("""
                DELETE FROM user_likes WHERE username = ? AND resource_id = ?
            """, (user.username, resource_id))
            conn.commit()
            return JSONResponse(content={"message": "Gosto removido com sucesso!"})
        else:
            cursor.execute("""
                INSERT INTO user_likes (username, resource_id) VALUES (?, ?)
            """, (user.username, resource_id))
            conn.commit()
            return JSONResponse(content={"message": "Recurso marcado como gosto com sucesso!"})
    except Exception as e:
        return JSONResponse(content={"message": f"Erro ao processar o gosto: {str(e)}"}, status_code=500)
    finally:
        conn.close()

@app.get("/videos", response_class=HTMLResponse)
def videos_page(request: Request, user=Depends(manager), categories: List[str] = Query(None)):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT DISTINCT category FROM resources WHERE type = 'Vídeo'")
        available_categories = [row[0] for row in cursor.fetchall()]

        if categories:
            selected_categories = categories
            placeholders = ",".join(["?"] * len(selected_categories))
            query = f"""
                SELECT r.id, r.title, r.description, r.link,
                       EXISTS(SELECT 1 FROM user_likes ul WHERE ul.resource_id = r.id AND ul.username = ?) AS liked
                FROM resources r
                WHERE r.type = 'Vídeo' AND r.category IN ({placeholders})
                ORDER BY liked DESC, r.title ASC
            """
            cursor.execute(query, (user.username, *selected_categories))
        else:
            cursor.execute("""
                SELECT r.id, r.title, r.description, r.link,
                       EXISTS(SELECT 1 FROM user_likes ul WHERE ul.resource_id = r.id AND ul.username = ?) AS liked
                FROM resources r
                WHERE r.type = 'Vídeo'
                ORDER BY liked DESC, r.title ASC
            """, (user.username,))
        videos = cursor.fetchall()
    except Exception as e:
        return templates.TemplateResponse("videos.html", {
            "request": request,
            "videos": [],
            "categories": [],
            "user": user,
            "error": f"Erro ao aceder aos vídeos: {str(e)}"
        })
    finally:
        conn.close()
    return templates.TemplateResponse("videos.html", {
        "request": request,
        "videos": [{"id": row[0], "title": row[1], "description": row[2], "link": row[3], "liked": bool(row[4])} for row in videos],
        "categories": available_categories,
        "user": user
    })

@app.get("/exercicios", response_class=HTMLResponse)
def exercicios_page(request: Request, user=Depends(manager), categories: List[str] = Query(None)):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT DISTINCT category FROM resources WHERE type = 'Exercícios'")
        available_categories = [row[0] for row in cursor.fetchall()]

        if categories:
            selected_categories = categories
            placeholders = ",".join(["?"] * len(selected_categories))
            query = f"""
                SELECT r.id, r.title, r.description, r.link,
                    EXISTS(
                        SELECT 1 FROM user_likes ul
                        WHERE ul.resource_id = r.id AND ul.username = ?
                    ) AS liked
                FROM resources r
                WHERE r.type = 'Exercícios' AND r.category IN ({placeholders})
                ORDER BY liked DESC, r.title ASC
            """
            cursor.execute(query, (user.username, *selected_categories))
        else:
            cursor.execute("""
                SELECT r.id, r.title, r.description, r.link,
                       EXISTS(SELECT 1 FROM user_likes ul WHERE ul.resource_id = r.id AND ul.username = ?) AS liked
                FROM resources r
                WHERE r.type = 'Exercícios'
                ORDER BY liked DESC, r.title ASC
            """, (user.username,))
        exercicios = cursor.fetchall()
    except Exception as e:
        return templates.TemplateResponse("exercicios.html", {
            "request": request,
            "exercicios": [],
            "categories": [],
            "user": user,
            "error": f"Erro ao aceder aos exercícios: {str(e)}"
        })
    finally:
        conn.close()
    return templates.TemplateResponse("exercicios.html", {
        "request": request,
        "exercicios": [{"id": row[0], "title": row[1], "description": row[2], "link": row[3], "liked": bool(row[4])} for row in exercicios],
        "categories": available_categories,
        "user": user
    })


@app.get("/documents", response_class=HTMLResponse)
def docs_page(request: Request, user=Depends(manager), categories: List[str] = Query(None)):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT DISTINCT category FROM resources WHERE type = 'Documento'")
        available_categories = [row[0] for row in cursor.fetchall()]

        if categories:
            selected_categories = categories
            placeholders = ",".join(["?"] * len(selected_categories))
            query = f"""
                SELECT r.id, r.title, r.description, r.link,
                    EXISTS(
                        SELECT 1 FROM user_likes ul
                        WHERE ul.resource_id = r.id AND ul.username = ?
                    ) AS liked
                FROM resources r
                WHERE r.type = 'Documento' AND r.category IN ({placeholders})
                ORDER BY liked DESC, r.title ASC
            """
            cursor.execute(query, (user.username, *selected_categories))
        else:
            cursor.execute("""
                SELECT r.id, r.title, r.description, r.link,
                       EXISTS(
                           SELECT 1 FROM user_likes ul
                           WHERE ul.resource_id = r.id AND ul.username = ?
                       ) AS liked
                FROM resources r
                WHERE r.type = 'Documento'
                ORDER BY liked DESC, r.title ASC
            """, (user.username,))
        documentos = cursor.fetchall()
    except Exception as e:
        return templates.TemplateResponse("documents.html", {
            "request": request,
            "documentos": [],
            "categories": [],
            "user": user,
            "error": f"Erro ao aceder aos documentos: {str(e)}"
        })
    finally:
        conn.close()
    return templates.TemplateResponse("documents.html", {
        "request": request,
        "documentos": [{"id": row[0], "title": row[1], "description": row[2], "link": row[3], "liked": bool(row[4])} for row in documentos],
        "categories": available_categories,
        "user": user
    })


@app.get("/livros", response_class=HTMLResponse)
def livros_page(request: Request, user=Depends(manager), categories: List[str] = Query(None)):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT DISTINCT category FROM resources WHERE type = 'Livro'")
        available_categories = [row[0] for row in cursor.fetchall()]

        if categories:
            selected_categories = categories
            placeholders = ",".join(["?"] * len(selected_categories))
            query = f"""
                SELECT r.id, r.title, r.description, r.link, r.image_path,
                       EXISTS(SELECT 1 FROM user_likes ul WHERE ul.resource_id = r.id AND ul.username = ?) AS liked
                FROM resources r
                WHERE r.type = 'Livro' AND r.category IN ({placeholders})
                ORDER BY liked DESC, r.title ASC
            """
            cursor.execute(query, (user.username, *selected_categories))
        else:
            cursor.execute("""
                SELECT r.id, r.title, r.description, r.link, r.image_path,
                       EXISTS(SELECT 1 FROM user_likes ul WHERE ul.resource_id = r.id AND ul.username = ?) AS liked
                FROM resources r
                WHERE r.type = 'Livro'
                ORDER BY liked DESC, r.title ASC
            """, (user.username,))
        livros = cursor.fetchall()
    except Exception as e:
        return templates.TemplateResponse("livros.html", {
            "request": request,
            "livros": [],
            "categories": [],
            "user": user,
            "error": f"Erro ao aceder aos livros: {str(e)}"
        })
    finally:
        conn.close()
    return templates.TemplateResponse("livros.html", {
        "request": request,
        "livros": [
            {
                "id": row[0],
                "title": row[1],
                "description": row[2],
                "link": row[3],
                "image_path": row[4],
                "liked": bool(row[5])
            } for row in livros
        ],
        "categories": available_categories,
        "user": user
    })

#historico de mensagens
@app.get("/history", response_class=HTMLResponse)
def history_page(request: Request, user=Depends(manager)):
    hashed_username = hashlib.sha256(user.username.encode('utf-8')).hexdigest()
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT sender, message, timestamp FROM chat_messages
            WHERE username = ?
            ORDER BY timestamp ASC
        """, (hashed_username,))
        chat_history = cursor.fetchall()
    except Exception as e:
        conn.close()
        return templates.TemplateResponse("history.html", {
            "request": request,
            "user": user,
            "chat_history": [],
            "error": f"Erro ao aceder ao histórico: {str(e)}"
        })
    finally:
        conn.close()
    formatted_history = [
        {"sender": row[0], "message": row[1], "timestamp": row[2]} for row in chat_history
    ]
    return templates.TemplateResponse("history.html", {
        "request": request,
        "user": user,
        "chat_history": formatted_history
    })

@app.get("/resolverExercicios", response_class=HTMLResponse)
def resolver_exercicios_page(request: Request, user=Depends(manager), categories: List[str] = Query(None)):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT DISTINCT r.category
            FROM resources r
            JOIN exercises e ON r.id = e.sheet_id
            WHERE r.type = 'Exercícios'
        """)
        available_categories = [row[0] for row in cursor.fetchall()]

        if categories:
            placeholders = ",".join(["?"] * len(categories))
            query = f"""
                SELECT e.id, e.question, r.link
                FROM exercises e
                JOIN resources r ON e.sheet_id = r.id
                WHERE r.category IN ({placeholders})
            """
            cursor.execute(query, categories)
        else:
            cursor.execute("""
                SELECT e.id, e.question, r.link
                FROM exercises e
                JOIN resources r ON e.sheet_id = r.id
            """)
        exercises = cursor.fetchall()
    except Exception as e:
        return templates.TemplateResponse("resolverExercicios.html", {
            "request": request,
            "user": user,
            "exercises": [],
            "categories": [],
            "error": f"Erro ao aceder aos exercícios: {str(e)}"
        })
    finally:
        conn.close()
    return templates.TemplateResponse("resolverExercicios.html", {
        "request": request,
        "user": user,
        "exercises": [{"id": row[0], "question": row[1], "link": row[2]} for row in exercises],
        "categories": available_categories
    })

@app.post("/validar_resposta")
async def validar_resposta(request: Request, user=Depends(manager)):
    data = await request.json()
    exercise_id = data.get("exercise_id")
    user_answer = data.get("answer").strip().lower()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT answer FROM exercises WHERE id = ?
        """, (exercise_id,))
        correct_answer = cursor.fetchone()
    except Exception as e:
        conn.close()
        return JSONResponse(content={"message": f"Erro ao aceder ao exercício: {str(e)}"}, status_code=500)
    finally:
        conn.close()

    if not correct_answer:
        return JSONResponse(content={"message": "Exercício não encontrado."}, status_code=404)

    if user_answer == correct_answer[0].strip().lower():
        return JSONResponse(content={"message": "Resposta correta!"})
    else:
        return JSONResponse(content={"message": "Resposta incorreta. Tente novamente."})

@app.get("/useragreement", response_class=HTMLResponse)
def user_agreement_page():
    return templates.TemplateResponse("useragreement.html", {"request": {}})



# uvicorn main:app --reload
