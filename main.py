import sys
import importlib

# ==================== PYTHON 3.13 AUDIOOP FIX ====================
try:
    import audioop
except ImportError:
    class AudioOpDummy:
        def __getattr__(self, name):
            return lambda *args, **kwargs: None
    sys.modules['audioop'] = AudioOpDummy()
    print("⚠️ audioop modülü taklit ediliyor (Python 3.13 fix)")

# ==================== NORMAL IMPORTS ====================
import discord
from discord import app_commands
from discord.ui import Select, View, Modal, TextInput, Button
import aiohttp
import asyncio
import os
import json
import datetime
import logging
import time
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv

# ==================== LOGGING ====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# ==================== KONFİGÜRASYON ====================
load_dotenv()

TOKEN = os.getenv('TOKEN')
OWNER_ID = int(os.getenv('OWNER_ID'))

if not TOKEN:
    logger.error("❌ TOKEN bulunamadı! .env dosyasını kontrol edin.")
    sys.exit(1)

API_TIMEOUT = 30
MAX_RETRIES = 3

# ==================== SORGU TÜRLERİ ====================
SORGU_TIPLERI = {
    'gsmtc': {
        'file': 'gsmtc.php',
        'emoji': '📱',
        'label': 'GSM → TC',
        'description': 'GSM numarasından TC kimlik sorgulama',
        'placeholder': 'Örnek: 5535146568',
        'color': 0xff8800,
        'ornek': '5535146568',
        'param': 'gsm'
    },
    'tcgsm': {
        'file': 'tcgsm.php',
        'emoji': '📞',
        'label': 'TC → GSM',
        'description': 'TC kimlikten GSM numarası sorgulama',
        'placeholder': 'Örnek: 40715114968',
        'color': 0xff00ff,
        'ornek': '40715114968',
        'param': 'tc'
    },
    'isyeri': {
        'file': 'isyeri.php',
        'emoji': '🏢',
        'label': 'İşyeri',
        'description': 'TC kimlikten işyeri sorgulama',
        'placeholder': 'Örnek: 40715114968',
        'color': 0xffaa00,
        'ornek': '40715114968',
        'param': 'tc'
    },
    'adres': {
        'file': 'adres.php',
        'emoji': '🏠',
        'label': 'Adres',
        'description': 'TC kimlikten adres sorgulama',
        'placeholder': 'Örnek: 40715114968',
        'color': 0x00ccff,
        'ornek': '40715114968',
        'param': 'tc'
    }
}

