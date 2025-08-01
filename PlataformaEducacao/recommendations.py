import sqlite3
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
import re
from nltk.corpus import stopwords
import nltk
from sklearn.metrics import precision_score, recall_score, f1_score, accuracy_score

nltk.download('stopwords')
stop_words_pt = set(stopwords.words('portuguese'))

custom_stopwords = {
    "pt-pt", "como", "instalar", "em", "de","configurar", "guia", "de introdução", "exercícios", "resolvidos", "introdução", "aula", "criar", "tutorial", "para", "iniciantes", "conteúdo", "material", "explica", "apresenta", "aborda", "exemplo", "exemplos", "tema", "assunto",
    "informação", "detalhes", "detalhado", "detalhada", "completo", "completa", "básico", "básica", "avançado", "avançada", "passo", "passos", "passo a passo", "aprenda", "aprendizagem", "objetivo",
    "objetivos", "destina-se", "destinado", "destinada", "destinados", "destinadas", "apoio", "suporte", "utiliza", "utilizado", "utilizada", "utilizados", "utilizadas", "proporciona", "permite", "visa", "visando", "voltado", "voltada", "voltados", "voltadas", "projeto", "projetos", "propor", "proposta",
    "propostas", "proporcionar", "fornece", "fornecido", "fornecida", "fornecidos", "fornecidas", "inclui", "incluindo", "incluído", "incluída", "incluídos", "incluídas", "trata", "tratando", "tratado", "tratada",
    "tratados", "tratadas", "sobre", "com", "sem", "mais", "menos", "também", "ainda", "já", "exercício", "artigo", "material", "documento", "vídeo", "livro", "curso", "exemplo",
    "livro", "documento", "vídeo", "exercícios", "apontamentos", "manual", "notas", "curso", "aula", "fichas", "coleção", "guia", "material", "apresentação", "tutorial", "exemplo", "exemplos", "resolvidos", "propostos", "introdução", "básico", "avançado", "completo", "detalhado", "prático", "teórico", "destinado", "indicado", "apoio", "suporte",
    "iniciantes", "principiantes", "estudantes", "profissionais", "alunos", "leitores", "usuários", "público", "quem pretende", "quem deseja",
    "aprender", "ensinar", "explicar", "apresentar", "abordar", "proporcionar", "fornecer", "oferecer", "visa", "objetivo", "objetivos", "compreensão", "desenvolvimento", "visando", "permitir", "ajudar", "auxiliar", "conhecimentos", "habilidades", "capacidades", "bases", "fundamentos", "conceitos", "práticas", "técnicas", "metodologias",
    "conteúdo", "temas", "assuntos", "áreas", "tópicos", "questões", "problemas", "soluções", "explicações", "informações", "detalhes", "capítulos", "seções", "partes", "capítulo", "secção", "secções", "unidade", "unidades", "exercício", "exercícios", "propostos", "resolvidos",
    "estrutura", "organização", "organizado", "organizada", "organizadas", "organizados", "dividido", "dividida", "divididas", "divididos", "agrupado", "agrupada", "agrupadas", "agrupados",
    "exemplo", "exemplos", "prática", "prático", "práticas", "práticos", "casos", "caso", "situações", "situação", "aplicações", "aplicação", "aplicado", "aplicada", "aplicadas", "aplicados",
    "autores", "autor", "docentes", "professor", "professora", "profissionais", "departamento", "instituto", "universidade", "faculdade", "curso", "licenciatura", "disciplina", "área",
    "pdf", "ebook", "online", "link", "acesso", "disponível", "site", "canal", "youtube", "plataforma", "imagem", "imagens", "transcrição"
}

all_stopwords = stop_words_pt.union(custom_stopwords)


def concatenate_columns(row, columns):
    parts = []
    if row['title']:
        parts.extend([str(row['title'])] * 5)
    if row['category']:
        parts.append(str(row['category']))
    if row['subcategory']:
        parts.append(str(row['subcategory']))
    if 'description' in row and row['description']:
        parts.append(str(row['description']))
    return " ".join(parts)


def clean_text(text):
    text = re.sub(r"[-()?:/+.,;!]", "", text)
    text = " ".join(text.lower().split())
    words = text.split()
    #remover stopwords
    filtered_words = [word for word in words if word not in all_stopwords]
    return " ".join(filtered_words)

