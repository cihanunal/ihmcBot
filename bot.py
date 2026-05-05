import pandas as pd
import re
import telebot
from telebot.types import Message

# === TELEGRAM BOT TOKEN ===
API_TOKEN = '6145966425:AAEbkI8vW9P3FcicYuU6uHIEan7TAHHNVUM'
bot = telebot.TeleBot(API_TOKEN, parse_mode="HTML")

# === LİNKLER ===
SHEET_ID = "1b6K9svdyT_RrgGCFsGYO5nrmPPYw6pkvO-BTzfwNT9k"
URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=xlsx"

PROGRAM_SHEET_ID = "1Polxg5n-J0VueJifvjlgoGvXITVvnBbJpgSjHJ6imYY"
PROGRAM_URL = f"https://docs.google.com/spreadsheets/d/{PROGRAM_SHEET_ID}/export?format=xlsx"

# === GLOBAL VERİ DEPOLARI ===
raw_data = {}
bildiriler = {}
katilimcilar = {}

# === YARDIMCI FONKSİYONLAR ===
def turkce_buyuk(metin):
    if not isinstance(metin, str) or not metin: return ""
    return metin.replace('i', 'İ').replace('ı', 'I').replace('ş', 'Ş').replace('ğ', 'Ğ').replace('ü', 'Ü').replace('ö', 'Ö').replace('ç', 'Ç').upper()

def temiz_metin(metin):
    if not isinstance(metin, str) or not metin: return ""
    m = metin.upper().replace('İ','I').replace('Ğ','G').replace('Ü','U').replace('Ş','S').replace('Ö','O').replace('Ç','C')
    m = re.sub(r'[^A-Z0-9 ]', '', m) 
    return re.sub(r'\s+', ' ', m).strip()

def super_temiz(metin):
    if not isinstance(metin, str) or not metin: return ""
    m = turkce_buyuk(metin)
    return m.replace('Ö', 'O').replace('Ü', 'U').replace('Ş', 'S').replace('Ç', 'C').replace('Ğ', 'G').replace('İ', 'I')

def temiz_isim(isim):
    if not isinstance(isim, str) or str(isim).strip() == '': return ""
    i = str(isim).upper().replace('İ','I').replace('Ğ','G').replace('Ü','U').replace('Ş','S').replace('Ö','O').replace('Ç','C')
    unvan_paternleri = [r"^PROF\.?\s*DR\.?", r"^DOC\.?\s*DR\.?", r"^DR\.?\s*OGR\.?\s*UYESI", r"^DR\.?", r"^UZM\.?", r"^ARAS\.?\s*GOR\.?", r"^ARS\.?\s*GOR\.?", r"^ASSOC\.?\s*PROF\.?", r"^ASSIST\.?\s*PROF\.?", r"^PROF\.?"]
    for patern in unvan_paternleri: i = re.sub(patern, "", i).strip()
    return re.sub(r'\s+', ' ', i).strip()

def unvan_bul(row, columns, raw_val):
    for col in columns:
        if 'unvan' in str(col).lower():
            u = str(row[col]).strip()
            if u and u.lower() != 'nan': return u
    raw_upper = str(raw_val).upper()
    if "ASSOC. PROF" in raw_upper or "ASSOC PROF" in raw_upper: return "Assoc. Prof."
    if "ASSIST. PROF" in raw_upper or "ASSIST PROF" in raw_upper: return "Assist. Prof."
    if "PROF" in raw_upper: return "Prof. Dr."
    if "DOÇ" in raw_upper or "DOC" in raw_upper: return "Doç. Dr."
    if "ÖĞR" in raw_upper or "OGR" in raw_upper: return "Dr. Öğr. Üyesi"
    if "DR." in raw_upper or "DR " in raw_upper: return "Dr."
    if "UZM" in raw_upper: return "Uzm."
    if "ARŞ" in raw_upper or "ARS" in raw_upper: return "Arş. Gör."
    return ""

