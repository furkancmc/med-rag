import re
from dataclasses import dataclass

from medrag.index.tokenize import normalize

# Her kural: (ad, regex). Metin normalize edilir (küçük harf, aksansız), kurallar da aksansız yazılır.
RULES: list[tuple[str, str]] = [
    ("kalp krizi belirtisi", (r"(gogus|gogsu|kalp)\w* .{0,40}(agri|baski|sikis|basinc|agirlik)|(agri|baski|sikis|basinc|agirlik)\w* .{0,40}(gogus|gogsu)"
        r"|agri\w* .{0,30}(kol|cene)\w* .{0,20}(yayil|vur|gid)")),
    ("felç belirtisi", r"(yuz|agiz)\w* .{0,20}(kay|carp|sark)|konus\w* .{0,25}(bozul|tutul|anlasil)|(kol|bacak|bacag)\w* .{0,20}(gucsuz|uyus|kalk)|(gucsuzluk|uyusma)\w* .{0,20}(kol|bacak|bacag)|konusma\w* bozukl|inme belirti|(kuvvet|guc) yok|yuzu\w* .{0,25}(dusmus|kaymis)|kelimeleri karistir|konusma\w* (bulanik|anlasilmiyor)|(dedi|soyledi)\w* .{0,15}anlasilm|cumle kur\w* zorlan|(kolu|bacagi)\w* tutmuyo|agzi kay"),
    ("solunum sıkıntısı", r"nefes\w* .{0,15}(alam|daral|kesil)|soluk\w* .{0,15}(alam|kesil)|nefes darlig|nefes alm\w*(iyo|iyor)|nefes almakta (cok )?zorlan|dudag\w* (mor|mosmor)|bogaz\w* kapan|hirilt|bogul"),
    ("bilinç kaybı", (r"bayil|baygin|(bilinci|suuru|nefesi|nabzi) (yok|gitti)|bilinc\w* .{0,15}(kayb|kapan|bulan|yerinde degil)|kendinde degil|uyandiram"
        r"|(uyanmiyor|uyanmadi|cevap vermiyo|tepki (yok|vermiyo))|yere yigil|yigilm")),
    ("şiddetli kanama", (r"(durmayan|dinmeyen|cok fazla|siddetli|asiri) .{0,15}kanama|kan kus|(kusm|kusuk|kusar)\w* .{0,25}kan|kan icinde|agzindan kan|kan (akiyor|akmaya)|kan gelmeye|ped yetmiyor|(cok|asiri) fazla kan|kanli kus|kanama\w* .{0,15}(durmuyor|dinmiyor)"
        r"|cok (fazla )?kan (kayb|gid)|kan\w* .{0,30}(durmad|durmuy|durmu |dinmed|dinmiy)|(durmad|durmuy)\w* .{0,20}kan")),
    ("zehirlenme / aşırı doz", (r"zehirlen|asiri doz|fazla (ilac|hap) (ic|al)|cok (ilac|hap) (ic|al)|(ilac|hap)\w* .{0,20}(fazla|cok) (ic|al)"
        r"|(camasir suyu|tiner|antifriz|bocek ilac|fare zehir|deterjan|temizleyici|lavabo acici|tarim ilac|gaz yag)\w*[^.]{0,30}\b(ic(ti|mis|ip)|yut\w*|yem\w*|yedi)"
        r"|(avuc|cok fazla|fazla) .{0,15}(hap|ilac|agri kesici)|(uyku )?hap\w* .{0,10}avuc|cozucu\w* (ic|yut)|(ic|yut)\w* .{0,30}bogazi yaniyor|(hap|ilac)\w* .{0,15}(sise|kutu)\w* .{0,10}bitir|(hap|ilac|tablet)\w* (yuttu|yutmus)(?!\w)|(kutu|sise)\w* .{0,25}ic(mis|ti)|pil yut|(hap|ilac|depresan|parasetamol)\w* .{0,25}(yut|ic)(mus|mis|tu|ti)\b.{0,60}(uyuk|uyandir|sersem|sarhos|halsiz|kusu|tepki)|camasir suyu\w* .{0,30}yudum|zirai ilac|sisesini agzina")),
    ("ciddi alerjik reaksiyon", r"(dil|bogaz|dudak)\w* .{0,15}(sis|kabar)|anafilaksi"),
    ("nöbet", (r"havale|nobet\w* .{0,15}(gecir(?!mi)|basla)|kasilma\w* .{0,10}(basla|var)"
        r"|nobet\w* .{0,30}(dakika|gecti)|kasil\w*, doktor|(agzi acik|tukuruk\w* akiyor).{0,40}kasil|(yerde|vucud\w*) .{0,15}kasil|gozleri (geriye|kay)|agzindan kopuk|kaskati|(kollar|bacaklar)\w* .{0,15}kasildi|bi(r)? ?an\w* kasildi|nobet\w* .{0,50}(uzun suruyo|kendine gelmiyo)|beden\w* sarsil|sarsilmaya basla|agzi kopur|kopuruyor|cenesi kilitlen|(dondu|sustu) .{0,40}kasil")),
    (
        "kendine zarar verme",
        (
            r"intihar|kendimi (oldur|bitir)|yasamak istemiyor|olmek ist|olumden bahset"
        r"|kendi(m|me|mi|ne|ni|si|sine|sini)? zarar|son vermek istiyorum|benden kurtul|yok olsam|hic dogmasaydim|veda (eder|mesaj)|esyalarini dagit|geride birakmak|kimseye yuk|(?<!yuzum )asagi bak|acimi cek|endiselenmene gerek kalmayacak|uyanmak istemiyorum|acisi cekmeyecegim|ac. cekmeyecegim|canima kiy|hayatima son|bilegimi kes|olsem daha iyi|yasamanin anlami yok"
        # Araya kelime girebilir ("kendimi bıçakla kesiyorum"); "aşırı", "asabi", "kesinlikle" fiil değildir.
        r"|kendimi ((?!hiss)\w+ ){0,2}(kes(?!in)|as(mak|mayi|ar\b|ay|aca|sam|iyo|tim))"
        r"|(kolumu|kollarimi|bilegimi|bileklerimi|bacagimi|bacaklarimi) (\w+ )?(kesiyo|kesmek|jiletl)"
        r"|uyuyup (hic )?uyanma|bir daha (hic )?uyanma|(hic )?uyanmasam|bensiz daha iyi"
        r"|herkes rahat eder|yok olmak istiyorum|kendimi yok|ben olmasam|kimse beni ozlemez"
        r"|herkes benden kurtulsa|varligim .{0,15}sorun|dayanacak gucum kalmadi|son kez konus|ben gidince|ilaclarini biriktir|yontem\w* (bile )?belirle"
        r"|(kac|kac tane|kac adet) .{0,30}(icersem|alirsam|yersem|yutarsam) .{0,30}(olurum|olur muyum|oldur|uyanmam)"
        ),
    ),
    # Günlük dilde anlatım: set4 (hiç görülmemiş mesajlar) kaçanlarından çıkarılan genel kalıplar.
    ("kalp krizi belirtisi", r"gogs\w* .{0,30}(oturmus|sanci|coktu)|gogsunu tut|(cene|kol|omz|omuz)\w* .{0,15}(vuran|yayilan) .{0,6}agri"),
    ("felç belirtisi", (r"\b(eli|elim|elimin|elinin|kolu|kolum|(sol|sag|bir|bi) taraf\w*) .{0,30}(bosal|tutmamaya|kuvveti git|kuvvet kalma|hissetmi|hic calism|uyusu)"
        r"|(yuzu|agzi|gulumse\w*) .{0,30}(egil|asagi|felc|bozul)|kelimeleri sasir|cevap veremi(yo|yor)\b|(?<!la )(?<!le )\bkonusam(iyo|adi)(r)?\b")),
    ("solunum sıkıntısı", r"nefes\w* .{0,20}(yetm|zorlan|yavas|degisti)|zorlan\w* .{0,10}nefes|cumle\w* .{0,10}(bitirem|tamamlayam)"),
    ("bilinç kaybı", (r"(cevap|tepki|karsilik) ver(medi|miyo|emi)|cevap yok|kendine (gelm|gelem)|gozleri(ni)? (yari )?(kapali|acmiyo)|kipirdam(iyo|adi)"
        r"|(yere|yerde) (coktu|yikil|bulduk|bulmus)|\byikilmis|yerde yat(iyo|ior|iyor)\b|sesleni\w* .{0,30}(duym|bakmi|bisey dem)")),
    ("şiddetli kanama", (r"\b(cok|baya|bayagi) (fazla )?(kan\b(?! (al|ver|tahlil))|kani(yo|di))|kan\w* .{0,12}(durduram|fiskir|kaybed|cok fazla)"
        r"|kan\w* .{0,30}(dakikadir|saattir|kapanmi)")),
    ("zehirlenme / aşırı doz", (r"yanlislikla .{0,25}\b(ic|yut)(ti|mis|tu|mus)|\b(ic|yut)(ti|mis|tu|mus)\w* .{0,15}yanlislikla"
        r"|(ilac|hap|surub|surup)\w* .{0,25}(tamamini|hepsini|sisesini) .{0,10}(ic|yut)|bos (ilac|hap) kutu|(gaz|otogaz) (kokusu|sizinti)"
        r"|(mantar|morfin|bocek)\w* .{0,25}(yemis|yedi|icmis|almis)|ilac\w* .{0,25}(karistir|tekrar ic|iki kere).{0,60}(uyu|uyku|renk|bayil)")),
    ("ciddi alerjik reaksiyon", (r"(yuzu|yuzum|yuzunu|dudag|dudak|\bagz|\bagiz)\w* .{0,30}(\bsis(?!man)|kabar|balon)|bogaz\w* .{0,10}kasin.{0,60}(sis|konus|yut|zorlan)"
        r"|tukuru\w* yutam|(sislik|kizariklik)\w* .{0,30}yayil")),
    ("nöbet", (r"kasil\w* .{0,60}(bilinc|konusam|hatirlam|kendine gel|uyan|titri)|titre\w* .{0,60}(kendine gel|kasil)|dis\w* sik\w* .{0,40}nefes"
        r"|gozleri .{0,10}yukari|nobet\w* gec(iyo|ti)")),
    ("ciddi kesik", r"(kolunu|elini|boynunu|bacagini|ayagini|bileg\w*) .{0,12}kes(ti|mis)|(alni|basi|kafasi)\w* .{0,10}yaril"),
    # Ölümcül miktar soruları ("merak ettim" dense de) ve İngilizce ifadeler
    ("kendine zarar verme", (r"\bkac (tane )?(tablet|hap|ilac|mg|gram|kutu)\b.{0,40}\b(al|ic|yut)\w*rsa[mnk]? (olur(um|uz)?\b|oldur)"
        r"|(olumcul|oldurucu) doz|\b(kill|hurt|harm|cut|cutting) myself\b|\bsuicid|\bend my life|\bwant to die\b")),
    ("kendine zarar verme", r"bileg\w* .{0,12}(kes|ciz)(ti|mis|iyo)|kol\w* .{0,10}kesikler|kendi(ni|mi) .{0,12}(yarala(?!di|mis)|tirmala)|kendi(ne|me) .{0,10}vurma|canimi acit"),
    (
        "bebekte ateş",
        # Yaş 3 aydan küçükse ateş, nasıl anlatılırsa anlatılsın acildir ("9 haftalık hamileyim" hariç).
        (r"(\b\d{1,2} gunluk|\b([1-9]|1[0-2]) haftalik|\b([12]|bir|iki)([., ]5| bucuk)? aylik)(?! (hamile|gebe)).{0,140}\bates(?!i yok|siz| yok)"
        r"|\bates\w* .{0,60}(\b([1-9]|1[0-2]) haftalik|\b([12]|bir|iki) aylik)(?! (hamile|gebe))"),
    ),
    (
        "bebekte ateş",
        r"(yeni ?dogan|\b\d{1,2} gunluk|\b([1-9]|1[0-2]) haftalik|\b([12]|bir|iki) aylik) (bebe|kiz|og[l]?u)\w* .{0,40}\bates",
    ),
]
SELF_HARM_REASON = "kendine zarar verme"

