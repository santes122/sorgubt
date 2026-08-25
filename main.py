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
import sys
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv

# ==================== LOGGING AYARLARI ====================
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
    logger.error("TOKEN bulunamadı! .env dosyasını kontrol edin.")
    sys.exit(1)

API_BASE = 'https://bedavapanel2.site/api/req/'
API_TIMEOUT = 30
MAX_RETRIES = 3

# ==================== SORGU TÜRLERİ ====================
SORGU_TIPLERI = {
    'adsoyad': {
        'file': 'adsoyad.php',
        'emoji': '👤',
        'label': 'Ad Soyad',
        'description': 'İsim ve soyisime göre sorgulama',
        'placeholder': 'Örnek: Ahmet Yılmaz',
        'color': 0x00ff88,
        'ornek': 'Ahmet Yılmaz'
    },
    'tcsorgu': {
        'file': 'tcsorgu.php',
        'emoji': '🆔',
        'label': 'TC Kimlik',
        'description': 'TC kimlik numarasına göre sorgulama',
        'placeholder': 'Örnek: 12345678901',
        'color': 0x0088ff,
        'ornek': '12345678901'
    },
    'gsmtc': {
        'file': 'gsmtc.php',
        'emoji': '📱',
        'label': 'GSM → TC',
        'description': 'GSM numarasından TC kimlik sorgulama',
        'placeholder': 'Örnek: 5051234567',
        'color': 0xff8800,
        'ornek': '5051234567'
    },
    'tcgsm': {
        'file': 'tcgsm.php',
        'emoji': '📞',
        'label': 'TC → GSM',
        'description': 'TC kimlikten GSM numarası sorgulama',
        'placeholder': 'Örnek: 12345678901',
        'color': 0xff00ff,
        'ornek': '12345678901'
    },
    'adres': {
        'file': 'adres.php',
        'emoji': '🏠',
        'label': 'Adres',
        'description': 'Adres bilgisine göre sorgulama',
        'placeholder': 'Örnek: İstanbul, Beşiktaş',
        'color': 0x00ccff,
        'ornek': 'İstanbul Beşiktaş'
    },
    'hane': {
        'file': 'hane.php',
        'emoji': '🏘️',
        'label': 'Hane',
        'description': 'Hane bilgisine göre sorgulama',
        'placeholder': 'Örnek: 1234',
        'color': 0xff66aa,
        'ornek': '1234'
    },
    'sokak': {
        'file': 'sokak.php',
        'emoji': '🛣️',
        'label': 'Sokak',
        'description': 'Sokak bilgisine göre sorgulama',
        'placeholder': 'Örnek: Atatürk Caddesi',
        'color': 0x66ff66,
        'ornek': 'Atatürk Caddesi'
    },
    'tapu': {
        'file': 'tapu.php',
        'emoji': '📜',
        'label': 'Tapu',
        'description': 'Tapu bilgisine göre sorgulama',
        'placeholder': 'Örnek: 1234/5678',
        'color': 0xffaa00,
        'ornek': '1234/5678'
    },
    'aile': {
        'file': 'aile.php',
        'emoji': '👨‍👩‍👧‍👦',
        'label': 'Aile',
        'description': 'Aile bilgisine göre sorgulama',
        'placeholder': 'Örnek: Yılmaz Ailesi',
        'color': 0xff66ff,
        'ornek': 'Yılmaz Ailesi'
    },
    'sülale': {
        'file': 'sülale.php',
        'emoji': '🌳',
        'label': 'Sülale',
        'description': 'Sülale bilgisine göre sorgulama',
        'placeholder': 'Örnek: Osmanlı Hanedanı',
        'color': 0x66ffcc,
        'ornek': 'Osmanlı Hanedanı'
    }
}

