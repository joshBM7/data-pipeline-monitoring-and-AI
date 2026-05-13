import requests
from bs4 import BeautifulSoup
from sqlalchemy import create_engine, text
import datetime
import re
import time

# Connexion à la même base de données que scraper_auto.py
DB_URL = "postgresql+pg8000://emsi_user:emsi_password@127.0.0.1:5433/maroc_auto_db"
engine = create_engine(DB_URL)

def clean_wandaloo_data(titre_brut, text_complet):
    # Prix : Wandaloo affiche souvent le prix sous forme "120 000 DH"
    price_match = re.search(r'(\d[\d\s\.,]{3,})\s*(?:DH|Dhs)', text_complet, re.I)
    if price_match:
        price_str = re.sub(r'[^\d]', '', price_match.group(1))
        price = int(price_str) if price_str else 0
    else:
        price = 0
        
    # Année : Cherche une année réaliste
    year_match = re.search(r'\b(20[0-2]\d|19[7-9]\d)\b', text_complet)
    year = int(year_match.group(0)) if year_match else None
    
    # Marque : réutilisation de la liste de Moteur.ma
    marques_liste = ['Dacia', 'Renault', 'Peugeot', 'Volkswagen', 'Mercedes', 'BMW', 'Audi', 'Toyota', 'Hyundai', 'Kia', 'Ford', 'Fiat', 'Citroen', 'Seat', 'Jeep', 'Nissan', 'Opel', 'Skoda', 'Volvo']
    marque_trouvee = "Autre"
    for m in marques_liste:
        if m.lower() in text_complet.lower() or m.lower() in titre_brut.lower():
            marque_trouvee = m
            break
            
    if marque_trouvee == "Autre" and len(titre_brut.split()) > 0:
        marque_trouvee = titre_brut.split()[0].capitalize()

    # Ville
    villes_liste = ['Casablanca', 'Rabat', 'Marrakech', 'Tanger', 'Agadir', 'Fes', 'Meknes', 'Sale', 'Kenitra', 'Oujda', 'Tetouan', 'Mohammedia']
    ville_trouvee = "Autre"
    for v in villes_liste:
        if v.lower() in text_complet.lower():
            ville_trouvee = v
            break
            
    return price, year, ville_trouvee, marque_trouvee

def scrape_wandaloo(max_ads=60):
    print(f"--- Scraping Wandaloo.com (Objectif: {max_ads} annonces) ---")
    all_ads = []
    page = 1
    
    while len(all_ads) < max_ads:
        # L'URL de pagination sur Wandaloo
        url = f"https://www.wandaloo.com/occasion/?p={page}"
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0'}
        
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            soup = BeautifulSoup(resp.content, 'html.parser')
            
            # Wandaloo utilise souvent des listes <ul> ou des divisions spécifiques pour les annonces
            items = soup.find_all('li')
            
            found_on_page = 0
            for li in items:
                link = li.find('a', href=True)
                if not link or '/occasion/' not in link['href'] or len(link['href'].split('/')) < 5:
                    continue
                
                # Le titre est souvent la deuxième partie du texte
                text_parts = li.get_text(separator='|', strip=True).split('|')
                if len(text_parts) < 3:
                    continue
                    
                titre = text_parts[1]
                if len(titre) < 5 or "vues" in titre:
                    # Fallback sur un H3 ou P si la structure change
                    titre_tag = li.find(['p', 'h3'], class_='nom')
                    titre = titre_tag.text.strip() if titre_tag else "Autre"
                    
                full_text = li.get_text(separator=' ').strip()
                price, year, city, marque = clean_wandaloo_data(titre, full_text)
                
                # Amélioration de la détection de la ville et du prix depuis le texte parsé
                if price == 0:
                    prix_str = next((p for p in text_parts if 'DH' in p), None)
                    if prix_str:
                        price_match = re.search(r'(\d[\d\s\.,]{3,})', prix_str)
                        if price_match:
                            price = int(re.sub(r'[^\d]', '', price_match.group(1)))
                            
                villes_maroc_courantes = ['Casablanca', 'Rabat', 'Marrakech', 'Tanger', 'Agadir', 'Fès', 'Meknès', 'Salé', 'Kénitra', 'Oujda', 'Tétouan', 'Mohammedia', 'El Jadida', 'Berrechid', 'Settat']
                if city == 'Autre':
                    city_found = next((p for p in text_parts if any(v in p for v in villes_maroc_courantes)), None)
                    if city_found:
                         for v in villes_maroc_courantes:
                             if v in city_found:
                                 city = v
                                 if city == 'Fès': city = 'Fes'
                                 break
                
                if price > 5000:
                    all_ads.append({
                        "titre": titre,
                        "prix": price,
                        "annee": year,
                        "ville": city,
                        "marque": marque,
                        "source": "Wandaloo.com"
                    })
                    found_on_page += 1
                    
            print(f"Page {page} de Wandaloo traitée : {found_on_page} annonces trouvées.")
            
            if found_on_page == 0: 
                print("Plus d'annonces trouvées ou fin des pages.")
                break
                
            page += 1
            time.sleep(1) # Pause pour éviter le blocage
            
        except Exception as e:
            print(f"Erreur sur Wandaloo page {page}: {e}")
            break
            
    # Déduplication
    unique_ads = list({ (a['titre'], a['prix']): a for a in all_ads }.values())
    return unique_ads[:max_ads]

def save_to_db(ads):
    with engine.connect() as conn:
        for ad in ads:
            try:
                conn.execute(text("""
                    INSERT INTO clean_cars (titre, prix, annee, ville, marque, source, date_scraping) 
                    VALUES (:t, :p, :a, :v, :m, :s, :d) ON CONFLICT DO NOTHING"""),
                    {
                        "t": ad['titre'], "p": ad['prix'], "a": ad['annee'], 
                        "v": ad['ville'], "m": ad['marque'], "s": ad['source'], 
                        "d": datetime.datetime.now()
                    })
                conn.commit()
            except Exception as e: 
                conn.rollback()
                
    print(f"🚀 Terminé ! {len(ads)} voitures de Wandaloo ajoutées en base de données.")

if __name__ == "__main__":
    ads = scrape_wandaloo(max_ads=60)
    if ads:
        save_to_db(ads)
