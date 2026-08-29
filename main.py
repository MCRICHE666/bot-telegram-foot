import os
import threading
import requests
import numpy as np
from scipy.stats import poisson
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

# Serveur Web minimal pour Render (Web Service)
app_web = Flask(__name__)

@app_web.route('/')
def home():
    return "Bot Telegram actif !", 200

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app_web.run(host='0.0.0.0', port=port)

# Configuration du Bot Telegram
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
FOOTBALL_API_KEY = os.environ.get("FOOTBALL_API_KEY")

def predire_match(home_score_avg, away_score_avg, max_goals=6):
    poisson_matrix = np.zeros((max_goals, max_goals))
    for i in range(max_goals):
        for j in range(max_goals):
            poisson_matrix[i, j] = poisson.pmf(i, home_score_avg) * poisson.pmf(j, away_score_avg)

    prob_home = np.sum(np.tril(poisson_matrix, -1)) * 100
    prob_draw = np.sum(np.diag(poisson_matrix)) * 100
    prob_away = np.sum(np.triu(poisson_matrix, 1)) * 100

    return round(prob_home, 1), round(prob_draw, 1), round(prob_away, 1)

def obtenir_matchs_du_jour():
    url = "https://api.football-data.org/v4/matches"
    headers = {"X-Auth-Token": FOOTBALL_API_KEY}
    try:
        response = requests.get(url, headers=headers)
        data = response.json()
        return data.get("matches", [])
    except Exception as e:
        print(f"Erreur API: {e}")
        return []

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = (
        "👋 Bienvenue sur le Bot de Prédictions Foot !\n\n"
        "Commandes disponibles :\n"
        "/predict - Obtenir les prédictions des matchs du jour"
    )
    await update.message.reply_text(msg)

async def predict(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏳ Analyse des matchs du jour en cours...")
    matchs = obtenir_matchs_du_jour()
    
    if not matchs:
        await update.message.reply_text("Aucun match majeur trouvé aujourd'hui ou limite API atteinte.")
        return

    rapport = "⚽ **PRÉDICTIONS DU JOUR** ⚽\n\n"
    for match in matchs[:5]:
        domicile = match['homeTeam']['name']
        exterieur = match['awayTeam']['name']
        competition = match['competition']['name']

        p_home, p_draw, p_away = predire_match(1.55, 1.20)

        if p_home > 50:
            prono = f"Victoire {domicile} 🟢"
        elif p_away > 50:
            prono = f"Victoire {exterieur} 🟢"
        elif p_draw > 30:
            prono = "Match Nul 🟠"
        else:
            prono = "Double chance (1X ou X2) 🔵"

        rapport += f"🏆 *{competition}*\n"
        rapport += f"⚔️ {domicile} vs {exterieur}\n"
        rapport += f"📊 Dom: {p_home}% | Nul: {p_draw}% | Ext: {p_away}%\n"
        rapport += f"💡 **Conseil : {prono}**\n\n"

    await update.message.reply_text(rapport, parse_mode="Markdown")

if __name__ == '__main__':
    if not TELEGRAM_TOKEN or not FOOTBALL_API_KEY:
        print("Erreur : Clés TELEGRAM_TOKEN ou FOOTBALL_API_KEY manquantes.")
        exit(1)

    # Lancer le serveur Web sur un thread séparé
    threading.Thread(target=run_flask, daemon=True).start()

    # Lancer le Bot Telegram
    bot_app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    bot_app.add_handler(CommandHandler("start", start))
    bot_app.add_handler(CommandHandler("predict", predict))

    print("Bot Web Service démarré...")
    bot_app.run_polling()