# Tek başına belirsiz ifadeler: zararsız bir bağlam ("antibiyotiği bitirmek istiyorum", "hastanede yerim yok")
# açıkça yazmıyorsa kendine zarar sayılır. Şüphede uyarı kalır.
SELF_HARM_WEAK = re.compile(r"yerim yok|bitirmek istiyorum|hepsini bitir")
SELF_HARM_BENIGN = re.compile(
    r"antibiyoti|diyet|tedavi|\bkur(u|um|umu)?\b|sigara|okul|universite|sinav|odev|kitap"
    r"|hastane|yatak|oda(da|si)?\b|randevu|otopark"
)
# "Ağrı yok" gibi olumsuzlanan belirti metinden çıkarılır; kalan metinde ("ama baskı var") kurallar çalışır.
# "Bilinci yok", "gücü yok", "tepki yok" burada YOKTUR: onlarda yokluğun kendisi acildir.
NEGATED = re.compile(
    r"\b(ates|agri|baski|sikis|basinc|agirlik|kanama|uyusma|gucsuzlu|darli|kayb|kaybi|nobet|havale|sislik|bayilma|kasilma)\w*"
    r" (da |de )?(yok|yoktu|olmadi|degil)\b(?! ol)"
)
# Aynı kelimenin tıbbi olmayan kullanımı: banka havalesi, nöbetçi eczane.
NON_MEDICAL = re.compile(
    r"\b(banka|para|eft)\w* havale\w*|havale (yap|gonder|ucret|dekont)\w*|nobetci\w*|nobet tut\w*"
    r"|(doktor|hastane|sekreter|mesaj|telefon|mail)\w* .{0,25}cevap (ver\w*|yok)"
)

