import networkx as nx
import matplotlib.pyplot as plt
import numpy as np
import os

# Load the GraphML file
file_path = "./dickens2/graph_chunk_entity_relation.graphml"

if not os.path.exists(file_path):
    raise FileNotFoundError(f"File not found: {file_path}")

G = nx.read_graphml(file_path)
print("Graph loaded successfully.")

# Draw the graph
fig, ax = plt.subplots(figsize=(10, 10))
pos = nx.spring_layout(G, seed=42)  # Positions for all nodes

# Calculate closeness centrality to determine node colors and sizes
closeness = nx.closeness_centrality(G)
norm = plt.Normalize(vmin=min(closeness.values()), vmax=max(closeness.values()))
colors = [plt.cm.Reds(norm(closeness[node])) for node in G.nodes()]
sizes = [2000 * closeness[node] for node in G.nodes()]

# Draw nodes, edges, and labels
nodes = nx.draw_networkx_nodes(G, pos, node_size=sizes, node_color=colors, alpha=0.8, linewidths=0.5, edgecolors='black', ax=ax)
edges = nx.draw_networkx_edges(G, pos, width=2.0, alpha=0.7, edge_color='blue', ax=ax)  # Aumentar a largura e mudar a cor das arestas
labels = nx.draw_networkx_labels(G, pos, font_size=5, font_family='sans-serif', verticalalignment='bottom', horizontalalignment='center', ax=ax)

# Add edge labels with weights
edge_labels = nx.get_edge_attributes(G, 'weight')
nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, font_size=6, font_color='red', ax=ax)

# Add color bar
sm = plt.cm.ScalarMappable(cmap='Reds', norm=norm)
sm.set_array([])
fig.colorbar(sm, ax=ax, label='Centralidade de Proximidade')

# Display the plot
plt.title("Grafo de Entidades e Relações")
plt.axis('off')
plt.tight_layout()
plt.show()