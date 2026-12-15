"""
Семантическая интерпретация предикатов графа знаний.

Задача: превратить «сырые» предикаты в человекочитаемый смысл и
разделить их по категориям (владение, регистрация, география, агентность...).
"""

# Расшифровка предикатов для аудита
PREDICATE_MEANINGS = {
    # владение / контроль
    "owns": "прямое владение долей",
    "ownspercentof": "владеет долей (в %)",
    "ownsstakein": "владеет пакетом акций",
    "holdssharesin": "держит акции в",
    "holds": "держит долю в",
    "controls": "осуществляет контроль над",
    "controlledby": "находится под контролем",
    "subsidiaryof": "является дочерней компанией",
    "parentof": "является материнской компанией",
    "affiliatedwith": "аффилирована с",
    "partnerof": "является партнёром",
    "investsin": "инвестирует в",
    "investedin": "инвестирована в",
    "acquired": "приобрела",
    "acquirer": "является покупателем",
    "shareholderof": "является акционером",
    "beneficialownerof": "является бенефициарным владельцем",
    "directorof": "является директором",
    "has shareholder": "имеет акционера",
    "hasshareholder": "имеет акционера",
    # регистрация / юрисдикция
    "registeredin": "зарегистрирована в юрисдикции",
    "incorporatedin": "инкорпорирована в",
    "registeredat": "зарегистрирована по адресу",
    "registeredoffice": "зарегистрированный офис",
    "hasregisteredoffice": "имеет зарегистрированный офис",
    "usesregisteredofficeaddress": "использует адрес зарегистрированного офиса",
    "hascorrespondenceaddress": "имеет адрес для корреспонденции",
    "hasaddress": "имеет адрес",
    "certifiesaddressfor": "подтверждает адрес для",
    "hasjurisdiction": "подчиняется юрисдикции",
    # география
    "locatedin": "расположена в",
    "basedin": "базируется в",
    "headquarteredin": "штаб-квартира находится в",
    "locatedat": "находится по адресу",
    # регуляторы / связи
    "isregulatedby": "регулируется органом",
    "regulated by": "регулируется органом",
    "licensedby": "лицензирована органом",
    "authorizedby": "авторизована органом",
    "isaclientof": "является клиентом",
    "providesservicesto": "предоставляет услуги",
    "memberof": "является членом",
    "purchasedservice": "приобрела услугу",
    "colocatedwith": "находится по одному адресу с",
}

# Предикаты, относящиеся к ВЛАДЕНИЮ/КОНТРОЛЮ (важны для AML-логики)
OWNERSHIP_PREDICATES = {
    "owns", "ownspercentof", "ownsstakein", "holdssharesin", "holds",
    "controls", "controlledby", "subsidiaryof", "parentof", "affiliatedwith",
    "partnerof", "investsin", "investedin", "acquired", "acquirer",
    "shareholderof", "beneficialownerof", "directorof", "has shareholder",
    "hasshareholder",
}

# Предикаты регуляторного/адресного характера (для KYC контекста)
COMPLIANCE_CONTEXT_PREDICATES = {
    "isregulatedby", "regulated by", "licensedby", "authorizedby",
    "registeredin", "incorporatedin", "hasregisteredoffice",
    "usesregisteredofficeaddress", "hascorrespondenceaddress", "hasaddress",
    "certifiesaddressfor", "hasjurisdiction", "locatedin", "basedin",
    "headquarteredin", "locatedat", "registeredat", "registeredoffice",
    "purchasedservice", "colocatedwith", "memberof", "isaclientof",
    "providesservicesto",
}


def interpret_predicate(predicate: str) -> str:
    """Возвращает человекочитаемое объяснение предиката."""
    p = str(predicate).strip().lower()
    if p in PREDICATE_MEANINGS:
        return PREDICATE_MEANINGS[p]
    return f"связь типа «{predicate}»"


def is_ownership_predicate(predicate: str) -> bool:
    return str(predicate).strip().lower() in OWNERSHIP_PREDICATES


def is_compliance_context_predicate(predicate: str) -> bool:
    return str(predicate).strip().lower() in COMPLIANCE_CONTEXT_PREDICATES


_REGISTRATION_PREDICATES = {
    "registeredin", "incorporatedin", "registeredat", "basedin",
    "locatedin", "headquarteredin", "registered office",
    "registered_in", "incorporated_in", "based_in", "located_in",
    "headquartered_in", "registered_at", "registered office at",
    "has registered office at", "office at",
}

def entity_offshore_status(entity: str, edges, offshore_set) -> bool:
    """
    Узел считается офшорным, если:
      - сам входит в offshore_set, ИЛИ
      - имеет ребро регистрации/расположения (registeredIn/incorporatedIn/...)
        в узел, входящий в offshore_set.
    """
    if entity in offshore_set:
        return True
    for e in edges:
        if len(e) < 4:
            continue
        s, o, w, p = e
        if str(p).strip().lower() not in _REGISTRATION_PREDICATES:
            continue
        if s == entity and o in offshore_set:
            return True
        if o == entity and s in offshore_set:
            return True
    return False
