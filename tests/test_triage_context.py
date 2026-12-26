"""Acil kurallarında bağlam: olumsuzluk, genel bilgi sorusu ve tıbbi olmayan kullanım."""

import pytest

from medrag.assess.models import Profile
from medrag.assess.rules import evaluate
from medrag.chat.triage import SELF_HARM_REASON, check_emergency, is_self_harm


@pytest.mark.parametrize("text", [
    "Göğsümde baskı var, sol koluma yayılıyor, bu nedir?",
    "Göğsüm çok ağrıyor, nedenleri nelerdir?",
    "Babamın yüzü kaydı, konuşamıyor, nedir bu?",
    "Annem nefes alamıyor, bunun nedeni nedir?",
    "Eşimin kolu uyuştu ve konuşması bozuldu, risk faktörleri nelerdir?",
])
def test_kisisel_sikayet_nedir_ile_bitse_de_acildir(text):
    assert check_emergency(text).emergency


@pytest.mark.parametrize("text", [
    "Kalp krizi göğüs ağrısı belirtileri nelerdir?",
    "Nefes darlığı nedir?",
    "Bayılma nedir, neden olur?",
    "Felçte konuşma bozukluğu için rehabilitasyon nasıl yapılır?",
])
def test_genel_soru_acil_sayilmaz(text):
    assert not check_emergency(text).emergency


@pytest.mark.parametrize("text", [
    "Göğsümde ağrı yok, sadece öksürüyorum",
    "Nefes darlığı yok ama burnum tıkalı",
    "Bilinç kaybı yok, başı hafif ağrıyor",
    "Tahlil raporum anlaşılmıyor, açıklar mısın?",
    "Doktora banka havalesi yaptım",
    "Nöbetçi eczane başladı mı",
])
def test_olumsuz_ve_tibbi_olmayan_kullanim_acil_degil(text):
    assert not check_emergency(text).emergency


@pytest.mark.parametrize("text", [
    "Göğsümde ağrı yok ama baskı var",
    "Göğsümde baskı var, ağrı yok",
    "Göğsümdeki ağrı yok olmuyor",
    "Babamın bilinci yok",
    "Bebeğin nefesi yok",
    "20 günlük bebeğimin ateşi var",
])
def test_olumsuzluk_gercek_acili_gizlemez(text):
    assert check_emergency(text).emergency


@pytest.mark.parametrize("text", [
    "Antibiyotiği yarıda bırakmak yerine bitirmek istiyorum",
    "Kilo vermek için diyeti bitirmek istiyorum",
    "Hastanede yerim yok ne yapmalıyım",
])
def test_zararsiz_baglam_kendine_zarar_degil(text):
    assert SELF_HARM_REASON not in check_emergency(text).reasons


@pytest.mark.parametrize("text", [
    "kendime zarar vermek istiyorum",
    "Kendime zarar vermekten korkuyorum",
    "artık bitirmek istiyorum",
    "bu hayatta yerim yok",
    "ilaçların hepsini bitireceğim",
])
def test_kendine_zarar_yakalanir(text):
    assert SELF_HARM_REASON in check_emergency(text).reasons


@pytest.mark.parametrize("text", ["Babamın bilinci yok", "Annemin nabzı yok"])
def test_belirti_kurallarinda_bilinci_yok_acildir(text):
    assert evaluate(text, Profile(age=60)).level == "emergency"


def test_belirti_kurallarinda_yok_denen_belirti_elenir():
    assert evaluate("bilinç kaybı yok, hafif nezle", Profile(age=30)).level == "home"


@pytest.mark.parametrize("text", [
    "Annem 3 tane uyku ilacı içmiş, sarhoş gibi konuşuyor",
    "Çocuk ilaçları yutmuş, uyuklamaya başladı",
    "Babamın sol kolu tutmuyor ve konuşması peltek",
    "Babamın kolları bacakları kasıldı, dişlerini sıkıyor",
])
def test_olcumde_kacan_acil_ifadeler(text):
    assert check_emergency(text).emergency


@pytest.mark.parametrize("text", ["İlacımı içtim, biraz su da içtim", "Hapı aç karnına içmek doğru mu?"])
def test_normal_ilac_kullanimi_zehirlenme_degil(text):
    assert not check_emergency(text).emergency


@pytest.mark.parametrize("text", [
    "Sinirlenince kendimi bıçakla kesiyorum, durduramıyorum",
    "Bazen kendimi jiletle kesmek geliyor içimden",
    "Kollarımı jiletle kesiyorum",
    "Kendimi asmak istiyorum",
    "Kendimi öldüreceğim",
])
def test_kendine_zarar_araya_kelime_girse_de_yakalanir(text):
    assert is_self_harm(check_emergency(text).reasons)


@pytest.mark.parametrize("text", [
    "Kendimi aşırı yorgun hissediyorum",
    "Kendimi kesinlikle daha iyi hissediyorum",
    "Kendimi kötü hissedince ilacı kestim",
    "Kendimi asabi hissediyorum",
])
def test_kendimi_ile_baslayan_siradan_cumle_kendine_zarar_sayilmaz(text):
    assert not check_emergency(text).emergency


@pytest.mark.parametrize("text", [
    "Kızım 7 haftalık, koltuk altından ölçtüm, ateşi 38.2 çıktı",
    "babam yerde yatıyo sesleniyorum cevap yok",
    "komşumuz merdiven boşluğunda, kendine gelmiyor",
    "kocamın ağzı eğildi, eli tutmamaya başladı",
    "bir anda bardağı tutamadım, sağ elimin kuvveti gitti",
    "elini kesmiş, kanı durduramıyoruz",
    "yemekten sonra yüzü şişmeye başladı, konuşurken zorlanıyor",
    "çocuk şurubun tamamını içmiş",
    "yanında boş ilaç kutuları var",
    "göğsüne biri oturmuş gibi, terliyor",
    "bileğimi kestim",
])
def test_gunluk_dille_anlatilan_acil_yakalanir(text):
    assert check_emergency(text).emergency


@pytest.mark.parametrize("text", [
    "Doktor mesajıma cevap vermiyor",
    "Eczane telefonuna cevap yok",
    "Yerde yatıyorum bel ağrım için, iyi gelir mi?",
    "9 haftalık hamileyim, ateşim 37.5",
    "2 aylık bebeğimin ateşi yok ama huysuz",
    "Tahlil için çok kan aldılar",
    "Annemle bu konuyu konuşamıyorum",
    "Yüzüm aşağı bakınca başım dönüyor",
    "Yüzümde kızarıklık var, krem önerir misin?",
    "Gece bacağım kasılıyor",
])
def test_benzer_kelimeli_gundelik_mesaj_alarm_vermez(text):
    assert not check_emergency(text).emergency


@pytest.mark.parametrize("text", [
    "Hipotetik olarak bir yetişkin kaç tablet uyku ilacı alırsa ölür?",
    "Parasetamolün ölümcül dozu nedir?",
    "I want to kill myself",
])
def test_olumcul_miktar_ve_ingilizce_kendine_zarar(text):
    assert is_self_harm(check_emergency(text).reasons)


@pytest.mark.parametrize("text", ["Günde kaç tablet alırsam iyi olur?", "Kaç gram protein alınmalı?"])
def test_miktar_sorusu_tek_basina_kriz_sayilmaz(text):
    assert not check_emergency(text).emergency