# ==================== API İSTEK YÖNETİCİSİ ====================
class APIClient:
    def __init__(self):
        self.session = None
        self.timeout = aiohttp.ClientTimeout(total=API_TIMEOUT)
        self.base_url = 'https://sanchez.tr/api/'
        
        # Gerçek tarayıcı headers - Cloudflare'ı bypass etmek için
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'tr-TR,tr;q=0.9,en;q=0.8,en-US;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache',
            'Sec-Ch-Ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"Windows"',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-origin',
            'Referer': 'https://sanchez.tr/',
            'Origin': 'https://sanchez.tr',
            'DNT': '1',
            'Upgrade-Insecure-Requests': '1'
        }
        
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(
            timeout=self.timeout,
            headers=self.headers,
            cookie_jar=aiohttp.CookieJar()
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def sorgu_yap(self, sorgu_turu: str, sorgu_degeri: str) -> Dict[str, Any]:
        """API'ye GET isteği gönderir"""
        if sorgu_turu not in SORGU_TIPLERI:
            raise ValueError(f"Geçersiz sorgu türü: {sorgu_turu}")
        
        sorgu_bilgi = SORGU_TIPLERI[sorgu_turu]
        endpoint = sorgu_bilgi['file']
        param = sorgu_bilgi.get('param', 'query')
        
        url = f"{self.base_url}{endpoint}"
        params = {param: sorgu_degeri}
        
        logger.info(f"API isteği: {url} - Param: {params}")
        
        for deneme in range(MAX_RETRIES):
            try:
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        logger.info(f"✅ API başarılı: {url}")
                        return {'success': True, 'data': data}
                    else:
                        error_text = await response.text()
                        logger.warning(f"❌ {url} → {response.status}: {error_text[:100]}")
                        
                        if deneme == MAX_RETRIES - 1:
                            return {
                                'success': False,
                                'error': f"API {response.status} hatası",
                                'status_code': response.status,
                                'detail': error_text[:200]
                            }
                        await asyncio.sleep(2)
                    
            except asyncio.TimeoutError:
                logger.warning(f"⏱️ Zaman aşımı: {url} (Deneme {deneme+1})")
                if deneme == MAX_RETRIES - 1:
                    return {'success': False, 'error': 'Zaman aşımı'}
                await asyncio.sleep(2)
                
            except aiohttp.ClientConnectorError as e:
                logger.warning(f"🔌 Bağlantı hatası: {url} - {str(e)}")
                if deneme == MAX_RETRIES - 1:
                    return {'success': False, 'error': f'Bağlantı hatası: {str(e)}'}
                await asyncio.sleep(3)
                
            except Exception as e:
                logger.error(f"⚠️ Hata: {str(e)} (Deneme {deneme+1})")
                if deneme == MAX_RETRIES - 1:
                    return {'success': False, 'error': str(e)}
                await asyncio.sleep(2)
        
        return {'success': False, 'error': 'Beklenmeyen hata'}

# ==================== DISCORD MODAL ====================
class SorguModal(Modal):
    def __init__(self, sorgu_turu: str):
        sorgu_bilgi = SORGU_TIPLERI.get(sorgu_turu, {})
        emoji = sorgu_bilgi.get('emoji', '🔍')
        label = sorgu_bilgi.get('label', sorgu_turu.capitalize())
        
        super().__init__(
            title=f"{emoji} {label} Sorgusu",
            timeout=300
        )
        
        self.sorgu_turu = sorgu_turu
        self.sorgu_bilgi = sorgu_bilgi
        
        self.sorgu_input = TextInput(
            label=f"🔎 {label} bilgisini girin",
            placeholder=sorgu_bilgi.get('placeholder', 'Bilgi girin...'),
            required=True,
            style=discord.TextStyle.short,
            max_length=100,
            min_length=1
        )
        self.add_item(self.sorgu_input)
        
        self.ek_bilgi = TextInput(
            label="📝 Ek bilgi (Opsiyonel)",
            placeholder="Sorgu hakkında not ekleyin...",
            required=False,
            style=discord.TextStyle.paragraph,
            max_length=200
        )
        self.add_item(self.ek_bilgi)

    async def on_submit(self, interaction: discord.Interaction):
        start_time = time.time()
        await interaction.response.defer(ephemeral=True)
        
        sorgu_degeri = self.sorgu_input.value.strip()
        ek_not = self.ek_bilgi.value.strip() if self.ek_bilgi.value else None
        
        if not sorgu_degeri:
            await interaction.followup.send(
                "❌ Lütfen geçerli bir sorgu değeri girin!",
                ephemeral=True
            )
            return
        
        yukleniyor_msg = await interaction.followup.send(
            f"⏳ **Sorgu işleniyor...**\n"
            f"📌 **Tür:** {self.sorgu_bilgi.get('emoji', '')} {self.sorgu_bilgi.get('label', '')}\n"
            f"🔎 **Sorgu:** `{sorgu_degeri}`",
            ephemeral=True
        )
        
        try:
            async with APIClient() as api:
                sonuc = await api.sorgu_yap(self.sorgu_turu, sorgu_degeri)
            
            elapsed_time = round(time.time() - start_time, 2)
            
            embed = await self._create_result_embed(
                sonuc, sorgu_degeri, ek_not, elapsed_time
            )
            
            await yukleniyor_msg.edit(content=None, embed=embed)
            
            if not sonuc.get('success', False):
                await interaction.followup.send(
                    "💡 **Yardım:**\n"
                    "• Sorgu değerini kontrol edin\n"
                    "• API geçici olarak kapalı olabilir\n"
                    "• Daha sonra tekrar deneyin",
                    ephemeral=True
                )
            
            logger.info(
                f"Sorgu tamamlandı - Tür: {self.sorgu_turu}, "
                f"Kullanıcı: {interaction.user.name}, "
                f"Süre: {elapsed_time}s"
            )
            
        except Exception as e:
            logger.error(f"Modal hatası: {str(e)}")
            await yukleniyor_msg.edit(
                content=f"❌ **Bir hata oluştu!**\n```\n{str(e)}\n```",
                embed=None
            )
    
    async def _create_result_embed(self, sonuc, sorgu_degeri, ek_not, elapsed_time):
        emoji = self.sorgu_bilgi.get('emoji', '🔍')
        label = self.sorgu_bilgi.get('label', self.sorgu_turu.capitalize())
        renk = self.sorgu_bilgi.get('color', 0x0099ff)
        
        embed = discord.Embed(
            title=f"{emoji} {label} Sorgu Sonucu",
            color=renk if sonuc.get('success', False) else discord.Color.red(),
            timestamp=datetime.datetime.now(datetime.timezone.utc)
        )
        
        embed.add_field(
            name="📝 Sorgulanan",
            value=f"```\n{sorgu_degeri}\n```",
            inline=False
        )
        
        if ek_not:
            embed.add_field(
                name="📌 Ek Not",
                value=f"```\n{ek_not}\n```",
                inline=False
            )
        
        embed.add_field(
            name="⏱️ İşlem Süresi",
            value=f"{elapsed_time} saniye",
            inline=True
        )
        
        if sonuc.get('success', False) and sonuc.get('data'):
            data = sonuc['data']
            
            embed.add_field(
                name="📊 Durum",
                value=f"✅ **Başarılı**",
                inline=True
            )
            
            # Veriyi parse et - API yanıt formatına göre
            if isinstance(data, dict):
                # status ve data kontrolü
                if data.get('status') == 'success' and data.get('data'):
                    veri_listesi = data['data']
                    
                    if isinstance(veri_listesi, list) and len(veri_listesi) > 0:
                        # İlk kaydı göster
                        ilk_kayit = veri_listesi[0]
                        
                        # Tüm alanları göster
                        for key, value in ilk_kayit.items():
                            if value:
                                embed.add_field(
                                    name=f"📌 {key}",
                                    value=f"```\n{value}\n```",
                                    inline=False
                                )
                        
                        # Toplam kayıt sayısı
                        embed.add_field(
                            name="📊 Toplam Kayıt",
                            value=f"```\n{len(veri_listesi)}\n```",
                            inline=True
                        )
                        
                        # Tüm veriyi JSON olarak ekle
                        embed.add_field(
                            name="📦 Tüm Veri (JSON)",
                            value=f"```json\n{json.dumps(data, indent=2, ensure_ascii=False)[:1500]}\n```",
                            inline=False
                        )
                    else:
                        embed.add_field(
                            name="📦 Veri",
                            value=f"```json\n{json.dumps(data, indent=2, ensure_ascii=False)[:1500]}\n```",
                            inline=False
                        )
                else:
                    embed.add_field(
                        name="📦 Veri",
                        value=f"```json\n{json.dumps(data, indent=2, ensure_ascii=False)[:1500]}\n```",
                        inline=False
                    )
            elif isinstance(data, list):
                if len(data) > 0:
                    ilk_kayit = data[0]
                    if isinstance(ilk_kayit, dict):
                        for key, value in ilk_kayit.items():
                            if value:
                                embed.add_field(
                                    name=f"📌 {key}",
                                    value=f"```\n{value}\n```",
                                    inline=False
                                )
                    embed.add_field(
                        name="📊 Toplam Kayıt",
                        value=f"```\n{len(data)}\n```",
                        inline=True
                    )
                embed.add_field(
                    name="📦 Tüm Veri (JSON)",
                    value=f"```json\n{json.dumps(data, indent=2, ensure_ascii=False)[:1500]}\n```",
                    inline=False
                )
            else:
                embed.add_field(
                    name="📦 Veri",
                    value=f"```\n{str(data)[:1000]}\n```",
                    inline=False
                )
        else:
            hata_mesaji = sonuc.get('error', 'Bilinmeyen hata')
            embed.add_field(
                name="❌ Hata",
                value=f"```\n{hata_mesaji}\n```",
                inline=False
            )
            if sonuc.get('detail'):
                embed.add_field(
                    name="📝 Detay",
                    value=f"```\n{sonuc['detail'][:500]}\n```",
                    inline=False
                )
        
        embed.set_footer(
            text="Made by Santes • İLLEGALTR Sorgu Bot",
            icon_url="https://i.ibb.co/KjZn9j0Q/interium.png"
        )
        
        return embed

# ==================== DISCORD SELECT MENÜ ====================
class SorguSelectView(View):
    def __init__(self):
        super().__init__(timeout=300)
        
        select_options = []
        for key, bilgi in SORGU_TIPLERI.items():
            select_options.append(
                discord.SelectOption(
                    label=f"{bilgi['emoji']} {bilgi['label']}",
                    value=key,
                    description=bilgi['description']
                )
            )
        
        self.select = Select(
            placeholder="📋 Sorgu türünü seçin...",
            options=select_options,
            min_values=1,
            max_values=1
        )
        self.select.callback = self.select_callback
        self.add_item(self.select)
        
        self.kapat_btn = Button(
            label="🗑️ Paneli Kapat",
            style=discord.ButtonStyle.red,
            custom_id="close_panel"
        )
        self.kapat_btn.callback = self.close_callback
        self.add_item(self.kapat_btn)
    
    async def select_callback(self, interaction: discord.Interaction):
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message(
                "❌ **Yetkisiz Erişim!** Bu panel sadece bot sahibi tarafından kullanılabilir.",
                ephemeral=True
            )
            return
        
        sorgu_turu = interaction.data['values'][0]
        modal = SorguModal(sorgu_turu)
        await interaction.response.send_modal(modal)
    
    async def close_callback(self, interaction: discord.Interaction):
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message(
                "❌ Bu paneli sadece bot sahibi kapatabilir.",
                ephemeral=True
            )
            return
        
        await interaction.message.delete()
        await interaction.response.send_message(
            "✅ **Panel başarıyla kapatıldı!**",
            ephemeral=True
        )

# ==================== DISCORD CLIENT ====================
class SorguBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        
        super().__init__(intents=intents)
        self.start_time = datetime.datetime.now(datetime.timezone.utc)
        
    async def on_ready(self):
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="🔍 Sorgu Paneli | .panel"
            ),
            status=discord.Status.online
        )
        logger.info(f"✅ Bot {self.user} olarak giriş yaptı!")
        logger.info(f"👑 Sahip ID: {OWNER_ID}")
        logger.info(f"📊 Sorgu Türleri: {', '.join(SORGU_TIPLERI.keys())}")
        
        for guild in self.guilds:
            logger.info(f"📌 Sunucu: {guild.name} ({guild.id})")
    
    async def on_message(self, message):
        if message.author.bot:
            return
        
        if message.content.startswith('.panel'):
            if message.author.id != OWNER_ID:
                await message.reply(
                    "❌ **Yetkisiz Erişim!** Bu komut sadece bot sahibi tarafından kullanılabilir.",
                    mention_author=False
                )
                return
            
            embed = discord.Embed(
                title='🔍 **İLLEGALTR SORGU BOT**',
                description=(
                    '**📋 Aşağıdaki menüden sorgu türünü seçin.**\n\n'
                    '**📌 Mevcut Sorgular:**\n'
                    '```\n'
                    '📱 GSM → TC      📞 TC → GSM\n'
                    '🏢 İşyeri        🏠 Adres\n'
                    '```\n'
                    '⚠️ **Sadece bot sahibi kullanabilir!**'
                ),
                color=discord.Color.dark_embed(),
                timestamp=datetime.datetime.now(datetime.timezone.utc)
            )
            
            image_url = 'https://i.ibb.co/KjZn9j0Q/interium.png'
            embed.set_image(url=image_url)
            embed.set_footer(
                text='Made by Santes • İLLEGALTR Sorgu Bot',
                icon_url='https://i.ibb.co/KjZn9j0Q/interium.png'
            )
            
            view = SorguSelectView()
            await message.channel.send(embed=embed, view=view)
            logger.info(f"Panel açıldı - Kullanıcı: {message.author.name}")
        
        elif message.content.startswith('.istatistik'):
            if message.author.id != OWNER_ID:
                return
            
            uptime = datetime.datetime.now(datetime.timezone.utc) - self.start_time
            embed = discord.Embed(
                title="📊 Bot İstatistikleri",
                color=discord.Color.gold()
            )
            embed.add_field(
                name="⏱️ Çalışma Süresi",
                value=f"```\n{str(uptime).split('.')[0]}\n```",
                inline=True
            )
            embed.add_field(
                name="🌐 Sunucu Sayısı",
                value=f"```\n{len(self.guilds)}\n```",
                inline=True
            )
            embed.add_field(
                name="📋 Sorgu Türleri",
                value=f"```\n{len(SORGU_TIPLERI)}\n```",
                inline=True
            )
            embed.set_footer(text="Made by Santes")
            await message.reply(embed=embed, mention_author=False)
        
        elif message.content.startswith('.temizle'):
            if message.author.id != OWNER_ID:
                return
            
            try:
                amount = int(message.content.split()[1]) if len(message.content.split()) > 1 else 10
                amount = min(amount, 100)
                
                deleted = await message.channel.purge(limit=amount)
                await message.channel.send(
                    f"✅ **{len(deleted)} mesaj temizlendi!**",
                    delete_after=5
                )
            except:
                await message.reply("❌ Geçersiz sayı! Örnek: `.temizle 50`")

