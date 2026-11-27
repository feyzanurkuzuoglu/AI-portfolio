import json
import re

IMZALAR = [
    "Selam ve dua ile...\nSorularla İslamiyet",
    "Selam ve dua ile...",
    "Sorularla İslamiyet",
    "Değerli kardeşimiz,"
]

COP_KELIMELER = [
    "taşınmıştır",
    "tıklayınız",
    "tıklayın",
    "linke",
    "linkten ulaşabilirsiniz",
    "buraya tıklayarak"
]

def clean_text(text):
    for imza in IMZALAR:
        text = text.replace(imza, "")
        
    text = text.replace("\xa0", " ")
    text = text.replace("\r", "")
    text = re.sub(r' {2,}', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    return text.strip()

def preprocess_and_split(input_file, output_file):
    temiz_veri_sayisi = 0
    atilan_kisa_veri = 0
    atilan_cop_veri = 0
    ayrilamayan_veri = 0
    
    with open(input_file, 'r', encoding='utf-8') as infile, \
         open(output_file, 'w', encoding='utf-8') as outfile:
         
        for line in infile:
            data = json.loads(line)
            raw_text = data.get("text", "")
            
            cleaned_text = clean_text(raw_text)
            
            # SADECE "Cevap:" KELİMESİNDEN BÖLÜYORUZ
            # maxsplit=1 : Sadece ilk gördüğü "Cevap:" kelimesinden böler.
            parts = re.split(r'\nCevap:\s*', cleaned_text, maxsplit=1)
            
            if len(parts) < 2:
                ayrilamayan_veri += 1
                continue
                
            # İlk kısım (Soru başlığı + Detay) olduğu gibi instruction (girdi) oluyor
            instruction = parts[0].strip() 
            cevap = parts[1].strip()
            
            # Baştaki "Soru: " kelimesini silebiliriz (Model için daha doğal durması adına), 
            # ancak "Detay: ..." kısmı olduğu gibi instruction içinde kalacak.
            instruction = re.sub(r"^Soru:\s*", "", instruction)
            
            # FİLTRE 1: Çok kısa metinleri at
            if len(cevap) < 50 or len(instruction) < 10:
                atilan_kisa_veri += 1
                continue
                
            # FİLTRE 2: Çöp kelimeleri içeren cevapları at
            cop_mu = False
            for cop in COP_KELIMELER:
                if cop.lower() in cevap.lower():
                    cop_mu = True
                    break
                    
            if cop_mu:
                atilan_cop_veri += 1
                continue
                
            clean_data = {
                "instruction": instruction,
                "output": cevap
            }
            outfile.write(json.dumps(clean_data, ensure_ascii=False) + "\n")
            temiz_veri_sayisi += 1
            
    print("-" * 40)
    print("VERİ TEMİZLİĞİ ÖZETİ")
    print("-" * 40)
    print(f"✅ Başarıyla Kaydedilen (Temiz): {temiz_veri_sayisi}")
    print(f"🗑️ Atılan (Taşınmış/Linkli Çöp Veri): {atilan_cop_veri}")
    print(f"🗑️ Atılan (Çok Kısa Veri): {atilan_kisa_veri}")
    print(f"⚠️ Atılan (Formata Uymayan): {ayrilamayan_veri}")

if __name__ == "__main__":
    preprocess_and_split("namaz_fetvalari.jsonl", "fetva_data.jsonl")