def get_kisi_renk_emoji(k_data):
    odeme = str(k_data.get('Odeme', '')).lower(); gorev = str(k_data.get('Gorev', '')).lower()
    bildiri_sayisi = len(k_data.get('Bildiriler', []))
    if "muaf" in odeme or "görevli" in gorev or "davetli" in gorev: return "🟣" 
    elif "indirim" in odeme or "öğrenci" in odeme or "ogrenci" in odeme: return "🟠" 
    elif "bekleniyor" in odeme: return "🟡" 
    elif "yok" in odeme: return "⚪" 
    elif bildiri_sayisi == 0: return "🔵" 
    else: return "🟢" 

def get_bildiri_renk_emoji(b_data):
    return "🟢" if b_data.get('Odeme') == 'Evet' else "🟡"

def get_program_info(b_isim, df_prog):
    if df_prog.empty: return None
    b_isim_temiz = super_temiz(b_isim)
    for idx, row in df_prog.iterrows():
        row_vals = [str(x) for x in row.values if pd.notna(x)]
        row_str = super_temiz(" ".join(row_vals))
        if b_isim_temiz in row_str:
            info = {}
            for col in df_prog.columns:
                c_low = str(col).lower()
                val = str(row[col]).strip()
                if not val or val.lower() == 'nan': continue
                if any(x in c_low for x in ['tarih', 'gün', 'gun']): info['Tarih'] = val
                elif any(x in c_low for x in ['saat', 'zaman']): info['Saat'] = val
                elif any(x in c_low for x in ['salon', 'oda', 'hall']): info['Salon'] = val
                elif any(x in c_low for x in ['sunan', 'sunucu']): info['Sunucu'] = val
            if info:
                res = []
                if 'Tarih' in info: res.append(f"📅 {info['Tarih']}")
                if 'Saat' in info: res.append(f"⏰ {info['Saat']}")
                if 'Salon' in info: res.append(f"🏢 {info['Salon']}")
                return " - ".join(res)
    return "Henüz program tablosunda yeri belli değil."