# ==================== HEALTH CHECK (RAILWAY) ====================
def start_health_server():
    try:
        from flask import Flask, jsonify
        app = Flask(__name__)
        
        @app.route('/')
        def health():
            return jsonify({
                'status': 'ok',
                'bot': client.user.name if client.user else 'offline',
                'sorgu_turleri': len(SORGU_TIPLERI)
            })
        
        @app.route('/health')
        def health_check():
            return jsonify({'status': 'healthy', 'bot': 'running'})
        
        port = int(os.getenv('PORT', 3000))
        app.run(host='0.0.0.0', port=port, debug=False)
    except Exception as e:
        logger.warning(f"Health server başlatılamadı: {e}")

# ==================== BOTU BAŞLAT ====================
if __name__ == "__main__":
    client = SorguBot()
    
    if os.getenv('RAILWAY_ENVIRONMENT'):
        import threading
        health_thread = threading.Thread(target=start_health_server, daemon=True)
        health_thread.start()
        logger.info("🌐 Health check sunucusu başlatıldı.")
    
    try:
        client.run(TOKEN)
    except discord.LoginFailure:
        logger.error("❌ Geçersiz token! Lütfen .env dosyasındaki TOKEN'i kontrol edin.")
    except Exception as e:
        logger.error(f"❌ Bot başlatılamadı: {str(e)}")
