"""
Смысловая классификация сущностей графа знаний.

Типы:
  company       — юридическое лицо (Ltd/Inc/AG/plc/Corp...)
  person        — человек (имена, роли)
  jurisdiction  — юрисдикции/страны/территории (England & Wales, Cyprus...)
  address       — адреса (улицы, регистрационные адреса)
  geo           — географические объекты (города, регионы, места)
  product       — продукты/бренды/технологии
  regulator     — регуляторы/органы (FINMA, SEC, FCA, Companies House...)
  other         — всё остальное (понятия, термины, события)
"""

import re
from typing import Tuple

# юр-формы
_COMPANY_PATTERNS = [
    r"\b(ltd|limited|inc|corp|corporation|llc|plc|gmbh|ag|sa|sarl|bv|nv)\b",
    r"\b(holdings|holding|group|industries|enterprises|ventures|partners|capital|asset management)\b",
    r"\b(company|corporation|bank|trust|fund|foundation|institute)\b",
]

# регуляторы
_REGULATOR_HINTS = {
    "finma", "sec", "fca", "pwc", "companies house", "ba fin", "ecb",
    "federal reserve", "fda", "emas", "cma", "ofac", "fincen", "fca",
    "fsa", "cssf", "amf", "consob", "fsc", "mas", "hkma", "cysec",
    "fca", "nga", "fcc", "irs", "hmt", "boe", "fdic", "osfi",
    "신", "австрийский", "финансовый регулятор",
}

# дополнительные страны/юрисдикции
_EXTRA_JURISDICTIONS = {
    "delaware", "congo", "congo (drc)", "drc", "democratic republic of the congo",
    "united states of america", "u.s.", "usa", "british virgin islands (bvi)",
    "bvi", "cayman", "jersey, channel islands", "bernuda", "hong kong sar",
}

# регуляторы/биржи/органы
_EXTRA_REGULATORS = {
    "u.s. department of justice", "uk serious fraud office", "sec", "finma",
    "fca", "companies house", "london stock exchange", "nasdaq", "nyse",
    "johannesburg stock exchange", "australian securities exchange", "hkex",
    "european central bank", "federal reserve", "oecd", "imf", "world bank",
    "congolese government", "government officials in congo", "bafin",
}

# страны/юрисдикции (основной список)
_JURISDICTIONS = {
    "england & wales", "england", "wales", "scotland", "northern ireland",
    "united kingdom", "uk", "usa", "united states", "switzerland", "cyprus",
    "cayman islands", "british virgin islands", "bermuda", "jersey",
    "guernsey", "isle of man", "malta", "luxembourg", "liechtenstein",
    "monaco", "san marino", "andorra", "singapore", "hong kong", "macau",
    "united arab emirates", "dubai", "bahrain", "qatar", "kuwait",
    "panama", "belize", "dominica", "st. kitts", "st. lucia",
    "vanuatu", "samoa", "cook islands", "marshall islands", "nauru",
    "mauritius", "seychelles", "labuan", "gibraltar", "netherlands",
    "germany", "france", "spain", "italy", "ireland", "austria",
    "belgium", "denmark", "finland", "norway", "sweden", "iceland",
    "canada", "australia", "new zealand", "japan", "china", "india",
    "brazil", "russia", "kazakhstan", "ukraine", "turkey", "israel",
    "south africa", "nigeria", "kenya", "argentina", "chile", "colombia",
    "mexico", "thailand", "vietnam", "indonesia", "malaysia", "philippines",
    "taiwan", "south korea", "poland", "czech republic", "hungary",
    "romania", "bulgaria", "croatia", "slovenia", "slovakia", "lithuania",
    "latvia", "estonia", "portugal", "greece", "czechia",
}

# известные компании (без юр-формы в имени)
_KNOWN_COMPANIES = {
    "shell", "glencore", "royal dutch shell", "apple", "microsoft",
    "google", "amazon", "meta", "netflix", "tesla", "berkshire hathaway",
    "exxonmobil", "chevron", "bp", "totalenergies", "trafigura",
    "vitol", "e.on", "rwe", "siemens", "bosch", "volkswagen", "daimler",
    "bayer", "basf", "nestle", "novartis", "roche", "ubs", "credit suisse",
    "zurich insurance", "swiss re", "abb", "givaudan",
    "unilever", "nokia", "ericsson", "spotify", "klarna", "volvo",
    "ikea", "h&m", "xstrata", "fincoenergies", "teck resources",
    "mopani copper mines", "kamoto", "mutanda",
}

