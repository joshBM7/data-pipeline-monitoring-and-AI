import streamlit as st
import pandas as pd
from sqlalchemy import create_engine
import joblib
import os
import json
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase
from langchain_openai import ChatOpenAI
from langchain_community.agent_toolkits import create_sql_agent

# Configuration de la page
st.set_page_config(page_title="Dashboard PFA Auto", page_icon="🚗", layout="wide")

# Connexion DB
engine = create_engine("postgresql+pg8000://emsi_user:emsi_password@127.0.0.1:5433/maroc_auto_db")

@st.cache_data(ttl=5)
def load_data():
    return pd.read_sql("SELECT titre, prix, annee, ville, marque, source, date_scraping FROM clean_cars ORDER BY date_scraping DESC", engine)

# --- NAVIGATION ---
st.sidebar.title("Menu Rapide")
page = st.sidebar.radio("Navigation", ["📊 Analyse des Données", "🤖 Intelligence Artificielle", "💬 Assistant IA (Chatbot)"])

st.sidebar.divider()

if page == "📊 Analyse des Données":
    st.title("Analyse du Marché Automobile Marocain")
    
    # --- Alerte Agent de Veille ---
    anomalies_file = "anomalies_detectees.json"
    if os.path.exists(anomalies_file):
        try:
            with open(anomalies_file, "r", encoding="utf-8") as f:
                anomalies_data = json.load(f)
            if anomalies_data and len(anomalies_data) > 0:
                st.error(f"🚨 **ALERTE DE L'AGENT DE VEILLE** : {len(anomalies_data)} opportunité(s) de prix (baisse > 20%) détectée(s) récemment !")
                with st.expander("Voir les opportunités détectées"):
                    st.dataframe(pd.DataFrame(anomalies_data))
        except Exception as e:
            pass
    # ------------------------------
    try:
        df = load_data()
        if not df.empty:
            df['annee'] = df['annee'].apply(lambda x: str(int(x)) if pd.notnull(x) and x != 0 else "N/A")
            
            st.sidebar.header("🔍 Filtres Dataviz")
            sources_dispos = sorted(df['source'].unique())
            sources_sel = st.sidebar.multiselect("Sources", sources_dispos, default=sources_dispos)
            marques_sel = st.sidebar.multiselect("Marques", sorted(df['marque'].unique()), default=df['marque'].unique())
            
            df_filt = df[(df['marque'].isin(marques_sel)) & (df['source'].isin(sources_sel))]

            c1, c2, c3 = st.columns(3)
            c1.metric("Annonces collectées", len(df_filt))
            c2.metric("Prix Moyen Global", f"{int(df_filt['prix'].mean()):,} DH".replace(',', ' ') if not df_filt.empty else "0 DH")
            sources_str = ", ".join(sources_sel) if len(sources_sel) > 0 else "Aucune"
            c3.metric("Sources Actives", sources_str)

            st.divider()

            st.subheader("📥 Exportation pour Power BI ou Excel")
            csv = df_filt.to_csv(index=False).encode('utf-8-sig')
            st.download_button(label="Télécharger les données pour Power BI (CSV)", data=csv, file_name='pfa_auto_data.csv', mime='text/csv')

            col1, col2 = st.columns(2)
            with col1:
                st.subheader("Top Marques")
                st.bar_chart(df_filt['marque'].value_counts())
            with col2:
                st.subheader("Top Villes")
                st.bar_chart(df_filt['ville'].value_counts())

            st.subheader("📋 Liste détaillée")
            st.dataframe(df_filt, width='stretch')
            
        else:
            st.warning("Base vide. Lancez le scraper !")
    except Exception as e:
        st.error(f"Erreur : {e}")