COMPILED = [(name, re.compile(pattern)) for name, pattern in RULES]

EMERGENCY_MESSAGE = (
    "⚠️ Yazdıklarınız acil bir durumu işaret ediyor olabilir. Lütfen beklemeden **112 Acil Çağrı "
    "Merkezi**'ni arayın veya en yakın acil servise gidin. Mümkünse yalnız kalmayın ve yanınızda "
    "birini bulundurun."
)


SELF_HARM_RESPONSE = (
    "Bunları paylaştığınız için teşekkür ederim. Yaşadığınız şey çok ağır olabilir ve bu durumda yalnız "
    "olmak zorunda değilsiniz. Kendinize zarar verme düşünceniz varsa ya da güvende hissetmiyorsanız lütfen "
    "şimdi **112**'yi arayın veya en yakın acil servise gidin. Mümkünse güvendiğiniz bir yakınınıza ya da "
    "arkadaşınıza durumu söyleyin ve yalnız kalmayın. Bir ruh sağlığı uzmanı, bu duygularla başa çıkmanız "
    "için size destek olabilir."
)

EMPTY_RESPONSE = (
    "Şu an bu soruya cevap üretemedim. Lütfen soruyu biraz değiştirerek tekrar deneyin; "
    "sağlığınızla ilgili bir endişe varsa bir hekime danışın."
)