# === VERİ YÜKLEME VE İŞLEME ===
def verileri_guncelle():
    global raw_data, bildiriler, katilimcilar
    bildiriler.clear()
    katilimcilar.clear()
    
    xls = pd.ExcelFile(URL)
    raw_data = {
        'bildiri_liste': pd.read_excel(xls, sheet_name='kabul edilen bildiriler', dtype=str).fillna(''),
        'odeme': pd.read_excel(xls, sheet_name='ödeme durumu', dtype=str).fillna(''),
        'bilgi': pd.read_excel(xls, sheet_name='katılımcı bilgileri', dtype=str).fillna(''),
        'anket': pd.read_excel(xls, sheet_name='katılımcıların ankete cevapları', dtype=str).fillna(''),
        'danisma': pd.read_excel(xls, sheet_name='Kongre Bilimsel Danışma Kurulu', dtype=str).fillna(''),
        'duzenleme': pd.read_excel(xls, sheet_name='Kongre Düzenleme Kurulu', dtype=str).fillna(''),
        'bildiri_detay': pd.read_excel(xls, sheet_name='bildirilerin detayları', dtype=str).fillna(''),
        'yaka_ek': pd.read_excel(xls, sheet_name='yaka kartı ek liste', dtype=str).fillna('')
    }
    try: 
        raw_data['program'] = pd.read_excel(PROGRAM_URL, dtype=str).fillna('')
        raw_data['program'].columns = [str(c).strip() for c in raw_data['program'].columns]
    except: raw_data['program'] = pd.DataFrame()

    detay_map = {}
    for _, row in raw_data['bildiri_detay'].iterrows():
        b_adi = ""
        for col in raw_data['bildiri_detay'].columns:
            if 'bildiri' in str(col).lower() and ('ad' in str(col).lower() or 'ism' in str(col).lower()):
                b_adi = str(row[col]).strip(); break
        if b_adi:
            b_key = temiz_metin(b_adi)
            detay_map[b_key] = {"Konu": str(row.get('Konu', '')), "Butik": "Evet" if "evet" in str(row.get('Butik Bildiri', '')).lower() else ""}

    for _, row in raw_data['bildiri_liste'].iterrows():
        b_adi_orijinal = str(row.get('Bildiri Ismi', '')).strip()
        if b_adi_orijinal:
            b_key = temiz_metin(b_adi_orijinal)
            sunucu = temiz_isim(str(row.get('Sunan Yazar', '')))
            if b_key not in bildiriler:
                bildiriler[b_key] = {"Orijinal İsim": b_adi_orijinal, "Konu": detay_map.get(b_key, {}).get("Konu", "-"), "Butik": detay_map.get(b_key, {}).get("Butik", ""), "Yazarlar": [], "Sunucu": sunucu, "Odeme": "Hayır"}
            for i in range(1, 9):
                y = temiz_isim(str(row.get(f'Yazar {i}', '')))
                if y and y not in bildiriler[b_key]["Yazarlar"]: bildiriler[b_key]["Yazarlar"].append(y)
            if sunucu and sunucu not in bildiriler[b_key]["Yazarlar"]: bildiriler[b_key]["Yazarlar"].append(sunucu)

    def kisi_islet(isim, unvan="", fiziki=False, gorev="Yok", odeme="Ödeme Bekleniyor"):
        t = temiz_isim(isim)
        if not t: return
        if t not in katilimcilar:
            katilimcilar[t] = {"Orijinal İsim": turkce_buyuk(isim), "Unvan": unvan, "E-Posta": "", "Telefon": "", "Kurum": "", "Gorev": gorev, "Odeme": odeme, "Tur": "Fiziki" if fiziki else "Belirtilmedi", "Gunler": {"6": "", "7": "", "8": ""}, "Etkinlikler": "", "Bildiriler": []}
        if unvan: katilimcilar[t]["Unvan"] = unvan
        if gorev != "Yok": katilimcilar[t]["Gorev"] = gorev
        if odeme != "Ödeme Bekleniyor": katilimcilar[t]["Odeme"] = odeme

    for _, r in raw_data['danisma'].iterrows():
        isim = str(r.iloc[0]).strip()
        kisi_islet(isim, unvan=unvan_bul(r, raw_data['danisma'].columns, isim), gorev="Görevli - Bilimsel Danışma", odeme="Görevli/Davetli (Muaf)", fiziki=True)

    for _, r in raw_data['duzenleme'].iterrows():
        isim = str(r.iloc[0]).strip()
        kisi_islet(isim, unvan=unvan_bul(r, raw_data['duzenleme'].columns, isim), gorev="Görevli - Düzenleme Kurulu", odeme="Görevli/Davetli (Muaf)", fiziki=True)

    for _, r in raw_data['yaka_ek'].iterrows():
        if len(r) >= 2: kisi_islet(str(r.iloc[1]).strip(), unvan=str(r.iloc[0]).strip(), gorev=str(r.iloc[2]).strip() if len(r)>2 else "Davetli Katılımcı", odeme="Görevli/Davetli (Muaf)", fiziki=True)

    for _, r in raw_data['odeme'].iterrows(): kisi_islet(r.iloc[0], odeme=str(r.iloc[1]))

    for _, r in raw_data['bilgi'].iterrows():
        t = temiz_isim(str(r.get('Adı Soyadı', r.iloc[0])).strip())
        if t in katilimcilar:
            for c in raw_data['bilgi'].columns:
                cl = str(c).lower(); val = str(r[c]).strip()
                if val and val.lower() != 'nan':
                    if 'mail' in cl or 'posta' in cl: katilimcilar[t]["E-Posta"] = val
                    elif 'telefon' in cl or 'gsm' in cl: katilimcilar[t]["Telefon"] = val

    for _, r in raw_data['anket'].iterrows():
        ad = str(r.get('Adı Soyadı', r.iloc[0])).strip()
        t = temiz_isim(ad)
        if not t: continue
        kisi_islet(ad, unvan=unvan_bul(r, raw_data['anket'].columns, ad))
        for c in raw_data['anket'].columns:
            cl = str(c).lower(); val = str(r[c])
            if val.lower() == 'nan' or not val: continue
            if 'nasıl katılım' in cl: katilimcilar[t]["Tur"] = val
            elif '6 mayıs' in cl: katilimcilar[t]["Gunler"]["6"] = val
            elif '7 mayıs' in cl: katilimcilar[t]["Gunler"]["7"] = val
            elif '8 mayıs' in cl: katilimcilar[t]["Gunler"]["8"] = val
            elif 'etkinlik' in cl: katilimcilar[t]["Etkinlikler"] += ", " + val

    for b_key, b_v in bildiriler.items():
        bildiri_odendi = False
        for y in b_v["Yazarlar"]:
            if y not in katilimcilar: kisi_islet(y)
            if b_v["Orijinal İsim"] not in katilimcilar[y]["Bildiriler"]: katilimcilar[y]["Bildiriler"].append(b_v["Orijinal İsim"])
            if "Bekleniyor" not in str(katilimcilar[y]["Odeme"]) and "Yok" not in str(katilimcilar[y]["Odeme"]): bildiri_odendi = True
        if bildiri_odendi: bildiriler[b_key]["Odeme"] = "Evet"

    for k, v in katilimcilar.items():
        if v["Odeme"] == "Ödeme Bekleniyor" and len(v["Bildiriler"]) == 0: v["Odeme"] = "Bildirisi Yok / Kayıt Yok"

