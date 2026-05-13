import pandas as pd
import numpy as np
from sqlalchemy import create_engine
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor, IsolationForest
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error, r2_score
import os

print(" Démarrage de l'entraînement des modèles IA...")

# 1. Connexion à la base de données
def load_data():
    engine = create_engine("postgresql+pg8000://emsi_user:emsi_password@127.0.0.1:5433/maroc_auto_db")
    query = "SELECT titre, prix, annee, ville, marque FROM clean_cars"
    df = pd.read_sql(query, engine)
    return df

try:
    df = load_data()
    print(f" {len(df)} annonces chargées depuis la base de données.")
except Exception as e:
    print(f" Erreur lors du chargement des données: {e}")
    exit()

if df.empty:
    print(" La base de données est vide. Entraînement annulé.")
    exit()

# 2. Préparation des données (Feature Engineering)
def extract_model(row):
    try:
        # Enlever la marque du titre et prendre le premier mot
        titre = str(row['titre']).upper()
        marque = str(row['marque']).upper()
        if marque in titre:
            titre = titre.replace(marque, '').strip()
        # Prendre le premier mot comme modèle (ex: "LOGAN", "GOLF")
        modele = titre.split(' ')[0] if titre else 'INCONNU'
        return modele
    except:
        return 'INCONNU'

# Nettoyage
df['prix'] = pd.to_numeric(df['prix'], errors='coerce')
df['annee'] = pd.to_numeric(df['annee'], errors='coerce')

# Suppression des valeurs manquantes ou absurdes
df = df.dropna(subset=['prix', 'annee', 'marque', 'ville'])
df = df[(df['prix'] > 5000) & (df['prix'] < 2000000)] # Filtre prix abérrants
df = df[(df['annee'] > 1980) & (df['annee'] <= pd.Timestamp.now().year)]

# Ajout du modèle
df['modele'] = df.apply(extract_model, axis=1)

print(f"🔧 Données nettoyées: {len(df)} annonces conservées.")

# 3. Séparation features / target
X = df[['marque', 'modele', 'ville', 'annee']]
y = df['prix']

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# 4. Construction du Pipeline pour la Prédiction
categorical_features = ['marque', 'modele', 'ville']
numeric_features = ['annee']

preprocessor = ColumnTransformer(
    transformers=[
        ('num', StandardScaler(), numeric_features),
        ('cat', OneHotEncoder(handle_unknown='ignore'), categorical_features)
    ])

# Modèle de régression
price_model = Pipeline(steps=[
    ('preprocessor', preprocessor),
    ('regressor', RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1))
])

# 5. Entraînement et Évaluation du modèle de Prix
print("🧠 Entraînement du modèle de prédiction de prix...")
price_model.fit(X_train, y_train)

y_pred = price_model.predict(X_test)
mae = mean_absolute_error(y_test, y_pred)
r2 = r2_score(y_test, y_pred)

print(f" Modèle évalué -> MAE: {mae:,.0f} DH | R2: {r2:.2f}")

# 6. Modèle de détection d'anomalies (Isolation Forest)
print("🕵️ Entraînement du modèle de détection d'anomalies...")
anomaly_model = Pipeline(steps=[
    ('preprocessor', preprocessor),
    ('detector', IsolationForest(contamination=0.05, random_state=42, n_jobs=-1))
])
# On entraîne l'anomaly detection sur l'ensemble des features et aussi sur le prix
X_anomaly = df[['marque', 'modele', 'ville', 'annee', 'prix']]

# Pour l'Isolation forest sur incluant le prix 
preprocessor_anomaly = ColumnTransformer(
    transformers=[
        ('num', StandardScaler(), ['annee', 'prix']),
        ('cat', OneHotEncoder(handle_unknown='ignore'), ['marque', 'modele', 'ville'])
    ])

anomaly_model = Pipeline(steps=[
    ('preprocessor', preprocessor_anomaly),
    ('detector', IsolationForest(contamination=0.05, random_state=42, n_jobs=-1))
])
anomaly_model.fit(X_anomaly)

# 7. Sauvegarde des modèles
os.makedirs('models', exist_ok=True)
joblib.dump(price_model, 'models/price_model.joblib')
joblib.dump(anomaly_model, 'models/anomaly_model.joblib')

# On sauvegarde également le DataFrame de référence pour la partie "Recommandation"
df.to_csv('models/ref_data.csv', index=False)

print(" Modèles sauvegardés dans le dossier 'models/'. Terminé avec succès ! ")
