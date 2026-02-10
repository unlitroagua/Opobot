import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import os
import json
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("TOKEN")

DATA_FILE = "ranking.json"

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

pomodoros_activos = {}

# --------- Ranking Utilities ---------

def cargar_ranking():
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def guardar_ranking(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

def sumar_pomodoro(user_id):
    data = cargar_ranking()
    user_id = str(user_id)
    if user_id not in data:
        data[user_id] = 0
    data[user_id] += 1
    guardar_ranking(data)

# --------- Events ---------
@bot.event
async def on_ready():
    await tree.sync()
    print(f"Bot conectado como {bot.user}")

# --------- Voice Pomodoro ---------
@tree.command(name="start", description="Inicia un ciclo de estudio + descanso")
@app_commands.describe(estudio="Minutos de estudio", descanso="Minutos de descanso")
async def start(interaction: discord.Interaction, estudio: int, descanso: int):
    user = interaction.user
    if user.id in pomodoros_activos:
        await interaction.response.send_message("⚠️ Ya tienes un ciclo activo", ephemeral=True)
        return

    if interaction.user.voice is None:
        await interaction.response.send_message("❌ Debes estar en un canal de voz para iniciar", ephemeral=True)
        return

    canal = interaction.user.voice.channel
    vc = None

    if interaction.guild.voice_client:
        vc = interaction.guild.voice_client
        await vc.move_to(canal)
    else:
        vc = await canal.connect()

    mensaje = await interaction.response.send_message(f"🍅 {user.mention}, Pomodoro iniciado: {estudio} min estudio + {descanso} min descanso")

    msg = await interaction.channel.send(f"⏳ Tiempo restante: {estudio}:00")

    async def temporizador():
        total = estudio * 60
        while total > 0:
            minutos = total // 60
            segundos = total % 60
            await msg.edit(content=f"⏳ Tiempo restante estudio: {minutos:02d}:{segundos:02d}")
            await asyncio.sleep(1)
            total -= 1

        await interaction.channel.send(f"⏰ {user.mention}, ¡Estudio terminado! Inicia descanso de {descanso} min ☕")
        sumar_pomodoro(user.id)

        # Descanso
        total_descanso = descanso * 60
        descanso_msg = await interaction.channel.send(f"⏳ Tiempo restante descanso: {descanso}:00")
        while total_descanso > 0:
            minutos = total_descanso // 60
            segundos = total_descanso % 60
            await descanso_msg.edit(content=f"⏳ Tiempo restante descanso: {minutos:02d}:{segundos:02d}")
            await asyncio.sleep(1)
            total_descanso -= 1

        await interaction.channel.send(f"✅ {user.mention}, Descanso terminado, puedes iniciar otro pomodoro")

        # Salir del canal de voz al terminar
        if vc and vc.is_connected():
            await vc.disconnect()

        pomodoros_activos.pop(user.id, None)

    pomodoros_activos[user.id] = asyncio.create_task(temporizador())

@tree.command(name="cancel", description="Cancela el ciclo de pomodoro activo")
async def cancel(interaction: discord.Interaction):
    user = interaction.user
    if user.id not in pomodoros_activos:
        await interaction.response.send_message("No tienes un ciclo activo", ephemeral=True)
        return

    pomodoros_activos[user.id].cancel()
    pomodoros_activos.pop(user.id, None)
    await interaction.response.send_message(f"🛑 {user.mention}, Ciclo cancelado")

@tree.command(name="ranking", description="Muestra ranking de pomodoros")
async def ranking(interaction: discord.Interaction):
    data = cargar_ranking()
    if not data:
        await interaction.response.send_message("📊 Aún no hay pomodoros registrados")
        return

    ordenado = sorted(data.items(), key=lambda x: x[1], reverse=True)
    mensaje = "🏆 **Ranking de Pomodoros** 🏆\n\n"
    for i, (user_id, cantidad) in enumerate(ordenado[:10], start=1):
        usuario = await bot.fetch_user(int(user_id))
        mensaje += f"**{i}. {usuario.name}** — {cantidad} pomodoros\n"
    await interaction.response.send_message(mensaje)

bot.run(TOKEN)
