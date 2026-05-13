import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine
import os

# Connexion à la base de données
DB_URL = "postgresql+pg8000://emsi_user:emsi_password@127.0.0.1:5433/maroc_auto_db"
engine = create_engine(DB_URL)

def generate_comparison_report():
    print("Génération du rapport de comparaison des prix...")
    
    # Récupération des données
    with engine.connect() as conn:
        df = pd.read_sql("SELECT titre, prix, annee, ville, marque, source FROM clean_cars", conn)
    
    if df.empty:
        print("Erreur: Aucune donnée trouvée dans la base.")
        return
        
    print(f"Total annonces récupérées: {len(df)}")
    print(df['source'].value_counts())
    
    # Création du dossier pour les graphiques si nécessaire
    output_dir = "rapport_comparaison"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    # Configuration Seaborn
    sns.set_theme(style="whitegrid")
    
    # 1. Comparaison Globale des sources (Nombre & Prix Moyen)
    plt.figure(figsize=(10, 6))
    sns.countplot(data=df, x='source', palette='Set2')
    plt.title('Nombre d\'annonces par source')
    plt.ylabel('Nombre d\'annonces')
    plt.savefig(f'{output_dir}/1_volume_par_source.png')
    plt.close()
    
    # 2. Distribution des prix par source (Boxplot)
    plt.figure(figsize=(12, 8))
    # On filtre les valeurs extrêmes pour une meilleure lisibilité 
    # (parfois il y a des erreurs de saisie à plusieurs millions sur les sites)
    q_low = df["prix"].quantile(0.01)
    q_hi  = df["prix"].quantile(0.95)
    df_filtered = df[(df["prix"] < q_hi) & (df["prix"] > q_low)]
    
    sns.boxplot(x="source", y="prix", data=df_filtered, palette='Set2')
    plt.title('Distribution des prix par source (hors valeurs extrêmes extrêmes)')
    plt.ylabel('Prix (DH)')
    plt.savefig(f'{output_dir}/2_distribution_prix_source.png')
    plt.close()
    
    # 3. Comparaison du prix moyen par Marque entre les deux sites
    # On prend les 10 marques les plus fréquentes
    top_marques = df['marque'].value_counts().head(10).index
    df_top_marques = df[df['marque'].isin(top_marques)]
    
    plt.figure(figsize=(14, 8))
    sns.barplot(x="marque", y="prix", hue="source", data=df_top_marques, estimator="mean", errorbar=None, palette='Set2')
    plt.title('Prix Moyen par Marque : Moteur.ma vs Wandaloo.com')
    plt.ylabel('Prix Moyen (DH)')
    plt.xticks(rotation=45)
    plt.legend(title='Source')
    plt.tight_layout()
    plt.savefig(f'{output_dir}/3_prix_moyen_marque_compare.png')
    plt.close()
    
    # Génération d'un résumé texte
    summary = df.groupby('source').agg(
        Nb_Annonces=('prix', 'count'),
        Prix_Moyen_DH=('prix', 'mean'),
        Prix_Median_DH=('prix', 'median'),
        Prix_Min_DH=('prix', 'min'),
        Prix_Max_DH=('prix', 'max')
    ).round(0)
    
    summary.to_csv(f'{output_dir}/resume_comparaison.csv')
    print("\nRésumé de la comparaison:")
    print(summary)
    
    print(f"\nRapport généré avec succès dans le dossier '{output_dir}/'")

if __name__ == "__main__":
    generate_comparison_report()