elif page == "🤖 Intelligence Artificielle":
    st.title("Intelligence Artificielle & Machine Learning")
    
    # Vérification si les modèles existent
    price_model_path = 'models/price_model.joblib'
    anomaly_model_path = 'models/anomaly_model.joblib'
    ref_data_path = 'models/ref_data.csv'
    
    if not (os.path.exists(price_model_path) and os.path.exists(anomaly_model_path) and os.path.exists(ref_data_path)):
        st.warning("⚠️ Les modèles d'IA ne sont pas encore entraînés. Veuillez lancer le script `train_model.py` depuis votre terminal.")
    else:
        # Chargement des modèles
        @st.cache_resource
        def load_models():
            pm = joblib.load(price_model_path)
            am = joblib.load(anomaly_model_path)
            ref_df = pd.read_csv(ref_data_path)
            return pm, am, ref_df
            
        price_model, anomaly_model, ref_df = load_models()
        
        tab1, tab2, tab3 = st.tabs(["🔮 Prédiction de Prix", "💡 Recommandation", "🕵️ Détection d'Anomalies"])
        
        with tab1:
            st.header("Estimer le prix d'un véhicule")
            st.markdown("Utilisez l'algorithme Random Forest pour estimer la valeur marché d'un véhicule.")
            
            c1, c2 = st.columns(2)
            with c1:
                marque = st.selectbox("Marque", sorted(ref_df['marque'].unique()))
                modeles_dispos = sorted(ref_df[ref_df['marque'] == marque]['modele'].unique())
                modele = st.selectbox("Modèle (Extrait du titre)", modeles_dispos)
            with c2:
                annee = st.number_input("Année", min_value=1980, max_value=2026, value=2018)
                ville = st.selectbox("Ville", sorted(ref_df['ville'].unique()))
            
            if st.button("Estimer le prix", type="primary"):
                input_data = pd.DataFrame([{ 'marque': marque, 'modele': modele, 'ville': ville, 'annee': annee }])
                prediction = price_model.predict(input_data)[0]
                st.success(f"💰 Le prix estimé est de : **{prediction:,.0f} DH**".replace(',', ' '))
                
        with tab2:
            st.header("Moteur de Recommandation")
            st.markdown("Trouvez des véhicules similaires ou dans votre budget.")
            
            budget = st.slider("Votre Budget Maximum (DH)", min_value=10000, max_value=1000000, value=150000, step=5000)
            pref_marque = st.selectbox("Marque préférée (Optionnel)", ["Indifférent"] + list(sorted(ref_df['marque'].unique())))
            
            reco_df = ref_df[ref_df['prix'] <= budget]
            if pref_marque != "Indifférent":
                reco_df = reco_df[reco_df['marque'] == pref_marque]
                
            reco_df = reco_df.sort_values(by=['annee', 'prix'], ascending=[False, True]).head(10)
            
            if len(reco_df) > 0:
                st.write(f"Nous avons trouvé **{len(reco_df)}** excellentes recommandations :")
                st.dataframe(reco_df[['titre', 'prix', 'annee', 'ville']])
            else:
                st.info("Aucun véhicule ne correspond à ces critères exacts actuellement.")
                
        with tab3:
            st.header("Détection d'Anomalies (Fraude / Erreurs de prix)")
            st.markdown("L'algorithme *Isolation Forest* inspecte les annonces pour repérer des véhicules avec un prix 'anormalement' bas ou élevé comparé à l'année et au modèle.")
            
            if st.button("Lancer l'analyse sur le marché actuel"):
                with st.spinner("Analyse en cours..."):
                    # On re-lit les données fraîches si possible
                    try:
                        fresh_df = load_data()
                        fresh_df['prix'] = pd.to_numeric(fresh_df['prix'], errors='coerce')
                        fresh_df['annee'] = pd.to_numeric(fresh_df['annee'], errors='coerce')
                        fresh_df = fresh_df.dropna(subset=['prix', 'annee', 'marque', 'ville'])
                        
                        # Fonction simple pour extraire modele comme dans train_model
                        def ext_modele(r):
                            titre, mq = str(r['titre']).upper(), str(r['marque']).upper()
                            return titre.replace(mq, '').strip().split(' ')[0] if mq in titre else 'INCONNU'
                            
                        fresh_df['modele'] = fresh_df.apply(ext_modele, axis=1)
                        
                        # On prépare pour l'anomalie
                        X_anom = fresh_df[['marque', 'modele', 'ville', 'annee', 'prix']]
                        # Prediction: -1 pour anomalies, 1 pour normal
                        preds = anomaly_model.predict(X_anom)
                        
                        fresh_df['Statut'] = ["🚨 Anomalie Suspectée" if p == -1 else "✅ Normal" for p in preds]
                        anomalies = fresh_df[fresh_df['Statut'] == "🚨 Anomalie Suspectée"]
                        
                        st.warning(f"Sur {len(fresh_df)} véhicules analysés, **{len(anomalies)} anomalies** ont été détectées !")
                        st.dataframe(anomalies[['titre', 'prix', 'annee', 'ville', 'source', 'Statut']])
                        
                    except Exception as e:
                        st.error(f"Erreur d'analyse: {e}")

