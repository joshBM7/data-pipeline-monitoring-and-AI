@echo off
cd C:\Users\dell\Desktop\PFA_AUTO_MAROC
call .venv\Scripts\activate
python scraper/scraper_auto.py
echo Scraping fini le %date% a %time% >> log.txt
echo Lancement de l'agent de veille...
python agents/price_monitor.py
echo Agent de veille fini le %date% a %time% >> log.txt