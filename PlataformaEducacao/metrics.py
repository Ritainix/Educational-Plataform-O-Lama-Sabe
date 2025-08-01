import sqlite3
import matplotlib.pyplot as plt

conn = sqlite3.connect('c:/Users/ritam/Documents/PlataformaEducacao/BD/tabelas2.db')
cursor = conn.cursor()

cursor.execute("""
    SELECT AVG(precision), AVG(recall), AVG(f1_score), AVG(accuracy)
    FROM recommendation_metrics
""")
avg_simple = cursor.fetchone()

#médias ponderadas por likes
cursor.execute("""
    SELECT
        SUM(precision * n_likes) / SUM(n_likes),
        SUM(recall * n_likes) / SUM(n_likes),
        SUM(f1_score * n_likes) / SUM(n_likes),
        SUM(accuracy * n_likes) / SUM(n_likes)
    FROM recommendation_metrics
    WHERE n_likes > 0
""")
avg_weighted = cursor.fetchone()

#médias agrupadas por likes
cursor.execute("""
    SELECT n_likes,
           AVG(precision),
           AVG(recall),
           AVG(f1_score),
           AVG(accuracy),
           COUNT(*)
    FROM recommendation_metrics
    GROUP BY n_likes
    ORDER BY n_likes
""")
resultados = cursor.fetchall()

#média das médias
medias_por_grupo = list(zip(*[row[1:5] for row in resultados if None not in row[1:5]]))
media_das_medias = [sum(metrica)/len(metrica) if metrica else 0 for metrica in medias_por_grupo]

recall_medias = [row[2] for row in resultados if row[2] is not None]
media_das_medias_recall = sum(recall_medias) / len(recall_medias) if recall_medias else 0

print(f"Média das médias de Recall por grupo de likes: {media_das_medias_recall:.3f}")

conn.close()

labels = ['Precisão', 'Recall', 'F1', 'Acurácia']

print("Médias das métricas por número de gostos (n_likes):\n")
for row in resultados:
    n_likes = row[0]
    metricas = row[1:5]
    count = row[5]
    print(f"n_likes = {n_likes} (n={count}):")
    for nome, valor in zip(labels, metricas):
        print(f"  {nome}: {valor:.3f}")
    print()

labels = ['Precisão', 'Recall', 'F1', 'Acurácia']
simple = [x if x is not None else 0 for x in avg_simple]
weighted = [x if x is not None else 0 for x in avg_weighted]

print("Médias Simples:")
for nome, valor in zip(labels, simple):
    print(f"{nome}: {valor:.3f}")

print("\nMédias Ponderadas (n_likes):")
for nome, valor in zip(labels, weighted):
    print(f"{nome}: {valor:.3f}")

x = range(len(labels))
width = 0.35

plt.figure(figsize=(8,5))
bars = plt.bar(x, media_das_medias, width, label='Média por Grupo')


for i, bar in enumerate(bars):
    height = bar.get_height()
    plt.text(bar.get_x() + bar.get_width()/2, height + 0.01, f"{height:.3f}", 
             ha='center', va='bottom', fontsize=10)

plt.ylabel('Valor')
plt.title('Métricas das Recomendações')
plt.xticks(x, labels)
plt.ylim(0, 1)
plt.legend()
plt.tight_layout()
plt.show()