elif page == "💬 Assistant IA (Chatbot)":
    st.title("Assistant IA & Conseiller Automobile")
    st.markdown("Posez vos questions en langage naturel, l'agent se chargera d'interroger la base de données de manière autonome !")
    
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        st.warning("⚠️ Clé API OpenAI manquante dans le fichier .env.")
    else:
        # Initialisation de la BDD pour LangChain
        @st.cache_resource
        def init_agent():
            db_uri = "postgresql+pg8000://emsi_user:emsi_password@127.0.0.1:5433/maroc_auto_db"
            db = SQLDatabase.from_uri(db_uri)
            llm = ChatOpenAI(model="gpt-4o-mini", temperature=0) # ou gpt-4o
            
            # Instructions personnalisées pour gérer les salutations
            custom_prefix = (
                "Tu es un assistant IA chaleureux et expert en automobile au Maroc. "
                "Tu as deux capacités principales : analyser la base de données et lancer des scrapers web. "
                "Si l'utilisateur te salue (bonjour, salut), te demande comment tu vas ou te remercie, "
                "réponds de manière polie et conversationnelle SANS utiliser d'outil. "
                "Si l'utilisateur te demande de scraper de nouvelles données, d'actualiser ou de chercher sur internet, "
                "utilise l'outil ScrapeCarData. "
                "Si l'utilisateur pose une question sur les voitures en base, utilise les outils SQL."
            )
            
            from langchain_core.tools import Tool
            import subprocess
            
            def run_scraper(query: str) -> str:
                try:
                    # Lancer le script de scraping
                    subprocess.run(["python", "scraper/scraper_auto.py"], capture_output=True, text=True)
                    # Lancer l'agent de veille dans la foulée
                    subprocess.run(["python", "agents/price_monitor.py"], capture_output=True, text=True)
                    return "Le scraping web est terminé ! De nouvelles annonces ont été ajoutées à la base de données et l'agent de veille a vérifié s'il y a des anomalies."
                except Exception as e:
                    return f"Erreur lors du scraping: {str(e)}"
                    
            scrape_tool = Tool(
                name="ScrapeCarData",
                func=run_scraper,
                description="Utile UNIQUEMENT lorsque l'utilisateur demande explicitement de scraper, d'actualiser les annonces depuis internet, ou de lancer le robot Moteur.ma/Wandaloo."
            )
            
            # Création de l'agent SQL autonome avec l'outil de scraping injecté
            return create_sql_agent(
                llm, 
                db=db, 
                agent_type="openai-tools", 
                verbose=True,
                prefix=custom_prefix,
                extra_tools=[scrape_tool]
            )
            
        try:
            agent_executor = init_agent()
            
            # Gestion de l'historique de chat dans la session Streamlit
            if "messages" not in st.session_state:
                st.session_state.messages = []
                
            # Afficher les messages existants
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
                    
            # Zone de saisie
            if prompt := st.chat_input("Ex: Quelle est la Dacia Sandero la moins chère à Casablanca ?"):
                # Ajouter à l'historique utilisateur
                st.session_state.messages.append({"role": "user", "content": prompt})
                with st.chat_message("user"):
                    st.markdown(prompt)
                    
                # Réponse de l'Agent IA
                with st.chat_message("assistant"):
                    with st.spinner("Je réfléchis... et j'interroge la base de données..."):
                        response = agent_executor.invoke({"input": prompt})
                        answer = response.get("output", "Désolé, je n'ai pas pu trouver la réponse.")
                        st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
                
        except Exception as e:
            st.error(f"Erreur d'initialisation de l'agent : {e}")