# длинные/описательные фразы — шум
_VERBOSE_PHRASE_MAX_WORDS = 9

# известные компании (без юр-формы в имени)
_KNOWN_COMPANIES = {
    "shell", "glencore", "royal dutch shell", "apple", "microsoft",
    "google", "amazon", "meta", "netflix", "tesla", "berkshire hathaway",
    "exxonmobil", "chevron", "bp", "totalenergies", "trafigura",
    "vitol", "e.on", "rwe", "siemens", "bosch", "volkswagen", "daimler",
    "bayer", "basf", "nestle", "novartis", "roche", "ubs", "credit suisse",
    "zurich insurance", "swiss re", "abb", "hofmann", "givaudan",
    "unilever", "shell", "nokia", "ericsson", "spotify", "klarna",
    "abb", "ericsson", "volvo", "ikea", "h&m", "ericsson", "ericsson",
}

# города/места
_GEO_HINTS = [
    "london", "new york", "zurich", "paris", "berlin", "frankfurt",
    "singapore", "hong kong", "nicosia", "limassol", "georgetown",
    "road town", "willemstad", "dubai", "geneva", "basel", "amsterdam",
    "tokyo", "beijing", "shanghai", "shenzhen", "seoul", "moscow",
    "sao paulo", "mumbai", "sydney", "melbourne", "toronto", "vancouver",
    "los angeles", "chicago", "houston", "boston", "san francisco",
    "cupertino", "cupertino, california", "redmond", "seattle",
    "mountain view", "palo alto", "austin", "denver", "atlanta",
    "miami", "dallas", "philadelphia", "washington",
]


def classify_entity(name: str) -> str:
    n = str(name).strip()
    if not n:
        return "other"
    low = n.lower()

    # слишком длинные/описательные фразы — понятия, не сущности
    words = low.split()
    if len(words) > _VERBOSE_PHRASE_MAX_WORDS:
        return "other"

    if low in _JURISDICTIONS or low in _EXTRA_JURISDICTIONS:
        return "jurisdiction"
    if low in _REGULATOR_HINTS or low in _EXTRA_REGULATORS:
        return "regulator"

    # адрес: содержит адресные маркеры или начинается с цифры
    if re.match(r"^\d", n) or re.search(
        r"\b(street|st\.|avenue|ave\.|road|rd\.|lane|boulevard|blvd|square|court|drive|dr\.|building|house|gardens|place|way|close|terrace|crescent)\b",
        low,
    ):
        return "address"

    # компания: юр-форма или известное имя
    for pat in _COMPANY_PATTERNS:
        if re.search(pat, low):
            return "company"
    if re.search(r"\b(inc|llc|plc|ltd|corp|ag|gmbh)\b", low):
        return "company"
    if low in _KNOWN_COMPANIES:
        return "company"

    # гео: «город, страна» (Zug, Switzerland)
    if re.match(r"^[a-zа-я]+,\s*[a-zа-я ]+$", low):
        return "geo"

    # человек: паттерн «Имя Фамилия» (2 слова с заглавных) + известные роли
    if re.match(r"^[A-ZА-Я][a-zа-я]+ [A-ZА-Я][a-zа-я]+$", n) or low in (
        "steve jobs", "tim cook", "bill gates", "elon musk", "larry page",
        "sergey brin", "mark zuckerberg", "jeff bezos", "warren buffett",
        "carlos slim", "mukesh ambani", "bernard arnault", "mark zuckerberg",
        "denis klimenko",
    ):
        return "person"

    # гео: город/место
    if any(h in low for h in _GEO_HINTS):
        return "geo"

    # продукт/бренд
    if re.search(r"\b(os|ios|iphone|ipad|mac|windows|android|chatgpt|gpt|tesla|model s|model 3)\b", low):
        return "product"

    return "other"