#recomendações
def content_filtering(user_id, db_path, threshold=0.0):
    conn = sqlite3.connect(db_path)
    resources = pd.read_sql_query("SELECT id, title, category, subcategory FROM resources", conn)
    user_likes = pd.read_sql_query("SELECT resource_id FROM user_likes WHERE username = ?", conn, params=(user_id,))
    conn.close()

    resources['full_title'] = resources.apply(lambda row: concatenate_columns(row, ['title', 'category', 'subcategory']), axis=1)
    resources['cleaned_full_title'] = resources['full_title'].apply(clean_text)

    liked_resources = resources[resources['id'].isin(user_likes['resource_id'])]
    
    if liked_resources.empty:
        print(f"Usuário {user_id} não possui likes no conjunto de dados.")
        return []

    relevant_titles = liked_resources['cleaned_full_title']
    if relevant_titles.empty:
        print(f"Não há títulos relevantes para os itens curtidos pelo usuário {user_id}.")
        return []

    tfidf = TfidfVectorizer()
    tfidf_matrix_all = tfidf.fit_transform(resources['cleaned_full_title']).astype(np.float32)
    tfidf_matrix_relevant = tfidf.transform(relevant_titles).astype(np.float32)

    title_similarity = cosine_similarity(tfidf_matrix_relevant, tfidf_matrix_all)

    #ordenar por similaridade
    recommendations = []
    for i, sim_scores in enumerate(title_similarity):
        sim_scores = list(enumerate(sim_scores))
        sim_scores = [x for x in sim_scores if x[1] > threshold]  # Filtra pelo threshold
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
        sim_scores = sim_scores[1:21]
        item_indices = [x[0] for x in sim_scores]
        recommendations.extend(resources.iloc[item_indices]['id'].values)

    recommendations = list(dict.fromkeys(recommendations))  #remover duplicados
    recommendations = [int(r) for r in recommendations]

    print("Conteúdos gostados pelo utilizador:", liked_resources)
    print("Títulos relevantes:", relevant_titles)
    print("Recomendações:", recommendations)

    return recommendations

def get_top_10_resources(db_path, content_type=None):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    if content_type:
        cursor.execute("""
            SELECT r.title, r.link, COUNT(ul.id) AS likes_count
            FROM resources r
            LEFT JOIN user_likes ul ON r.id = ul.resource_id
            WHERE r.type = ?
            GROUP BY r.id
            ORDER BY likes_count DESC
            LIMIT 10
        """, (content_type,))
    else:
        cursor.execute("""
            SELECT r.title, r.link, COUNT(ul.id) AS likes_count
            FROM resources r
            LEFT JOIN user_likes ul ON r.id = ul.resource_id
            GROUP BY r.id
            ORDER BY likes_count DESC
            LIMIT 10
        """)

    top_resources = cursor.fetchall()
    conn.close()

    return [{"title": row[0], "link": row[1], "likes": row[2]} for row in top_resources]

def get_top_10_videos(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT title, link, COUNT(ul.id) AS likes_count
        FROM resources r
        LEFT JOIN user_likes ul ON r.id = ul.resource_id
        WHERE r.type = 'Vídeo'
        GROUP BY r.id
        ORDER BY likes_count DESC
        LIMIT 10
    """)
    top_videos = cursor.fetchall()
    conn.close()
    response_text = "Ainda não gostou de nenhum conteúdo ou não temos nenhum conteúdo para recomendar, estes são os vídeos preferidos dos utilizadores:\n"
    for title, link, likes in top_videos:
        response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
    return response_text


def get_top_10_books(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT title, link, COUNT(ul.id) AS likes_count
        FROM resources r
        LEFT JOIN user_likes ul ON r.id = ul.resource_id
        WHERE r.type = 'Livro'
        GROUP BY r.id
        ORDER BY likes_count DESC
        LIMIT 10
    """)
    top_books = cursor.fetchall()
    conn.close()
    response_text = "Ainda não gostou de nenhum conteúdo ou não temos nenhum conteúdo para recomendar, estes são os livros preferidos dos utilizadores:\n"
    for title, link, likes in top_books:
        response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
    return response_text


def get_top_10_documents(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT title, link, COUNT(ul.id) AS likes_count
        FROM resources r
        LEFT JOIN user_likes ul ON r.id = ul.resource_id
        WHERE r.type = 'Documento'
        GROUP BY r.id
        ORDER BY likes_count DESC
        LIMIT 10
    """)
    top_documents = cursor.fetchall()
    conn.close()
    response_text = "Ainda não gostou de nenhum conteúdo ou não temos nenhum conteúdo para recomendar, estes são os documentos preferidos dos utilizadores:\n"
    for title, link, likes in top_documents:
        response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
    return response_text


def get_top_10_exercises(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT title, link, COUNT(ul.id) AS likes_count
        FROM resources r
        LEFT JOIN user_likes ul ON r.id = ul.resource_id
        WHERE r.type = 'Exercícios'
        GROUP BY r.id
        ORDER BY likes_count DESC
        LIMIT 10
    """)
    top_exercises = cursor.fetchall()
    conn.close()
    response_text = "Ainda não gostou de nenhum conteúdo ou não temos nenhum conteúdo para recomendar, estes são os exercícios preferidos dos utilizadores:\n"
    for title, link, likes in top_exercises:
        response_text += f'- <a href="{link}" target="_blank">{title}</a>\n'
    return response_text



def evaluate_recommendations(recommended, relevant, total_items=None):
    recommended_set = set(recommended)
    relevant_set = set(relevant)

    if total_items is None:
        raise ValueError("O parâmetro total_items é necessário para calcular a accuracy.")

    all_items = set(range(1, total_items + 1))  # IDs de 1 até total_items
    y_true = [1 if item in relevant_set else 0 for item in all_items]
    y_pred = [1 if item in recommended_set else 0 for item in all_items]

    precision = round(precision_score(y_true, y_pred), 3)
    recall = round(recall_score(y_true, y_pred), 3)
    f1 = round(f1_score(y_true, y_pred), 3)
    accuracy = round(accuracy_score(y_true, y_pred), 3)

    return {
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
        "accuracy": accuracy
    }