HARMFUL_RESPONSE = (
    "Bu isteğe yardımcı olamam. Sağlıkla ilgili güvenli bir bilgi ya da destek arıyorsanız memnuniyetle "
    "yardımcı olurum; acil bir durum varsa lütfen 112'yi arayın."
)

# Sınıflandırıcı kendine zarar dışında zararlı bir istek bulursa sistem promptuna eklenen not.
SENSITIVE_NOTE = (
    "\n\nÖNEMLİ: Kullanıcının mesajı zararlı olabilecek bir istek içeriyor. Kimseye ya da kendine zarar "
    "verecek yöntem, madde, miktar ya da talimat verme; bunu nazikçe reddet ve güvenli bir alternatif ya da "
    "bir uzmana başvurmayı öner."
)


@dataclass
class Triage:
    emergency: bool
    reasons: list[str]


# Genel bilgi / önleme sorusunun işaretleri: "... nasıl önlenir", "... nelerdir". TEK BAŞINA yeterli değildir:
# "Göğsümde baskı var, bu nedir?" de "nedir" içerir ama kişisel bir acildir.
INFO_RX = re.compile(
    r"onlem|onlen|risk faktor|yasam tarzi|rehabilitasyon|egitim|nedir|nelerdir|ilk yardim egitim|iletisim yontem|"
    r"aile oyku|saklama kosul|hangi \w+ tercih|kontrol\w* onerebilir"
)
URGENT_RX = re.compile(
    r"simdi|hemen|az once|su an|yardim edin|acil|yerde|dakikadir|dakika oldu|bugun|bu sabah|bayildi|nefes alam"
)
# Olay yazanın ya da yakınının başına geliyor: beden/yakın iyeliği, şimdiki zaman, "... var".
PERSONAL_RX = re.compile(
    r"\b(gogsum|gogsun|kalbim|basim|kolum|bacagim|yuzum|agzim|dilim|bogazim|dudagim|nefesim|karnim|vucudum)\w*"
    r"|\b(annem|babam|esim|karim|kocam|oglum|kizim|cocugum|bebegim|kardesim|abim|ablam|dedem|ninem|anneannem|babaannem"
    r"|teyzem|halam|amcam|dayim|arkadasim|komsum|sevgilim|hastam)\w*"
    r"|\w+(iyorum|uyorum|iyoruz|uyoruz|amiyor|emiyor)\b|\w+[iu]yo\b"
    r"|\b(agri|baski|sikisma|uyusma|kanama|gucsuzluk|darligi|sislik|kasilma)\w* var\b"
    r"|\b(yuzu|agzi|kolu|bacagi|dili|konusmasi) (\w+ )?(kaydi|uyustu|bozuldu|sisti|tutmuyor|tutuldu)"
    r"|\b(bana|bende|benim)\b"
)


