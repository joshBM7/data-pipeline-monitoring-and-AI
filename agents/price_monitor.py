import os
import json
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv

# Charger les variables d'environnement
load_dotenv()

# Configuration DB
DB_URI = "postgresql+pg8000://emsi_user:emsi_password@127.0.0.1:5433/maroc_auto_db"
engine = create_engine(DB_URI)

def save_anomalies_to_json(anomalies, filepath="anomalies_detectees.json"):
    # Enregistrer les anomalies dans un fichier JSON pour qu'elles s'affichent sur le Dashboard
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(anomalies, f, ensure_ascii=False, indent=4)
        print(f"[+] {len(anomalies)} anomalies enregistrées dans {filepath}")
    except Exception as e:
        print(f"[-] Erreur lors de la sauvegarde JSON : {e}")

def check_prices():
    print("[*] Lancement de l'Agent de Veille Prix...")
    try:
        df = pd.read_sql("SELECT * FROM clean_cars ORDER BY date_scraping DESC", engine)
    except Exception as e:
        print(f"[-] Erreur de connexion DB : {e}")
        return
        
    if df.empty:
        print("[-] Aucune donnée dans la base.")
        return

    # S'assurer que le prix est numérique
    df['prix'] = pd.to_numeric(df['prix'], errors='coerce')
    df = df.dropna(subset=['prix', 'marque'])

    # Identifier les annonces les plus récentes
    latest_date = df['date_scraping'].max()
    new_cars = df[df['date_scraping'] == latest_date]

    # Identifier les prix moyens par marque et année (historique)
    historique = df[df['date_scraping'] < latest_date]
    if historique.empty:
        print("[-] Pas assez d'historique pour comparer. Utilisation de la totalité des données pour le test.")
        historique = df  

    avg_prices = historique.groupby(['marque', 'annee'])['prix'].mean().reset_index()
    avg_prices.rename(columns={'prix': 'prix_moyen'}, inplace=True)

    # Comparer
    merged = pd.merge(new_cars, avg_prices, on=['marque', 'annee'], how='left')
    
    anomalies = []
    
    for _, row in merged.iterrows():
        if pd.notna(row['prix_moyen']):
            # Si le prix chute de plus de 20% par rapport à la moyenne
            seuil = row['prix_moyen'] * 0.8
            if row['prix'] < seuil:
                diff_pct = (row['prix_moyen'] - row['prix']) / row['prix_moyen'] * 100
                titre = row.get('titre', 'Véhicule inconnu')
                anomalies.append({
                    'titre': titre,
                    'prix': float(row['prix']),
                    'prix_moyen': float(row['prix_moyen']),
                    'chute_pct': float(diff_pct),
                    'lien': str(row.get('lien', 'N/A')),
                    'date': str(latest_date)
                })

    if anomalies:
        print(f"[!] {len(anomalies)} opportunité(s) / anomalie(s) détectée(s) !")
        save_anomalies_to_json(anomalies)
    else:
        print("[+] Aucune anomalie significative détectée lors de ce passage.")
        # Vider le fichier JSON s'il n'y a plus d'anomalies (optionnel)
        if os.path.exists("anomalies_detectees.json"):
            save_anomalies_to_json([])

if __name__ == "__main__":
    check_prices()
