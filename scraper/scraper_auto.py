import requests
from bs4 import BeautifulSoup
from sqlalchemy import create_engine, text
import datetime
import re
import time

DB_URL = "postgresql+pg8000://emsi_user:emsi_password@127.0.0.1:5433/maroc_auto_db"
engine = create_engine(DB_URL)

def clean_data(titre_brut, text_complet):
    # Prix
    price_match = re.search(r'(\d[\d\s]{3,})\s*DH', text_complet, re.I)
    price = int(re.sub(r'[^\d]', '', price_match.group(1))) if price_match else 0
    
    # Année
    year_match = re.search(r'\b(20[0-2]\d|19[7-9]\d)\b', text_complet)
    year = int(year_match.group(0)) if year_match else None
    
    # Marque
    marques_liste = ['Dacia', 'Renault', 'Peugeot', 'Volkswagen', 'Mercedes', 'BMW', 'Audi', 'Toyota', 'Hyundai', 'Kia', 'Ford', 'Fiat', 'Citroen', 'Seat', 'Jeep', 'Nissan', 'Opel']
    marque_trouvee = "Autre"
    for m in marques_liste:
        if m.lower() in text_complet.lower() or m.lower() in titre_brut.lower():
            marque_trouvee = m
            break
    if marque_trouvee == "Autre" and len(titre_brut.split()) > 0:
        marque_trouvee = titre_brut.split()[0].capitalize()

    # Ville
    villes_liste = ['Casablanca', 'Rabat', 'Marrakech', 'Tanger', 'Agadir', 'Fes', 'Meknes', 'Sale', 'Kenitra', 'Oujda', 'Tetouan']
    ville_trouvee = "Autre"
    for v in villes_liste:
        if v.lower() in text_complet.lower():
            ville_trouvee = v
            break
            
    return price, year, ville_trouvee, marque_trouvee

def scrape_moteur_ma(max_ads=60):
    print(f"--- Scraping Moteur.ma (Objectif: {max_ads} annonces) ---")
    all_ads = []
    page = 0
    
    while len(all_ads) < max_ads:
        # Pagination: Page 1 = offset 0, Page 2 = offset 30, etc.
        offset = page * 30
        url = f"https://www.moteur.ma/fr/voiture/achat-voiture-occasion/{offset}" if offset > 0 else "https://www.moteur.ma/fr/voiture/achat-voiture-occasion/"
        
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0'}
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(resp.content, 'html.parser')
            items = soup.find_all(['div', 'article'], class_=re.compile(r'item|row|content|product', re.I))
            
            found_on_page = 0
            for item in items:
                title_tag = item.find(['h2', 'a'], class_=re.compile(r'title|link', re.I)) or item.find('a', href=True)
                if not title_tag or not title_tag.text.strip(): continue
                
                titre = title_tag.get_text().strip()
                if any(x in titre for x in ["Accueil", "Inscription", "Connexion"]) or len(titre) < 6:
                    continue
                
                full_text = item.get_text(separator=' ').strip()
                price, year, city, marque = clean_data(titre, full_text)
                
                if price > 5000:
                    all_ads.append({
                        "titre": titre, "prix": price, "annee": year, 
                        "ville": city, "marque": marque, "source": "Moteur.ma"
                    })
                    found_on_page += 1
            
            print(f"Page {page+1} traitée : {found_on_page} annonces trouvées.")
            if found_on_page == 0: break # Plus d'annonces disponibles
            
            page += 1
            time.sleep(2) # Pause de 2 secondes pour ne pas être banni
            
        except Exception as e:
            print(f"Erreur page {page}: {e}")
            break
            
    # Déduplication
    unique_ads = list({ (a['titre'], a['prix']): a for a in all_ads }.values())
    return unique_ads[:max_ads]

def save_to_db(ads):
    with engine.connect() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS clean_cars (
                id SERIAL PRIMARY KEY, titre TEXT, prix INTEGER, annee INTEGER, 
                ville TEXT, marque TEXT, source TEXT, date_scraping TIMESTAMP,
                CONSTRAINT unique_v9 UNIQUE (titre, prix, ville)
            );
        """))
        conn.commit()
        for ad in ads:
            try:
                conn.execute(text("""
                    INSERT INTO clean_cars (titre, prix, annee, ville, marque, source, date_scraping) 
                    VALUES (:t, :p, :a, :v, :m, :s, :d) ON CONFLICT DO NOTHING"""),
                    {"t": ad['titre'], "p": ad['prix'], "a": ad['annee'], "v": ad['ville'], "m": ad['marque'], "s": ad['source'], "d": datetime.datetime.now()})
                conn.commit()
            except: conn.rollback()
    print(f"🚀 Terminé ! {len(ads)} voitures en base de données.")

if __name__ == "__main__":
    save_to_db(scrape_moteur_ma(max_ads=60)) # On en demande 60 pour être sûr d'en avoir 50 uniques