# === BOT KOMUTLARI ===

@bot.message_handler(commands=['start', 'yardim'])
def send_welcome(message: Message):
    text = (
        "🛡️ <b>IHMC Ultimate Veri Tabanı Botuna Hoş Geldin!</b>\n\n"
        "Arama yapmak için sadece isim veya bildiri adının bir kısmını yazıp göndermen yeterli. (Örn: <i>Cihan</i> veya <i>Yapay Zeka</i>)\n\n"
        "🔄 Verileri Google Sheets'ten güncel olarak çekmek için /guncelle komutunu kullanabilirsin."
    )
    bot.reply_to(message, text)

@bot.message_handler(commands=['guncelle'])
def command_guncelle(message: Message):
    msg = bot.reply_to(message, "🔄 Veriler Google Sheets üzerinden güncelleniyor, lütfen bekle...")
    try:
        verileri_guncelle()
        bot.edit_message_text("✅ Veriler başarıyla güncellendi!", chat_id=msg.chat.id, message_id=msg.message_id)
    except Exception as e:
        bot.edit_message_text(f"❌ Güncelleme hatası: {e}", chat_id=msg.chat.id, message_id=msg.message_id)

@bot.message_handler(func=lambda message: True)
def handle_search(message: Message):
    sorgu_aktif = message.text
    if len(sorgu_aktif) < 3:
        bot.reply_to(message, "⚠️ Lütfen arama yapmak için en az 3 harf girin.")
        return

    t_sorgu = temiz_metin(sorgu_aktif)
    
    found_kisiler = [k for k in katilimcilar.keys() if t_sorgu in k]
    found_bildiriler = [b for b in bildiriler.keys() if t_sorgu in b]

    if not found_kisiler and not found_bildiriler:
        bot.reply_to(message, "❌ Sonuç Bulunamadı. Lütfen ismi veya bildiri adının bir kısmını kontrol edin.")
        return

    yanit = ""
    
    # KİŞİ SONUÇLARI
    if found_kisiler:
        yanit += f"👤 <b>KİŞİ SONUÇLARI ({len(found_kisiler)})</b>\n\n"
        for k_key in found_kisiler[:5]: # Çok fazla sonuç çıkmasını önlemek için 5 ile sınırladık
            kv = katilimcilar[k_key]
            kisi_emoji = get_kisi_renk_emoji(kv)
            
            yanit += f"{kisi_emoji} <b>{turkce_buyuk(kv['Unvan'])} {kv['Orijinal İsim']}</b>\n"
            yanit += f"💳 <b>Ödeme:</b> {kv['Odeme']}\n"
            yanit += f"📌 <b>Görev:</b> {kv['Gorev']}\n"
            yanit += f"📍 <b>Tür:</b> {kv['Tur']}\n"
            tel = kv['Telefon'] if kv['Telefon'] else "Yok"
            posta = kv['E-Posta'] if kv['E-Posta'] else "Yok"
            yanit += f"📞 <b>Tel:</b> {tel} | 📧 <b>Mail:</b> {posta}\n"
            
            if kv['Bildiriler']:
                yanit += "📄 <b>Bildirileri:</b>\n"
                for b in kv['Bildiriler']:
                    b_veri = bildiriler.get(temiz_metin(b), {})
                    b_emoji = get_bildiri_renk_emoji(b_veri)
                    yanit += f"  └ {b_emoji} <i>{b[:50]}...</i>\n"
                    prog_info = get_program_info(b, raw_data['program'])
                    if prog_info: yanit += f"     🕒 {prog_info}\n"
            else:
                yanit += "📄 <b>Bildirileri:</b> Yok (Sadece Katılımcı)\n"
            yanit += "───────────────\n"
        if len(found_kisiler) > 5:
            yanit += f"<i>...ve {len(found_kisiler)-5} kişi daha. Daha spesifik arama yapabilirsiniz.</i>\n\n"

    # BİLDİRİ SONUÇLARI
    if found_bildiriler:
        yanit += f"\n📚 <b>BİLDİRİ SONUÇLARI ({len(found_bildiriler)})</b>\n\n"
        for b_key in found_bildiriler[:5]:
            bv = bildiriler[b_key]
            b_emoji = get_bildiri_renk_emoji(bv)
            odeme_durumu = "Evet, Yapıldı" if bv.get('Odeme') == 'Evet' else "Hayır, Bekliyor"
            
            yanit += f"{b_emoji} <b>{bv['Orijinal İsim']}</b>\n"
            yanit += f"💳 <b>Ödeme:</b> {odeme_durumu}\n"
            prog_info = get_program_info(bv['Orijinal İsim'], raw_data['program'])
            if prog_info: yanit += f"🕒 <b>Program:</b> {prog_info}\n"
            
            yanit += "👥 <b>Yazarlar:</b> "
            yazar_liste = []
            for y in bv['Yazarlar']:
                y_kisi = katilimcilar.get(y, {})
                y_emoji = get_kisi_renk_emoji(y_kisi)
                yazar_liste.append(f"{y_emoji} {turkce_buyuk(y_kisi.get('Orijinal İsim', y))}")
            yanit += ", ".join(yazar_liste) + "\n"
            yanit += "───────────────\n"
        if len(found_bildiriler) > 5:
            yanit += f"<i>...ve {len(found_bildiriler)-5} bildiri daha. Daha spesifik arama yapabilirsiniz.</i>\n"

    # Mesaj sınırını (4096) geçmemek için kontrol
    if len(yanit) > 4000:
        yanit = yanit[:4000] + "\n\n⚠️ <i>Sonuçlar çok uzun olduğu için kesildi. Lütfen daha daraltılmış bir arama yapın.</i>"

    bot.reply_to(message, yanit)

# === BOTU BAŞLAT ===
if __name__ == "__main__":
    print("Veriler ilk kez çekiliyor...")
    try:
        verileri_guncelle()
        print("Veriler çekildi! Bot çalışıyor...")
        bot.infinity_polling()
    except Exception as e:
        print(f"Başlangıçta veri çekilemedi: {e}")
