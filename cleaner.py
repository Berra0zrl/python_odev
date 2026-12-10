"""2. Modül — Veri temizleme, normalizasyon ve birleştirme.

Görevler
--------
1. **Normalizasyon:** Farklı kaynaklardan gelen çalışma alanı etiketlerini tek
   bir standart forma indirger. Örn. ``"ML"``, ``"machine learning"``,
   ``"Makine Öğrenmesi"`` -> ``"Machine Learning"``.
2. **Unvan standartlaştırma:** ``"Doç.Dr."`` -> ``"Doç. Dr."``,
   ``"yardımcı doçent"`` -> ``"Dr. Öğr. Üyesi"``.
3. **Ad / birim temizliği:** unvan ve rol kalıntılarını ayıklar, boşluk ve
   tire biçimini düzeltir.
4. **Tekilleştirme + birleştirme:** Aynı akademisyenin OpenAlex ve üniversite
   sayfasından gelen kayıtları tek kayda indirilir; çalışma alanları
   birleştirilir (``set`` mantığı), boş unvan dolu olanla değiştirilir.

Tasarım notu
------------
Bu modül ağ kodu içermez; yalnızca `text_utils` ve `config` kullanır.
Böylece 2. modül, 1. modül çalışmadan da test edilebilir (bkz.
`tests/test_cleaner.py`).

Örnek::

    from cleaner import temizle

    temiz_kayitlar, rapor = temizle(ham_kayitlar)
    print(rapor.ozet())
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from text_utils import (
    ROL_RE,
    alan_listesi_temizle,
    baslik_bicimi,
    build_record,
    duzenle_unvan,
    temizle_metin,
    unvani_ayir,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Normalizasyon sözlüğü: kanonik alan -> yazım varyantları
# ---------------------------------------------------------------------------
#: Anahtar: veri setinde görünecek standart (İngilizce) alan adı.
#: Değer: aynı alanın Türkçe/İngilizce/kısaltma varyantları.
_ALAN_VARYANTLARI: dict[str, tuple[str, ...]] = {
    "Machine Learning": (
        "machine learning",
        "ml",
        "makine öğrenmesi",
        "makine ogrenmesi",
        "makina öğrenmesi",
        "makine öğrenimi",
        "istatistiksel öğrenme",
        "statistical learning",
    ),
    "Deep Learning": (
        "deep learning",
        "derin öğrenme",
        "derin ogrenme",
        "dl",
        "neural networks",
        "neural network",
        "sinir ağları",
        "yapay sinir ağları",
        "convolutional neural network",
        "cnn",
    ),
    "Artificial Intelligence": (
        "artificial intelligence",
        "ai",
        "yapay zeka",
        "yapay zekâ",
        "yapay zeka teknikleri",
    ),
    "Computer Vision": (
        "computer vision",
        "bilgisayarlı görü",
        "bilgisayar görüsü",
        "bilgisayarla görme",
        "görüntü tanıma",
        "image recognition",
        "object detection",
        "nesne tespiti",
        "image segmentation",
        "görüntü bölütleme",
        "visual computing",
    ),
    "Image Processing": (
        "image processing",
        "görüntü işleme",
        "goruntu isleme",
        "sayısal görüntü işleme",
        "digital image processing",
        "image enhancement",
        "video coding",
        "image compression",
        "görüntü sıkıştırma",
    ),
    "Natural Language Processing": (
        "natural language processing",
        "nlp",
        "doğal dil işleme",
        "dil işleme",
        "metin madenciliği",
        "text mining",
        "text classification",
        "sentiment analysis",
        "duygu analizi",
        "machine translation",
        "makine çevirisi",
        "computational linguistics",
        "hesaplamalı dilbilim",
        "language models",
        "dil modelleri",
    ),
    "Data Mining": (
        "data mining",
        "veri madenciliği",
        "veri madenciligi",
        "knowledge discovery",
        "bilgi keşfi",
        "pattern mining",
        "clustering",
        "kümeleme",
        "association rules",
    ),
    "Data Science": (
        "data science",
        "veri bilimi",
        "data analytics",
        "veri analitiği",
        "veri analizi",
        "data analysis",
    ),
    "Big Data": (
        "big data",
        "büyük veri",
        "buyuk veri",
        "large scale data",
    ),
    "Database Systems": (
        "database",
        "databases",
        "veritabanı",
        "veri tabanı",
        "veritabanı sistemleri",
        "dbms",
        "query processing",
        "sorgu işleme",
        "data management",
        "veri yönetimi",
    ),
    "Computer Networks": (
        "computer networks",
        "computer networking",
        "bilgisayar ağları",
        "ağ teknolojileri",
        "networking",
        "network protocols",
        "ağ protokolleri",
        "network performance",
    ),
    "Wireless Networks": (
        "wireless networks",
        "kablosuz ağlar",
        "wireless communication",
        "kablosuz iletişim",
        "mobile networks",
        "mobil ağlar",
        "cellular networks",
        "5g",
        "wifi",
    ),
    "Cybersecurity": (
        "cybersecurity",
        "cyber security",
        "siber güvenlik",
        "bilgisayar güvenliği",
        "network security",
        "ağ güvenliği",
        "intrusion detection",
        "saldırı tespiti",
        "malware",
        "zararlı yazılım",
        "privacy",
        "mahremiyet",
        "security",
        "güvenlik",
    ),
    "Cryptography": (
        "cryptography",
        "kriptografi",
        "kriptoloji",
        "encryption",
        "şifreleme",
        "crypto",
    ),
    "Information Security": (
        "information security",
        "bilgi güvenliği",
        "veri güvenliği",
        "data security",
    ),
    "Software Engineering": (
        "software engineering",
        "yazılım mühendisliği",
        "software development",
        "yazılım geliştirme",
        "software architecture",
        "yazılım mimarisi",
        "program analysis",
        "program analizi",
        "code refactoring",
        "yazılım kalitesi",
        "software quality",
    ),
    "Software Testing": (
        "software testing",
        "yazılım testi",
        "yazılım test",
        "test automation",
        "test otomasyonu",
        "mutation testing",
    ),
    "Distributed Systems": (
        "distributed systems",
        "dağıtık sistemler",
        "dağıtım sistemleri",
        "distributed computing",
        "dağıtık hesaplama",
    ),
    "Cloud Computing": (
        "cloud computing",
        "bulut bilişim",
        "bulut bilişimi",
        "cloud",
        "serverless",
        "virtualization",
        "sanal makineler",
    ),
    "Operating Systems": (
        "operating systems",
        "işletim sistemleri",
        "isletim sistemleri",
        "operating system",
        "os",
    ),
    "Embedded Systems": (
        "embedded systems",
        "gömülü sistemler",
        "gömülü sistem",
        "embedded system",
        "microcontroller",
        "mikrodenetleyici",
        "fpga",
    ),
    "Internet of Things": (
        "internet of things",
        "iot",
        "nesnelerin interneti",
        "sensor networks",
        "sensör ağları",
    ),
    "Robotics": (
        "robotics",
        "robotik",
        "robot",
        "robots",
        "autonomous vehicles",
        "otonom araçlar",
    ),
    "Reinforcement Learning": (
        "reinforcement learning",
        "pekiştirmeli öğrenme",
        "pekiştirmeli ogrenme",
        "rl",
    ),
    "Human-Computer Interaction": (
        "human-computer interaction",
        "hci",
        "insan-bilgisayar etkileşimi",
        "insan bilgisayar etkileşimi",
        "usability",
        "kullanılabilirlik",
        "user interface",
        "kullanıcı arayüzü",
        "user experience",
        "kullanıcı deneyimi",
        "gaze tracking",
    ),
    "Bioinformatics": (
        "bioinformatics",
        "biyoinformatik",
        "computational biology",
        "hesaplamalı biyoloji",
        "genomics",
        "genomik",
        "protein structure",
        "biyomedikal",
        "biomedical",
    ),
    "Computer Graphics": (
        "computer graphics",
        "bilgisayar grafikleri",
        "graphics",
        "rendering",
        "3d modeling",
        "animation",
        "animasyon",
    ),
    "Speech Processing": (
        "speech processing",
        "konuşma işleme",
        "speech recognition",
        "konuşma tanıma",
        "audio processing",
        "ses işleme",
        "speaker recognition",
    ),
    "Information Retrieval": (
        "information retrieval",
        "bilgi erişimi",
        "bilgi erişim",
        "search engines",
        "arama motorları",
        "web search",
        "retrieval",
    ),
    "Recommender Systems": (
        "recommender systems",
        "recommendation systems",
        "öneri sistemleri",
        "recommendation",
    ),
    "Mobile Computing": (
        "mobile computing",
        "mobil bilişim",
        "mobile applications",
        "mobil uygulamalar",
        "android",
        "ios",
    ),
    "Parallel Computing": (
        "parallel computing",
        "paralel hesaplama",
        "parallel programming",
        "paralel programlama",
        "multithreading",
    ),
    "High Performance Computing": (
        "high performance computing",
        "hpc",
        "yüksek başarımlı hesaplama",
        "supercomputing",
        "süper hesaplama",
    ),
    "Theory of Computation": (
        "theory of computation",
        "hesaplama kuramı",
        "algorithms",
        "algoritmalar",
        "algorithm design",
        "algoritma tasarımı",
        "complexity theory",
        "karmaşıklık teorisi",
        "data structures",
        "veri yapıları",
    ),
    "Formal Methods": (
        "formal methods",
        "biçimsel yöntemler",
        "formal verification",
        "biçimsel doğrulama",
        "model checking",
        "model denetimi",
    ),
    "Compilers": (
        "compilers",
        "derleyiciler",
        "compiler design",
        "derleyici tasarımı",
        "programming languages",
        "programlama dilleri",
    ),
    "Web Technologies": (
        "web technologies",
        "web teknolojileri",
        "web development",
        "web programlama",
        "web applications",
        "web uygulamaları",
        "frontend",
        "backend",
    ),
    "Health Informatics": (
        "health informatics",
        "sağlık bilişimi",
        "medical informatics",
        "tıbbi bilişim",
        "e-health",
        "clinical decision support",
    ),
    "Educational Technology": (
        "educational technology",
        "eğitim teknolojileri",
        "e-learning",
        "uzaktan eğitim",
        "learning analytics",
        "öğrenme analitiği",
    ),
    "Optimization": (
        "optimization",
        "optimizasyon",
        "eniyileme",
        "metaheuristics",
        "metaheuristik",
        "genetic algorithms",
        "genetik algoritmalar",
        "evolutionary computation",
        "evrimsel hesaplama",
        "swarm intelligence",
        "sürü zekası",
    ),
    "Signal Processing": (
        "signal processing",
        "sinyal işleme",
        "sayısal sinyal işleme",
        "digital signal processing",
        "dsp",
    ),
    "Pattern Recognition": (
        "pattern recognition",
        "örüntü tanıma",
        "desen tanıma",
    ),
    "Fuzzy Logic": (
        "fuzzy logic",
        "bulanık mantık",
        "bulanik mantik",
        "fuzzy systems",
        "bulanık sistemler",
    ),
    "Blockchain": (
        "blockchain",
        "blokzincir",
        "blok zinciri",
        "smart contracts",
        "akıllı sözleşmeler",
        "cryptocurrency",
        "kripto para",
    ),
    "Quantum Computing": (
        "quantum computing",
        "kuantum bilişim",
        "kuantum hesaplama",
        "quantum algorithms",
    ),
    "Edge Computing": (
        "edge computing",
        "uç bilişim",
        "fog computing",
        "sis bilişim",
    ),
    "Cyber-Physical Systems": (
        "cyber-physical systems",
        "siber-fiziksel sistemler",
        "cyber physical systems",
    ),
    "Modeling and Simulation": (
        "modeling and simulation",
        "modelleme ve benzetim",
        "simulation",
        "benzetim",
        "modelling",
    ),
    "Remote Sensing": (
        "remote sensing",
        "uzaktan algılama",
        "satellite imagery",
        "uydu görüntüleri",
    ),
    "Geographic Information Systems": (
        "geographic information systems",
        "gis",
        "coğrafi bilgi sistemleri",
        "cbs",
    ),
    "Computer Architecture": (
        "computer architecture",
        "bilgisayar mimarisi",
        "microarchitecture",
        "mikromimari",
        "processor design",
    ),
    "Virtual Reality": (
        "virtual reality",
        "vr",
        "sanal gerçeklik",
        "augmented reality",
        "ar",
        "artırılmış gerçeklik",
        "mixed reality",
    ),
    "Game Theory": (
        "game theory",
        "oyun teorisi",
        "gamification",
        "oyunlaştırma",
    ),
    "Information Theory": (
        "information theory",
        "bilgi teorisi",
        "coding theory",
        "kodlama teorisi",
    ),
}

#: Türkçe karakterleri ASCII'ye indirger (sözlük anahtarları için).
_TR_HARF = str.maketrans(
    "çğıöşüâîûÇĞİÖŞÜÂÎÛ",
    "cgiosuaiuCGIOSUAIU",
)


def _sade(metin: str) -> str:
    """Arama anahtarı üretir: küçük harf, ASCII, noktalama yok, tek boşluk."""
    if not metin:
        return ""
    metin = str(metin).translate(_TR_HARF).casefold()
    metin = re.sub(r"[^\w\s]", " ", metin)
    return " ".join(metin.split())


#: Tam eşleşme sözlüğü: sadeleştirilmiş varyant -> kanonik alan adı.
ALAN_ESLEME: dict[str, str] = {}
for _kanonik, _varyantlar in _ALAN_VARYANTLARI.items():
    for _varyant in (_kanonik,) + _varyantlar:
        _anahtar = _sade(_varyant)
        if not _anahtar:
            continue
        if _anahtar in ALAN_ESLEME and ALAN_ESLEME[_anahtar] != _kanonik:
            logger.warning(
                "Sözlükte çakışan varyant: %r (%s / %s)",
                _varyant,
                ALAN_ESLEME[_anahtar],
                _kanonik,
            )
            continue
        ALAN_ESLEME[_anahtar] = _kanonik

#: OpenAlex "topic" adları -> kanonik alan. Anahtar kelime kuralları bu uzun
#: konu adlarının çoğunu yakalayamıyordu (ör. "AI in cancer detection",
#: "Advanced Algebra and Logic"); gerçek veride görülen konular burada tek tek
#: eşlenir. Tam eşleşme sözlüğüne eklendiği için kurallardan önce uygulanır.
_OPENALEX_KONU_ESLEME: dict[str, str] = {
    "Topic Modeling": "Natural Language Processing",
    "AI in cancer detection": "Health Informatics",
    "Teaching and Learning Programming": "Educational Technology",
    "Emotion and Mood Recognition": "Pattern Recognition",
    "Advanced Algebra and Logic": "Theory of Computation",
    "Ethics and Social Impacts of AI": "Artificial Intelligence",
    "Online Learning and Analytics": "Educational Technology",
    "Face and Expression Recognition": "Computer Vision",
    "Cryptography and Residue Arithmetic": "Cryptography",
    "Face recognition and analysis": "Computer Vision",
    "Advanced Data Compression Techniques": "Signal Processing",
    "Text and Document Classification Technologies": "Natural Language Processing",
    "Advanced Graph Theory Research": "Theory of Computation",
    "Innovative Human-Technology Interaction": "Human-Computer Interaction",
    "Handwritten Text Recognition Techniques": "Pattern Recognition",
    "Seismology and Earthquake Studies": "Signal Processing",
    "Advanced Steganography and Watermarking Techniques": "Information Security",
    "3D Shape Modeling and Analysis": "Computer Graphics",
    "Context-Aware Activity Recognition Systems": "Pattern Recognition",
    "Error Correcting Code Techniques": "Information Theory",
    "Intelligent Tutoring Systems and Adaptive Learning": "Educational Technology",
    "Graph Labeling and Dimension Problems": "Theory of Computation",
    "Digital Filter Design and Implementation": "Signal Processing",
    "Multi-Agent Systems and Negotiation": "Artificial Intelligence",
    "Spam and Phishing Detection": "Cybersecurity",
    "Domain Adaptation and Few-Shot Learning": "Machine Learning",
    "Optical measurement and interference techniques": "Signal Processing",
    "Artificial Immune Systems Applications": "Optimization",
    "Interactive and Immersive Displays": "Virtual Reality",
    "Hand Gesture Recognition Systems": "Computer Vision",
    "Image and Video Quality Assessment": "Image Processing",
    "Digital Media Forensic Detection": "Information Security",
    "Sparse and Compressive Sensing Techniques": "Signal Processing",
    "Brain Tumor Detection and Classification": "Health Informatics",
    "Logic, Reasoning, and Knowledge": "Artificial Intelligence",
    "Data Visualization and Analytics": "Data Science",
    "Logic, programming, and type systems": "Formal Methods",
    "Advanced Text Analysis Techniques": "Natural Language Processing",
    "Time Series Analysis and Forecasting": "Data Science",
    "Imbalanced Data Classification Techniques": "Machine Learning",
    "Internet Traffic Analysis and Secure E-voting": "Computer Networks",
    "Automated Road and Building Extraction": "Remote Sensing",
    "Semigroups And Automata Theory": "Theory of Computation",
    "Anomaly Detection Techniques and Applications": "Data Mining",
    "Research Data Management Practices": "Database Systems",
    "Topological and Geometric Data Analysis": "Data Science",
    "Digital Imaging for Blood Diseases": "Health Informatics",
    "Access Control and Trust": "Information Security",
    "Polynomial and algebraic computation": "Theory of Computation",
    "Library Science and Information Systems": "Information Retrieval",
    "RFID technology advancements": "Internet of Things",
    "Multimedia Learning Systems": "Educational Technology",
    "Video Analysis and Summarization": "Computer Vision",
    "Vehicle License Plate Recognition": "Computer Vision",
    "Caching and Content Delivery": "Distributed Systems",
    "Cognitive Science and Mapping": "Artificial Intelligence",
    "Mathematical Control Systems and Analysis": "Modeling and Simulation",
    "Advanced Data Storage Technologies": "Computer Architecture",
    "Law, AI, and Intellectual Property": "Artificial Intelligence",
    "Energy Efficiency in Computing": "Computer Architecture",
    "Data Quality and Management": "Database Systems",
    "Data Stream Mining Techniques": "Data Mining",
    "Computational Geometry and Mesh Generation": "Computer Graphics",
    "Infrared Target Detection Methodologies": "Image Processing",
    "Edcuational Technology Systems": "Educational Technology",
    "ICT in Developing Communities": "Human-Computer Interaction",
    "Blind Source Separation Techniques": "Signal Processing",
    "Cybersecurity and Information Systems": "Cybersecurity",
    "Computational Physics and Python Applications": "Modeling and Simulation",
    "QR Code Applications and Technologies": "Image Processing",
    "Authorship Attribution and Profiling": "Natural Language Processing",
    "COVID-19 Digital Contact Tracing": "Health Informatics",
    "Spreadsheets and End-User Computing": "Software Engineering",
    "Image and Video Stabilization": "Computer Vision",
    "Expert finding and Q&A systems": "Information Retrieval",
}
for _konu, _kanonik in _OPENALEX_KONU_ESLEME.items():
    ALAN_ESLEME[_sade(_konu)] = _kanonik

#: Hiçbir alanı ayırt etmeyen genel OpenAlex konuları: alan sayılmaz, atılır.
#: (Yalnızca bunlardan birine sahip kayıt "çalışma alanı yok" diye elenir.)
_GENEL_KONULAR: frozenset[str] = frozenset(
    _sade(konu)
    for konu in (
        "Computer Science and Engineering",
        "Engineering and Information Technology",
        "Technology and Data Analysis",
        "Advanced Technologies and Applied Computing",
        "Mathematics, Computing, and Information Processing",
        "Advanced Computational Techniques and Applications",
        "History of Computing Technologies",
        "Energy and Environmental Systems",
    )
)

#: Anahtar kelime kurallarında kalıptan sonra gelebilecek İngilizce ekler.
#: Kalıplar kök olarak yazılmıştır ("cryptograph", "topic model"); eskiden
#: yalnızca "s/es" kabul edildiği için "Cryptography", "Topic Modeling" gibi
#: yaygın konular hiçbir kurala uymuyordu.
_KELIME_EKI = r"(?:s|es|y|ies|ing|ings|ed|ic|ics|al)?"

#: Tam eşleşme olmadığında kullanılan anahtar kelime kuralları.
#: SIRA ÖNEMLİDİR: en spesifik kural önce gelir.
_KELIME_KURALLARI: tuple[tuple[str, str], ...] = (
    ("reinforcement learning", "Reinforcement Learning"),
    ("pekistirmeli", "Reinforcement Learning"),
    ("deep learning", "Deep Learning"),
    ("derin ogrenme", "Deep Learning"),
    ("neural network", "Deep Learning"),
    ("sinir agi", "Deep Learning"),
    ("machine learning", "Machine Learning"),
    ("makine ogrenme", "Machine Learning"),
    ("bayesian", "Machine Learning"),
    ("artificial intelligence", "Artificial Intelligence"),
    ("ai based", "Artificial Intelligence"),
    ("yapay zeka", "Artificial Intelligence"),
    ("natural language", "Natural Language Processing"),
    ("language model", "Natural Language Processing"),
    ("dogal dil", "Natural Language Processing"),
    ("text mining", "Natural Language Processing"),
    ("metin madenciligi", "Natural Language Processing"),
    ("sentiment", "Natural Language Processing"),
    ("topic model", "Natural Language Processing"),
    ("konu modelleme", "Natural Language Processing"),
    ("speech", "Speech Processing"),
    ("konusma", "Speech Processing"),
    ("audio", "Speech Processing"),
    ("computer vision", "Computer Vision"),
    ("bilgisayarli gor", "Computer Vision"),
    ("vision", "Computer Vision"),
    ("goruntu tanima", "Computer Vision"),
    ("object detection", "Computer Vision"),
    ("segmentation", "Computer Vision"),
    ("surveillance", "Computer Vision"),
    ("gaze", "Human-Computer Interaction"),
    ("tracking", "Computer Vision"),
    ("visual", "Computer Vision"),
    ("pose", "Computer Vision"),
    ("action recognition", "Computer Vision"),
    ("image processing", "Image Processing"),
    ("goruntu isleme", "Image Processing"),
    ("image enhancement", "Image Processing"),
    ("image compression", "Image Processing"),
    ("image quality", "Image Processing"),
    ("video coding", "Image Processing"),
    ("information retrieval", "Information Retrieval"),
    ("bilgi erisim", "Information Retrieval"),
    ("search engine", "Information Retrieval"),
    ("retrieval", "Information Retrieval"),
    ("recommender", "Recommender Systems"),
    ("oneri sistem", "Recommender Systems"),
    ("cyber", "Cybersecurity"),
    ("siber", "Cybersecurity"),
    ("malware", "Cybersecurity"),
    ("intrusion", "Cybersecurity"),
    ("security", "Cybersecurity"),
    ("guvenlik", "Cybersecurity"),
    ("privacy", "Cybersecurity"),
    ("mahremiyet", "Cybersecurity"),
    ("cryptograph", "Cryptography"),
    ("kripto", "Cryptography"),
    ("encryption", "Cryptography"),
    ("sifreleme", "Cryptography"),
    ("wireless", "Wireless Networks"),
    ("kablosuz", "Wireless Networks"),
    ("cellular", "Wireless Networks"),
    ("network", "Computer Networks"),
    ("ag protokol", "Computer Networks"),
    ("cloud", "Cloud Computing"),
    ("bulut", "Cloud Computing"),
    ("distributed", "Distributed Systems"),
    ("dagitik", "Distributed Systems"),
    ("embedded", "Embedded Systems"),
    ("gomulu", "Embedded Systems"),
    ("fpga", "Embedded Systems"),
    ("microcontroller", "Embedded Systems"),
    ("internet of things", "Internet of Things"),
    ("nesnelerin interneti", "Internet of Things"),
    ("sensor network", "Internet of Things"),
    ("robot", "Robotics"),
    ("robotic", "Robotics"),
    ("slam", "Robotics"),
    ("software", "Software Engineering"),
    ("yazilim", "Software Engineering"),
    ("program analysis", "Software Engineering"),
    ("refactoring", "Software Engineering"),
    ("testing", "Software Testing"),
    ("test otomasyon", "Software Testing"),
    ("database", "Database Systems"),
    ("veritabani", "Database Systems"),
    ("query processing", "Database Systems"),
    ("data mining", "Data Mining"),
    ("veri madenciligi", "Data Mining"),
    ("clustering", "Data Mining"),
    ("kumeleme", "Data Mining"),
    ("big data", "Big Data"),
    ("buyuk veri", "Big Data"),
    ("data science", "Data Science"),
    ("veri bilimi", "Data Science"),
    ("data analytic", "Data Science"),
    ("bioinformatic", "Bioinformatics"),
    ("biyoinformatik", "Bioinformatics"),
    ("genomic", "Bioinformatics"),
    ("genomik", "Bioinformatics"),
    ("protein", "Bioinformatics"),
    ("biomedical", "Bioinformatics"),
    ("biyomedikal", "Bioinformatics"),
    ("graphics", "Computer Graphics"),
    ("rendering", "Computer Graphics"),
    ("animation", "Computer Graphics"),
    ("human-computer", "Human-Computer Interaction"),
    ("human computer", "Human-Computer Interaction"),
    ("usability", "Human-Computer Interaction"),
    ("kullanilabilirlik", "Human-Computer Interaction"),
    ("user interface", "Human-Computer Interaction"),
    ("kullanici arayuzu", "Human-Computer Interaction"),
    ("user experience", "Human-Computer Interaction"),
    ("gaze", "Human-Computer Interaction"),
    ("optimization", "Optimization"),
    ("optimizasyon", "Optimization"),
    ("genetic algorithm", "Optimization"),
    ("genetik algoritma", "Optimization"),
    ("heuristic", "Optimization"),
    ("swarm", "Optimization"),
    ("signal", "Signal Processing"),
    ("sinyal", "Signal Processing"),
    ("filtering", "Signal Processing"),
    ("direction of arrival", "Signal Processing"),
    ("pattern recognition", "Pattern Recognition"),
    ("oruntu tanima", "Pattern Recognition"),
    ("fuzzy", "Fuzzy Logic"),
    ("bulanik", "Fuzzy Logic"),
    ("blockchain", "Blockchain"),
    ("blok zincir", "Blockchain"),
    ("smart contract", "Blockchain"),
    ("quantum", "Quantum Computing"),
    ("kuantum", "Quantum Computing"),
    ("edge computing", "Edge Computing"),
    ("fog computing", "Edge Computing"),
    ("cyber-physical", "Cyber-Physical Systems"),
    ("remote sensing", "Remote Sensing"),
    ("uzaktan algilama", "Remote Sensing"),
    ("satellite", "Remote Sensing"),
    ("geographic", "Geographic Information Systems"),
    ("cografi", "Geographic Information Systems"),
    ("simulation", "Modeling and Simulation"),
    ("benzetim", "Modeling and Simulation"),
    ("petri", "Modeling and Simulation"),
    ("virtual reality", "Virtual Reality"),
    ("sanal gerceklik", "Virtual Reality"),
    ("augmented reality", "Virtual Reality"),
    ("artirilmis gerceklik", "Virtual Reality"),
    ("education", "Educational Technology"),
    ("educational", "Educational Technology"),
    ("egitim", "Educational Technology"),
    ("learning analytics", "Educational Technology"),
    ("health", "Health Informatics"),
    ("medical", "Health Informatics"),
    ("saglik", "Health Informatics"),
    ("tibbi", "Health Informatics"),
    ("algorithm", "Theory of Computation"),
    ("algoritma", "Theory of Computation"),
    ("complexity", "Theory of Computation"),
    ("data structure", "Theory of Computation"),
    ("veri yapi", "Theory of Computation"),
    ("compiler", "Compilers"),
    ("derleyici", "Compilers"),
    ("programming language", "Compilers"),
    ("programlama dili", "Compilers"),
    ("operating system", "Operating Systems"),
    ("isletim sistemi", "Operating Systems"),
    ("real time system", "Operating Systems"),
    ("architecture", "Computer Architecture"),
    ("mimari", "Computer Architecture"),
    ("web", "Web Technologies"),
    ("mobile", "Mobile Computing"),
    ("mobil", "Mobile Computing"),
    ("parallel", "Parallel Computing"),
    ("paralel", "Parallel Computing"),
    ("high performance", "High Performance Computing"),
    ("formal", "Formal Methods"),
    ("bicimsel", "Formal Methods"),
    ("game theory", "Game Theory"),
)

#: Unvan sıralaması (birleştirmede daha yüksek olan tercih edilir).
UNVAN_SIRASI: dict[str, int] = {
    "Prof. Dr.": 5,
    "Doç. Dr.": 4,
    "Dr. Öğr. Üyesi": 3,
    "Dr.": 2,
    "Öğr. Gör.": 1,
    "Arş. Gör.": 0,
    "": -1,
}


# ---------------------------------------------------------------------------
# Rapor
# ---------------------------------------------------------------------------
@dataclass
class TemizlikRaporu:
    """Temizleme adımının sayısal özeti ve atlanan kayıt gerekçeleri."""

    girdi: int = 0
    gecersiz: int = 0
    birlestirilen: int = 0
    ad_duzeltilen: int = 0
    unvan_eslesen: int = 0
    cikti: int = 0
    alan_cesidi: int = 0
    hatalar: list[str] = field(default_factory=list)

    def ozet(self) -> str:
        """Konsola basılabilecek Türkçe özet metni."""
        satirlar = [
            "=== TEMİZLEME RAPORU ===",
            f"Girdi kayıt      : {self.girdi}",
            f"Geçersiz (atlandı): {self.gecersiz}",
            f"Birleştirilen    : {self.birlestirilen}",
            f"Yazımı birleşen ad: {self.ad_duzeltilen}",
            f"Unvanı işlenen   : {self.unvan_eslesen}",
            f"Çıktı kayıt      : {self.cikti}",
            f"Farklı alan      : {self.alan_cesidi}",
        ]
        if self.hatalar:
            satirlar.append("Atlanan kayıtlar:")
            satirlar.extend(f"  - {hata}" for hata in self.hatalar[:20])
            if len(self.hatalar) > 20:
                satirlar.append(f"  ... ve {len(self.hatalar) - 20} hata daha")
        return "\n".join(satirlar)


# ---------------------------------------------------------------------------
# Alan normalizasyonu
# ---------------------------------------------------------------------------
def alan_normalize(alan: Any) -> str:
    """Tek bir çalışma alanını standart forma indirger.

    Sırasıyla: tam eşleşme sözlüğü -> anahtar kelime kuralları -> temiz
    metin (bilinmeyen alanlar kaybolmaz, olduğu gibi korunur).

    Örnek::

        alan_normalize("ML")                -> "Machine Learning"
        alan_normalize("Makine Öğrenmesi")  -> "Machine Learning"
        alan_normalize("yapay zeka")        -> "Artificial Intelligence"
    """
    metin = temizle_metin(alan)
    if not metin:
        return ""

    sade = _sade(metin)
    if not sade or sade in _GENEL_KONULAR:
        return ""

    kanonik = ALAN_ESLEME.get(sade)
    if kanonik:
        return kanonik

    for kalip, hedef in _KELIME_KURALLARI:
        # Ek toleransı: "neural network" -> "neural networks",
        # "cryptograph" -> "cryptography", "topic model" -> "topic modeling"
        desen = rf"(?<!\w){re.escape(kalip)}{_KELIME_EKI}(?!\w)"
        if re.search(desen, sade):
            return hedef

    return baslik_bicimi(metin)


def alanlari_normalize(alanlar: Any) -> list[str]:
    """Alan listesini normalize eder, tekilleştirir ve sırayı korur."""
    sonuc: list[str] = []
    gorulen: set[str] = set()
    for ham in alan_listesi_temizle(alanlar):
        kanonik = alan_normalize(ham)
        if not kanonik:
            continue
        anahtar = kanonik.casefold()
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(kanonik)
    return sonuc


# ---------------------------------------------------------------------------
# Unvan / ad / birim normalizasyonu
# ---------------------------------------------------------------------------
def unvan_normalize(unvan: Any) -> str:
    """Akademik unvanı standart biçime indirger.

    Örnek::

        unvan_normalize("Doç.Dr.")          -> "Doç. Dr."
        unvan_normalize("yardımcı doçent")  -> "Dr. Öğr. Üyesi"
        unvan_normalize("Dr. Öğretim Üyesi")-> "Dr. Öğr. Üyesi"
    """
    metin = duzenle_unvan(unvan)
    if not metin:
        return ""
    sade = _sade(metin)

    # İngilizce unvanlar (ör. ODTÜ): "prof" kontrolünden ÖNCE eşlenmelidir.
    if re.search(r"(?<!\w)assoc(?:iate)?(?!\w)", sade):
        return "Doç. Dr."
    if re.search(r"(?<!\w)ass?t(?:\s|$)|(?<!\w)assistant(?!\w)", sade) and "prof" in sade:
        return "Dr. Öğr. Üyesi"
    if "prof" in sade:
        return "Prof. Dr."
    if "yardimci docent" in sade or "ogretim uyesi" in sade or "dr ogr uyesi" in sade:
        return "Dr. Öğr. Üyesi"
    if "docent" in sade or re.search(r"(?<!\w)doc(?!\w)", sade):
        return "Doç. Dr."
    if "ars gor" in sade or "arastirma gorevlisi" in sade:
        return "Arş. Gör."
    if "ogr gor" in sade or "ogretim gorevlisi" in sade:
        return "Öğr. Gör."
    if re.search(r"(?<!\w)dr(?!\w)", sade):
        return "Dr."

    return metin


def ad_normalize(ad: Any) -> str:
    """Ad soyad metnini temizler: unvan, rol ve parantez kalıntılarını atar."""
    metin = temizle_metin(ad)
    if not metin:
        return ""

    # Baştaki unvan ("Prof. Dr. Ayşe Demir") ayrılır
    unvan, kalan = unvani_ayir(metin)
    if unvan and kalan:
        metin = kalan

    metin = re.sub(r"\s*\([^)]*\)", "", metin)  # parantez içi açıklamalar
    metin = metin.split("(")[0]

    rol = ROL_RE.search(metin)
    if rol:
        metin = metin[: rol.start()]

    metin = temizle_metin(_karakterleri_duzelt(metin))
    if metin.isupper():  # TAMAMI BÜYÜK yazılmış adları düzelt
        metin = baslik_bicimi(metin)
    metin = " ".join(_kelimeyi_duzelt(kelime) for kelime in metin.split())
    metin = metin.strip(" -–—|,;:.")
    # Tek kelimelik "ad" bir kişiyi tanımlamaz; OpenAlex'te bunlar bozuk
    # kayıtlardır (ör. HTML varlığından kalan "Ouml"). Kayıt elenir.
    if len(metin.split()) < 2:
        return ""
    return metin


#: OpenAlex adlarında görülen, Latin harfine benzeyen yabancı karakterler.
_KARAKTER_ESLEME = str.maketrans(
    {
        "і": "i",  # Kiril і
        "І": "I",
        "ι": "ı",  # Yunanca iota
        "ί": "i",
        "ḡ": "ğ",
        "ǧ": "ğ",
        "ĝ": "ğ",
        "ċ": "c",
        "î": "i",
        "Í": "İ",
        "í": "i",
        "‐": "-",  # U+2010 tire
        "‑": "-",
    }
)


def _karakterleri_duzelt(metin: str) -> str:
    """Bozuk Unicode karakterleri düzeltir: "Emіn" (Kiril і) -> "Emin".

    "g" + birleşik tilde "ğ" olarak, diğer başıboş birleşik işaretler
    (U+0307 üst nokta, U+0303 tilde) silinerek düzeltilir.
    """
    metin = unicodedata.normalize("NFC", metin)
    metin = metin.replace("g̃", "ğ").replace("G̃", "Ğ")
    metin = metin.translate(_KARAKTER_ESLEME)
    metin = metin.replace("̇", "").replace("̃", "")
    return unicodedata.normalize("NFC", metin)


#: Birleşik soyadlarda öne gelen ve ünlü uyumunu bozan kökler
#: ("Eryılmaz" = Er + yılmaz, "Özışık" = Öz + ışık). Uyum kontrolü bu kökten
#: sonraki kısma uygulanır.
_ON_KOKLER = ("Sert", "Demir", "Türk", "Yeşil", "Gül", "Gün", "Dik", "Cin", "Çin", "Erk", "Er", "Öz")
_ON_UNLULER = set("eiöüEÖÜ")  # "İ" bilerek yok: "Işıl"/"İşıl" belirsiz
_UNLULER = set("aeıioöuüAEIİOÖUÜ")


def _kelimeyi_duzelt(kelime: str) -> str:
    """Tek bir ad kelimesinin büyük harf ve ı/i hatalarını düzeltir.

    * "AKGÜN" -> "Akgün" (yalnızca soyadı büyük yazılmış adlar)
    * "Değırmencı" -> "Değirmenci": OpenAlex bazı adları büyük harften
      yanlış küçültmüş (I -> ı). Türkçede "e, i, ö, ü"den hemen sonraki hecede
      "ı" gelmez (ünlü uyumu); böyle bir "ı" "i"ye çevrilir.
    """
    if "-" in kelime:
        return "-".join(_kelimeyi_duzelt(parca) for parca in kelime.split("-"))
    if len(kelime) > 1 and kelime.isupper() and "." not in kelime:
        kelime = kelime[0] + kelime[1:].replace("I", "ı").replace("İ", "i").lower()
    if "ı" not in kelime:
        return kelime

    on = next((k for k in _ON_KOKLER if kelime.startswith(k) and len(kelime) > len(k) + 2), "")
    harfler = list(kelime[len(on):])
    for i, harf in enumerate(harfler):
        if harf != "ı":
            continue
        onceki = next((h for h in reversed(harfler[:i]) if h in _UNLULER), "")
        if onceki in _ON_UNLULER:
            harfler[i] = "i"
    return on + "".join(harfler)


def _ad_yazimlarini_birlestir(kayitlar: list[dict[str, Any]]) -> int:
    """Veri setinde ı/i farkıyla yazılmış aynı kelimeyi çoğunluk yazımına çevirir.

    Örn. veri setinde 40 kez "Şahin", 3 kez "Şahın" geçiyorsa "Şahın" ->
    "Şahin". Yalnızca ı/i farkı olan yazımlar karşılaştırılır; eşitlikte
    kelimeye dokunulmaz. Değiştirilen kayıt sayısını döndürür.
    """
    def katla(kelime: str) -> str:
        return kelime.replace("ı", "i").replace("I", "İ").casefold()

    sayac: dict[str, dict[str, int]] = {}
    for kayit in kayitlar:
        for kelime in kayit["ad"].split():
            yazimlar = sayac.setdefault(katla(kelime), {})
            yazimlar[kelime] = yazimlar.get(kelime, 0) + 1

    tercih: dict[str, str] = {}
    for yazimlar in sayac.values():
        if len(yazimlar) < 2:
            continue
        sirali = sorted(yazimlar.items(), key=lambda x: -x[1])
        if sirali[0][1] == sirali[1][1]:
            continue
        for kelime in yazimlar:
            if kelime != sirali[0][0]:
                tercih[kelime] = sirali[0][0]

    degisen = 0
    for kayit in kayitlar:
        yeni = " ".join(tercih.get(k, k) for k in kayit["ad"].split())
        if yeni != kayit["ad"]:
            kayit["ad"] = yeni
            degisen += 1
    return degisen


def birim_normalize(birim: Any) -> str:
    """Birim metnini standartlaştırır (tire ve boşluk biçimi)."""
    metin = temizle_metin(birim)
    if not metin:
        return ""
    metin = metin.replace("–", "-").replace("—", "-")
    # Yalnızca boşlukla çevrili tireleri ayraca dönüştür; "Üniversitesi-Cerrahpaşa" korunur
    metin = re.sub(r"\s+-\s*|\s*-\s+", " - ", metin)
    metin = re.sub(r"\s*/\s*", " / ", metin)
    return re.sub(r"\s+", " ", metin).strip()


# ---------------------------------------------------------------------------
# Tekilleştirme / birleştirme
# ---------------------------------------------------------------------------
def _alanlari_birlestir(mevcut: Iterable[str], yeni: Iterable[str]) -> list[str]:
    """İki alan listesini sırayı koruyarak, tekrarsız birleştirir."""
    sonuc: list[str] = []
    gorulen: set[str] = set()
    for alan in list(mevcut) + list(yeni):
        anahtar = alan.casefold()
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(alan)
    return sonuc


def _unvan_sec(mevcut: str, yeni: str) -> str:
    """İki unvan arasından daha yüksek/ daha dolu olanı seçer."""
    if UNVAN_SIRASI.get(yeni, -2) > UNVAN_SIRASI.get(mevcut, -2):
        return yeni
    return mevcut


def _kaydi_birlestir(hedef: dict[str, Any], kaynak: dict[str, Any]) -> None:
    """`kaynak` kaydını `hedef` kaydının içine katar (yerinde değiştirir)."""
    hedef["calisma_alanlari"] = _alanlari_birlestir(
        hedef["calisma_alanlari"], kaynak["calisma_alanlari"]
    )
    hedef["unvan"] = _unvan_sec(hedef.get("unvan", ""), kaynak.get("unvan", ""))
    if len(kaynak.get("ad", "")) > len(hedef.get("ad", "")):
        hedef["ad"] = kaynak["ad"]


def _soyad(ad: str) -> str:
    """Adın son kelimesini (soyad) sadeleştirilmiş biçimde döndürür."""
    parcalar = _sade(ad).split()
    return parcalar[-1] if parcalar else ""


def _ayni_kisi_mi(ad1: str, ad2: str) -> bool:
    """İki adın aynı kişiye ait olma olasılığını test eder.

    Kural: soyadlar aynı olmalı; kısa addaki her ad parçası uzun adda ya
    birebir bulunmalı ya da bir baş harf olmalı. Tek kelimelik adlar
    (yalnızca soyad) hiçbir zaman birleştirilmez.
    """
    k1, k2 = _sade(ad1).split(), _sade(ad2).split()
    if not k1 or not k2 or k1[-1] != k2[-1]:
        return False

    kisa, uzun = (k1, k2) if len(k1) <= len(k2) else (k2, k1)
    if len(kisa) < 2:
        return False

    uzun_adlar = uzun[:-1]
    for kelime in kisa[:-1]:
        if kelime in uzun_adlar:
            continue
        if len(kelime) == 1 and any(aday.startswith(kelime) for aday in uzun_adlar):
            continue
        return False
    return True


def _birlestir(kayitlar: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tam ve bulanık eşleşmeyle tekrar eden kayıtları birleştirir."""
    gruplar: dict[tuple[str, str], dict[str, Any]] = {}

    # 1) Tam eşleşme: (ad, birim)
    for kayit in kayitlar:
        anahtar = (_sade(kayit["ad"]), _sade(kayit["birim"]))
        if anahtar in gruplar:
            _kaydi_birlestir(gruplar[anahtar], kayit)
        else:
            gruplar[anahtar] = {
                **kayit,
                "calisma_alanlari": list(kayit["calisma_alanlari"]),
            }

    # 2) Bulanık eşleşme: aynı birim + aynı soyad kovasında
    kovalar: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for anahtar, kayit in gruplar.items():
        kova = (_sade(kayit["birim"]), _soyad(kayit["ad"]))
        kovalar.setdefault(kova, []).append(anahtar)

    silinecek: set[tuple[str, str]] = set()
    for anahtarlar in kovalar.values():
        for i in range(len(anahtarlar)):
            for j in range(i + 1, len(anahtarlar)):
                a, b = anahtarlar[i], anahtarlar[j]
                if a in silinecek or b in silinecek:
                    continue
                if _ayni_kisi_mi(gruplar[a]["ad"], gruplar[b]["ad"]):
                    _kaydi_birlestir(gruplar[a], gruplar[b])
                    silinecek.add(b)

    for anahtar in silinecek:
        del gruplar[anahtar]

    sirali = sorted(
        gruplar.values(),
        key=lambda kayit: (kayit["birim"].casefold(), kayit["ad"].casefold()),
    )

    # 3) Çoklu kurum: OpenAlex bir yazarı bağlı olduğu her kurumun listesinde
    #    verir. Ad VE alan kümesi birebir aynı olan kayıtlar aynı profildir;
    #    yalnızca ilki (birime göre alfabetik) tutulur. Alanları farklı olan
    #    aynı adlı kişiler farklı kişi olabileceği için ayrı kalır.
    gorulen: set[tuple[str, frozenset[str]]] = set()
    sonuc: list[dict[str, Any]] = []
    for kayit in sirali:
        profil = (
            _sade(kayit["ad"]),
            frozenset(a.casefold() for a in kayit["calisma_alanlari"]),
        )
        if profil in gorulen:
            continue
        gorulen.add(profil)
        sonuc.append(kayit)
    return sonuc