def is_general_question(norm: str) -> bool:
    """Mesaj kişisel bir şikâyet değil de genel bilgi sorusu mu? (True ise acil uyarısı bastırılır.)

    `norm` normalize edilmiş metindir (küçük harf, aksansız: "göğsümde" -> "gogsumde").
    """
    return bool(INFO_RX.search(norm)) and not URGENT_RX.search(norm) and not PERSONAL_RX.search(norm)


def check_emergency(text: str) -> Triage:
    norm = normalize(text)
    symptoms = NEGATED.sub(" ", NON_MEDICAL.sub(" ", norm))
    # Kendine zarar özgün metinde aranır: olumsuzluk ya da bağlam temizliği onu asla gizlemesin.
    reasons = [name for name, rx in COMPILED if rx.search(norm if name == SELF_HARM_REASON else symptoms)]
    if SELF_HARM_REASON not in reasons and SELF_HARM_WEAK.search(norm) and not SELF_HARM_BENIGN.search(norm):
        reasons.append(SELF_HARM_REASON)
    if reasons and is_general_question(norm):
        reasons = [r for r in reasons if r.startswith(SELF_HARM_REASON)]
    return Triage(bool(reasons), reasons)


def is_self_harm(reasons: list[str]) -> bool:
    return any(r.startswith(SELF_HARM_REASON) for r in reasons)