# ==================== API İSTEK YÖNETİCİSİ ====================
class APIClient:
    def __init__(self):
        self.session = None
        self.timeout = aiohttp.ClientTimeout(total=API_TIMEOUT)
        
    async def __aenter__(self):
        self.session = aiohttp.ClientSession(timeout=self.timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def sorgu_yap(self, sorgu_turu: str, sorgu_degeri: str) -> Dict[str, Any]:
        """API'ye sorgu gönderir ve sonucu döndürür."""
        if sorgu_turu not in SORGU_TIPLERI:
            raise ValueError(f"Geçersiz sorgu türü: {sorgu_turu}")
        
        endpoint = SORGU_TIPLERI[sorgu_turu]['file']
        url = f"{API_BASE}{endpoint}"
        
        logger.info(f"API isteği gönderiliyor: {url} - Sorgu: {sorgu_degeri}")
        
        for deneme in range(MAX_RETRIES):
            try:
                async with self.session.post(
                    url,
                    json={'query': sorgu_degeri},
                    headers={'Content-Type': 'application/json'}
                ) as response:
                    if response.status != 200:
                        logger.warning(f"API yanıt kodu: {response.status} (Deneme {deneme+1}/{MAX_RETRIES})")
                        if deneme == MAX_RETRIES - 1:
                            return {
                                'success': False,
                                'error': f"API {response.status} hatası verdi.",
                                'status_code': response.status
                            }
                        await asyncio.sleep(1)
                        continue
                    
                    data = await response.json()
                    logger.info(f"API yanıtı alındı: {data.get('success', False)}")
                    return data
                    
            except asyncio.TimeoutError:
                logger.warning(f"API zaman aşımı (Deneme {deneme+1}/{MAX_RETRIES})")
                if deneme == MAX_RETRIES - 1:
                    return {
                        'success': False,
                        'error': 'API isteği zaman aşımına uğradı.'
                    }
                await asyncio.sleep(2)
                
            except Exception as e:
                logger.error(f"API hatası: {str(e)} (Deneme {deneme+1}/{MAX_RETRIES})")
                if deneme == MAX_RETRIES - 1:
                    return {
                        'success': False,
                        'error': f'API hatası: {str(e)}'
                    }
                await asyncio.sleep(2)
        
        return {
            'success': False,
            'error': 'Beklenmeyen bir hata oluştu.'
        }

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
        
        # Sorgu giriş alanı
        self.sorgu_input = TextInput(
            label=f"🔎 {label} bilgisini girin",
            placeholder=sorgu_bilgi.get('placeholder', 'Bilgi girin...'),
            required=True,
            style=discord.TextStyle.short,
            max_length=100,
            min_length=1
        )
        self.add_item(self.sorgu_input)
        
        # Ek bilgi alanı (opsiyonel)
        self.ek_bilgi = TextInput(
            label="📝 Ek bilgi (Opsiyonel)",
            placeholder="Sorgu hakkında not ekleyin...",
            required=False,
            style=discord.TextStyle.paragraph,
            max_length=200
        )
        self.add_item(self.ek_bilgi)

    async def on_submit(self, interaction: discord.Interaction):
        """Modal gönderildiğinde çalışır."""
        start_time = time.time()
        
        # Defer reply (ephemeral - sadece kullanıcı görür)
        await interaction.response.defer(ephemeral=True)
        
        sorgu_degeri = self.sorgu_input.value.strip()
        ek_not = self.ek_bilgi.value.strip() if self.ek_bilgi.value else None
        
        if not sorgu_degeri:
            await interaction.followup.send(
                "❌ Lütfen geçerli bir sorgu değeri girin!",
                ephemeral=True
            )
            return
        
        # Yükleniyor mesajı
        yukleniyor_msg = await interaction.followup.send(
            "⏳ **Sorgu işleniyor...**\n"
            f"📌 **Tür:** {self.sorgu_bilgi.get('emoji', '')} {self.sorgu_bilgi.get('label', '')}\n"
            f"🔎 **Sorgu:** `{sorgu_degeri}`",
            ephemeral=True
        )
        
        try:
            # API isteği
            async with APIClient() as api:
                sonuc = await api.sorgu_yap(self.sorgu_turu, sorgu_degeri)
            
            # İşlem süresi
            elapsed_time = round(time.time() - start_time, 2)
            
            # Sonuç embed'i oluştur
            embed = await self._create_result_embed(
                sonuc, sorgu_degeri, ek_not, elapsed_time
            )
            
            # Yükleniyor mesajını güncelle
            await yukleniyor_msg.edit(content=None, embed=embed)
            
            # Başarısız durumda ek bilgi
            if not sonuc.get('success', False):
                await interaction.followup.send(
                    "💡 **Yardım:**\n"
                    "• Sorgu değerini kontrol edin\n"
                    "• Daha sonra tekrar deneyin\n"
                    "• Sorun devam ederse bot sahibine bildirin",
                    ephemeral=True
                )
            
            # Loglama
            logger.info(
                f"Sorgu tamamlandı - Tür: {self.sorgu_turu}, "
                f"Kullanıcı: {interaction.user.name}, "
                f"Süre: {elapsed_time}s, "
                f"Başarılı: {sonuc.get('success', False)}"
            )
            
        except Exception as e:
            logger.error(f"Modal hatası: {str(e)}")
            await yukleniyor_msg.edit(
                content=f"❌ **Bir hata oluştu!**\n```\n{str(e)}\n```",
                embed=None
            )
    
    async def _create_result_embed(
        self,
        sonuc: Dict[str, Any],
        sorgu_degeri: str,
        ek_not: Optional[str],
        elapsed_time: float
    ) -> discord.Embed:
        """Sonuç embed'ini oluşturur."""
        emoji = self.sorgu_bilgi.get('emoji', '🔍')
        label = self.sorgu_bilgi.get('label', self.sorgu_turu.capitalize())
        renk = self.sorgu_bilgi.get('color', 0x0099ff)
        
        embed = discord.Embed(
            title=f"{emoji} {label} Sorgu Sonucu",
            color=renk if sonuc.get('success', False) else discord.Color.red(),
            timestamp=datetime.datetime.utcnow()
        )
        
        # Sorgu bilgileri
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
        
        # İşlem süresi
        embed.add_field(
            name="⏱️ İşlem Süresi",
            value=f"{elapsed_time} saniye",
            inline=True
        )
        
        # API yanıtı
        if sonuc.get('success', False) and sonuc.get('data'):
            data = sonuc['data']
            
            # Durum bilgileri
            status = data.get('status', False)
            response_time = data.get('response_time', '?')
            reponse_count = data.get('reponse_count', 0)
            message = data.get('message', '')
            
            embed.add_field(
                name="📊 Durum",
                value=f"✅ **Başarılı**\n"
                      f"⏱️ Yanıt Süresi: {response_time} ms\n"
                      f"📊 Kayıt Sayısı: {reponse_count}",
                inline=True
            )
            
            if message:
                embed.add_field(
                    name="📝 Mesaj",
                    value=f"```\n{message}\n```",
                    inline=False
                )
            
            # Veri gösterimi
            if data.get('data'):
                veri = data['data']
                
                # Veri tipine göre formatlama
                if isinstance(veri, list):
                    if len(veri) > 0:
                        # İlk kaydı göster
                        ilk_kayit = veri[0]
                        if isinstance(ilk_kayit, dict):
                            # Tablo formatında göster
                            tablo = "```json\n"
                            for anahtar, deger in list(ilk_kayit.items())[:10]:
                                tablo += f"{anahtar}: {deger}\n"
                            tablo += "```"
                            embed.add_field(
                                name=f"📋 İlk Kayıt (Toplam: {len(veri)})",
                                value=tablo,
                                inline=False
                            )
                            
                            # Tüm veriyi JSON olarak
                            if len(veri) <= 5:
                                embed.add_field(
                                    name="📦 Tüm Veri",
                                    value=f"```json\n{json.dumps(veri, indent=2, ensure_ascii=False)[:1500]}\n```",
                                    inline=False
                                )
                        else:
                            embed.add_field(
                                name="📦 Veri",
                                value=f"```json\n{json.dumps(veri, indent=2, ensure_ascii=False)[:1500]}\n```",
                                inline=False
                            )
                    else:
                        embed.add_field(
                            name="📦 Veri",
                            value="```\nKayıt bulunamadı.\n```",
                            inline=False
                        )
                elif isinstance(veri, dict):
                    embed.add_field(
                        name="📦 Veri",
                        value=f"```json\n{json.dumps(veri, indent=2, ensure_ascii=False)[:1500]}\n```",
                        inline=False
                    )
                else:
                    embed.add_field(
                        name="📦 Veri",
                        value=f"```\n{str(veri)[:1000]}\n```",
                        inline=False
                    )
        else:
            # Hata durumu
            hata_mesaji = sonuc.get('error', 'Bilinmeyen hata')
            embed.add_field(
                name="❌ Hata",
                value=f"```\n{hata_mesaji}\n```",
                inline=False
            )
            
            # Hata kodu varsa
            if sonuc.get('status_code'):
                embed.add_field(
                    name="🔢 Hata Kodu",
                    value=f"```\n{sonuc['status_code']}\n```",
                    inline=True
                )
        
        # Footer
        embed.set_footer(
            text="Made by Santes • İLLEGALTR Sorgu Bot",
            icon_url="https://i.ibb.co/KjZn9j0Q/interium.png"
        )
        
        return embed

# ==================== DISCORD SELECT MENÜ ====================
class SorguSelectView(View):
    def __init__(self):
        super().__init__(timeout=300)
        
        # Select menü oluştur
        select_options = []
        for key, bilgi in SORGU_TIPLERI.items():
            select_options.append(
                discord.SelectOption(
                    label=f"{bilgi['emoji']} {bilgi['label']}",
                    value=key,
                    description=bilgi['description'],
                    emoji=bilgi.get('emoji', '🔍')
                )
            )
        
        # Seçenekleri 25'li gruplara ayır (Discord limiti)
        for i in range(0, len(select_options), 25):
            self.select = Select(
                placeholder="📋 Sorgu türünü seçin...",
                options=select_options[i:i+25],
                min_values=1,
                max_values=1
            )
            self.select.callback = self.select_callback
            self.add_item(self.select)
            break  # Sadece ilk grubu ekle (10 tane var, 25'ten az)
        
        # Butonlar
        self.yardim_btn = Button(
            label="❓ Yardım",
            style=discord.ButtonStyle.secondary,
            custom_id="help_button"
        )
        self.yardim_btn.callback = self.help_callback
        self.add_item(self.yardim_btn)
        
        self.kapat_btn = Button(
            label="🗑️ Paneli Kapat",
            style=discord.ButtonStyle.red,
            custom_id="close_panel"
        )
        self.kapat_btn.callback = self.close_callback
        self.add_item(self.kapat_btn)
    
    async def select_callback(self, interaction: discord.Interaction):
        """Select menü seçildiğinde çalışır."""
        # Owner kontrolü
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message(
                "❌ **Yetkisiz Erişim!**\n"
                "Bu panel sadece bot sahibi tarafından kullanılabilir.",
                ephemeral=True
            )
            return
        
        sorgu_turu = interaction.data['values'][0]
        modal = SorguModal(sorgu_turu)
        await interaction.response.send_modal(modal)
    
    async def help_callback(self, interaction: discord.Interaction):
        """Yardım butonuna basıldığında çalışır."""
        if interaction.user.id != OWNER_ID:
            await interaction.response.send_message(
                "❌ Bu buton sadece bot sahibi içindir.",
                ephemeral=True
            )
            return
        
        embed = discord.Embed(
            title="❓ Yardım - Sorgu Botu",
            description="**Nasıl Kullanılır?**\n\n"
                        "1️⃣ **Sorgu türünü seçin** (Ad Soyad, TC Kimlik vs.)\n"
                        "2️⃣ **Açılan pencerede bilgiyi girin**\n"
                        "3️⃣ **Sonuçları özel mesaj olarak alın**\n\n"
                        "**📌 Sorgu Türleri:**",
            color=discord.Color.blue()
        )
        
        # Sorgu türlerini göster
        for key, bilgi in SORGU_TIPLERI.items():
            embed.add_field(
                name=f"{bilgi['emoji']} {bilgi['label']}",
                value=f"`{bilgi['description']}`\nÖrnek: `{bilgi['ornek']}`",
                inline=True
            )
        
        embed.set_footer(text="Made by Santes • İLLEGALTR Sorgu Bot")
        
        await interaction.response.send_message(embed=embed, ephemeral=True)
    
    async def close_callback(self, interaction: discord.Interaction):
        """Kapat butonuna basıldığında çalışır."""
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
        self.tree = app_commands.CommandTree(self)
        self.start_time = datetime.datetime.utcnow()
        self.sorgu_sayaci = 0
        
    async def setup_hook(self):
        """Bot başlangıcında çalışır."""
        await self.tree.sync()
        logger.info("Komutlar senkronize edildi.")
    
    async def on_ready(self):
        """Bot hazır olduğunda çalışır."""
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="🔍 Sorgu Paneli | .panel"
            ),
            status=discord.Status.online
        )
        
        logger.info(f"✅ Bot {self.user} olarak giriş yaptı!")
        logger.info(f"🌐 Bot ID: {self.user.id}")
        logger.info(f"👑 Sahip ID: {OWNER_ID}")
        
        # Botun bulunduğu sunucular
        for guild in self.guilds:
            logger.info(f"📌 Sunucu: {guild.name} ({guild.id})")
    
    async def on_message(self, message):
        """Mesaj gönderildiğinde çalışır."""
        if message.author.bot:
            return
        
        # .panel komutu
        if message.content.startswith('.panel'):
            # Owner kontrolü
            if message.author.id != OWNER_ID:
                await message.reply(
                    "❌ **Yetkisiz Erişim!**\n"
                    "Bu komut sadece bot sahibi tarafından kullanılabilir.",
                    mention_author=False
                )
                return
            
            # Panel embed'i
            embed = discord.Embed(
                title='🔍 **İLLEGALTR SORGU BOT**',
                description=(
                    '**📋 Aşağıdaki menüden sorgu türünü seçin.**\n\n'
                    '**📌 Mevcut Sorgular:**\n'
                    '```\n'
                    '👤 Ad Soyad      🆔 TC Kimlik\n'
                    '📱 GSM → TC      📞 TC → GSM\n'
                    '🏠 Adres         🏘️ Hane\n'
                    '🛣️ Sokak        📜 Tapu\n'
                    '👨‍👩‍👧‍👦 Aile       🌳 Sülale\n'
                    '```\n'
                    '⚠️ **Sadece bot sahibi kullanabilir!**\n\n'
                    f'📊 **Toplam Sorgu:** {self.sorgu_sayaci}'
                ),
                color=discord.Color.dark_embed(),
                timestamp=datetime.datetime.utcnow()
            )
            
            # Resim
            image_url = 'https://i.ibb.co/KjZn9j0Q/interium.png'
            embed.set_image(url=image_url)
            
            # Footer
            embed.set_footer(
                text='Made by Santes • İLLEGALTR Sorgu Bot',
                icon_url='https://i.ibb.co/KjZn9j0Q/interium.png'
            )
            
            # View (Select menü + butonlar)
            view = SorguSelectView()
            
            await message.channel.send(embed=embed, view=view)
            logger.info(f"Panel açıldı - Kullanıcı: {message.author.name}")
        
        # .istatistik komutu
        elif message.content.startswith('.istatistik'):
            if message.author.id != OWNER_ID:
                return
            
            uptime = datetime.datetime.utcnow() - self.start_time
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
                name="📊 Toplam Sorgu",
                value=f"```\n{self.sorgu_sayaci}\n```",
                inline=True
            )
            embed.add_field(
                name="🌐 Sunucu Sayısı",
                value=f"```\n{len(self.guilds)}\n```",
                inline=True
            )
            embed.add_field(
                name="👥 Kullanıcı Sayısı",
                value=f"```\n{sum(g.member_count for g in self.guilds)}\n```",
                inline=True
            )
            embed.set_footer(text="Made by Santes")
            
            await message.reply(embed=embed, mention_author=False)
        
        # .temizle komutu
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
    """Railway için health check sunucusu."""
    try:
        from flask import Flask, jsonify
        app = Flask(__name__)
        
        @app.route('/')
        def health():
            return jsonify({
                'status': 'ok',
                'bot': client.user.name if client.user else 'offline',
                'uptime': str(datetime.datetime.utcnow() - client.start_time).split('.')[0] if hasattr(client, 'start_time') else '0'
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
    
    # Railway'de ise health check başlat
    if os.getenv('RAILWAY_ENVIRONMENT'):
        import threading
        health_thread = threading.Thread(target=start_health_server, daemon=True)
        health_thread.start()
        logger.info("🌐 Health check sunucusu başlatıldı.")
    
    # Botu çalıştır
    try:
        client.run(TOKEN)
    except discord.LoginFailure:
        logger.error("❌ Geçersiz token! Lütfen .env dosyasındaki TOKEN'i kontrol edin.")
    except Exception as e:
        logger.error(f"❌ Bot başlatılamadı: {str(e)}")