# ---------------------------------------------------------------------------
# Ana giriş noktası
# ---------------------------------------------------------------------------
def temizle(
    kayitlar: Iterable[Any],
    *,
    hata_limiti: int = 200,
) -> tuple[list[dict[str, Any]], TemizlikRaporu]:
    """Ham kayıtları normalize eder, geçersizleri atar ve tekrarları birleştirir.

    Args:
        kayitlar: Ham kayıt sözlükleri (1. modülün çıktısı).
        hata_limiti: Raporun tutacağı en fazla hata sayısı.

    Returns:
        ``(temiz_kayitlar, rapor)``. Her temiz kayıt tam olarak 4 anahtarlıdır
        ve çalışma alanları kanonik biçimdedir.
    """
    rapor = TemizlikRaporu()
    temiz_kayitlar: list[dict[str, Any]] = []
    unvan_kayitlari: list[dict[str, str]] = []

    for sira, ham in enumerate(kayitlar, start=1):
        rapor.girdi += 1

        if not isinstance(ham, dict):
            rapor.gecersiz += 1
            _hata_ekle(rapor, f"kayıt #{sira}: sözlük değil ({type(ham).__name__})", hata_limiti)
            continue

        ad = ad_normalize(ham.get("ad"))
        birim = birim_normalize(ham.get("birim"))
        unvan = unvan_normalize(ham.get("unvan"))
        alanlar = alanlari_normalize(ham.get("calisma_alanlari"))

        eksikler = []
        if not ad:
            eksikler.append("ad")
        if not birim:
            eksikler.append("birim")
        if not alanlar:
            eksikler.append("çalışma alanı")
        # Yalnızca unvan taşıyan sayfa kaydı (alan metni güvenilmez olduğu için
        # boş bırakılmış): atılmaz, birleştirmeden sonra unvanı OpenAlex'e işlenir.
        if eksikler == ["çalışma alanı"] and unvan and ad and birim:
            unvan_kayitlari.append({"ad": ad, "birim": birim, "unvan": unvan})
            continue
        if eksikler:
            rapor.gecersiz += 1
            _hata_ekle(
                rapor,
                f"kayıt #{sira}: eksik alan ({', '.join(eksikler)}) -> {ad or '?'}",
                hata_limiti,
            )
            continue

        temiz_kayitlar.append(
            build_record(ad=ad, unvan=unvan, birim=birim, calisma_alanlari=alanlar)
        )

    rapor.ad_duzeltilen = _ad_yazimlarini_birlestir(temiz_kayitlar)
    birlesik = _birlestir(temiz_kayitlar)

    rapor.birlestirilen = len(temiz_kayitlar) - len(birlesik)
    rapor.unvan_eslesen, eslesmeyen = _unvanlari_isle(birlesik, unvan_kayitlari)
    for aday in eslesmeyen:
        rapor.gecersiz += 1
        _hata_ekle(
            rapor,
            f"eşleşmeyen sayfa kaydı (OpenAlex'te yok, alan yok) -> {aday['ad']}",
            hata_limiti,
        )
    rapor.cikti = len(birlesik)
    rapor.alan_cesidi = len(
        {alan for kayit in birlesik for alan in kayit["calisma_alanlari"]}
    )
    return birlesik, rapor


