import requests
from bs4 import BeautifulSoup
import json
import time

CATEGORY_URL = "https://sorularlaislamiyet.com/kategoriler/fikih/namaz"
BASE_URL = "https://sorularlaislamiyet.com"

def get_html(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        return response.text
    except Exception as e:
        print(f"Hata! URL çekilemedi: {url} -> {e}")
        return None

def extract_links(html):
    soup = BeautifulSoup(html, "html.parser")
    links = []
    
    # Sadece sayfanın ana içerik alanındaki linkleri hedefleyelim (Yan menüleri dışlamak için)
    main_area = soup.find("div", class_="view-content")
    search_area = main_area if main_area else soup

    for a_tag in search_area.find_all("a", href=True):
         href = a_tag["href"]
         
         # AKILLI FİLTRELEME (URL Pattern Matching)
         # 1. Link '/' ile başlamalı (Site içi link olmalı)
         # 2. Çok kısa olmamalı (Ana sayfa linkini vb. elemek için)
         if href.startswith("/") and len(href) > 15:
             
             # 3. İstenmeyen (Blacklist) kelimeleri içerenleri atla
             if any(forbidden in href for forbidden in ["/kategoriler", "/kaynak", "/altpanel", "/user", "/search", "/blog"]):
                 continue
             
             # 4. EN ÖNEMLİ KURAL: İçinde sadece 1 tane '/' olmalı. 
             # (Çünkü soru linkleri "/soru-basligi" formatında, alt kategoriler "/kategori/alt" formatında)
             if href.count('/') == 1:
                 full_url = BASE_URL + href
                 if full_url not in links:
                     links.append(full_url)
                     
    # Şimdilik deneme için 15 link yeterli, projeyi büyütürken bu limiti [:] yaparak kaldırabilirsin.
    #return links[:15]
    return links

def extract_qa(html, url):
    soup = BeautifulSoup(html, "html.parser")
    
    # 1. Başlığı Bulalım (<h1> etiketi veya #h1baslik id'si)
    title_element = soup.find("h1", id="h1baslik")
    if not title_element:
        title_element = soup.find("h1")
    title = title_element.text.strip() if title_element else "Başlıksız Soru"
    
    # 2. Soru Detayını Bulalım (<div id="sorudetaydiv">)
    soru_div = soup.find("div", id="sorudetaydiv")
    if soru_div:
        # Soru Detayı başlığını (div içindeki header'ı) temizleyelim ki sadece metin kalsın
        header_div = soru_div.find("div", class_="header")
        if header_div:
            header_div.decompose() # Header'ı HTML ağacından sil
        soru_metni = soru_div.get_text(separator=" ", strip=True)
    else:
        soru_metni = "Soru detayı bulunamadı."

    # 3. Cevabı Bulalım (<div id="cevap">)
    cevap_div = soup.find("div", id="cevap")
    
    if not cevap_div:
        # Eğer cevap_div bulunamazsa, genel okuma alanına bakalım
        cevap_div = soup.find("div", id="okuma-alani")
        
    if not cevap_div:
         print(f"Uyarı: {url} adresinde cevap bulunamadı.")
         return None

    cevap_metni = cevap_div.get_text(separator="\n", strip=True)
    
    # Kısa bir temizlik: Cevap kısmı zaten temizse direkt alıyoruz
    if len(cevap_metni) < 20:
         return None

    # LLM Eğitim Formatı: Soru (Input) ve Cevap (Output) olarak ayarlayalım
    return {
        "text": f"Soru: {title}\nDetay: {soru_metni}\nCevap: {cevap_metni}"
    }

if __name__ == "__main__":
    print("Namaz kategorisi sayfa sayfa taranıyor...")
    
    dataset = []
    sayfa_sayisi = 50 # 50 sayfa gezelim. Her sayfada ortalama 15 soru olsa ~750 veri yapar.
    
    for page in range(sayfa_sayisi):
        print(f"\n--- SAYFA {page} TARANIYOR ---")
        
        # Sayfalama parametresini URL'ye ekliyoruz
        current_url = f"{CATEGORY_URL}?page={page}"
        
        list_html = get_html(current_url)
        if not list_html:
            print(f"Sayfa {page} alınamadı, atlanıyor...")
            continue
            
        links = extract_links(list_html)
        print(f"Sayfa {page}'de {len(links)} adet soru linki bulundu.")
        
        # Eğer sayfa boşsa (bütün sayfalar bitmişse) döngüyü kır
        if len(links) == 0:
            print("Bu sayfada soru bulunamadı. Son sayfaya ulaşılmış olabilir. İşlem sonlandırılıyor.")
            break
            
        for link in links:
            print(f"[Toplam Çekilen: {len(dataset)+1}] Okunuyor: {link}")
            qa_html = get_html(link)
            if qa_html:
                 data = extract_qa(qa_html, link)
                 if data:
                     dataset.append(data)
            
            # Sunucudan ban yememek (Rate Limiting) için her soruda 1 saniye bekle
            time.sleep(1) 
            
    print("\nKayıt işlemi yapılıyor...")
    with open("namaz_fetvalari.jsonl", "w", encoding="utf-8") as f:
        for item in dataset:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
            
    print(f"Bitti! Başarıyla toplam {len(dataset)} adet veri 'namaz_fetvalari.jsonl' dosyasına kaydedildi.")