def _unvanlari_isle(
    kayitlar: list[dict[str, Any]], unvan_kayitlari: list[dict[str, str]]
) -> tuple[int, list[dict[str, str]]]:
    """Sayfadan gelen unvanları aynı birimdeki aynı kişinin kaydına yazar.

    Returns:
        (unvanı güncellenen kayıt sayısı, eşleşmeyen sayfa kayıtları).
    """
    birim_dizini: dict[str, list[dict[str, Any]]] = {}
    for kayit in kayitlar:
        birim_dizini.setdefault(_sade(kayit["birim"]), []).append(kayit)

    islenen = 0
    eslesmeyen: list[dict[str, str]] = []
    for aday in unvan_kayitlari:
        bulundu = False
        for kayit in birim_dizini.get(_sade(aday["birim"]), []):
            if _sade(kayit["ad"]) == _sade(aday["ad"]) or _ayni_kisi_mi(
                kayit["ad"], aday["ad"]
            ):
                bulundu = True
                yeni = _unvan_sec(kayit.get("unvan", ""), aday["unvan"])
                if yeni != kayit.get("unvan", ""):
                    kayit["unvan"] = yeni
                    islenen += 1
                break
        if not bulundu:
            eslesmeyen.append(aday)
    return islenen, eslesmeyen


def _hata_ekle(rapor: TemizlikRaporu, mesaj: str, limit: int) -> None:
    """Rapora hata ekler (limit aşılırsa sessizce durur)."""
    if len(rapor.hatalar) < limit:
        rapor.hatalar.append(mesaj)


__all__ = [
    "ALAN_ESLEME",
    "UNVAN_SIRASI",
    "TemizlikRaporu",
    "alan_normalize",
    "alanlari_normalize",
    "unvan_normalize",
    "ad_normalize",
    "birim_normalize",
    "temizle",
]
