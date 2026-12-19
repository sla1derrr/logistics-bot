"""Incoterms® 2020 structured reference covering all 11 official ICC rules."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IncotermRule:
    code: str
    name: str
    mode: str          # "any" | "sea"
    seller_share: int  # 1..10 visual responsibility split (Seller vs Buyer)
    risk_en: str
    risk_ru: str
    risk_uk: str
    risk_pl: str
    freight_payer: str   # "buyer" | "seller"
    export_customs: str  # "buyer" | "seller"
    import_customs: str  # "buyer" | "seller"
    insurance_req: bool
    summary_en: str
    summary_ru: str
    summary_uk: str
    summary_pl: str


INCOTERMS_2020: dict[str, IncotermRule] = {
    "EXW": IncotermRule(
        code="EXW",
        name="Ex Works",
        mode="any",
        seller_share=1,
        risk_en="At seller's premises (before loading)",
        risk_ru="На складе продавца (до погрузки)",
        risk_uk="На складі продавця (до завантаження)",
        risk_pl="W magazynie sprzedającego (przed załadunkiem)",
        freight_payer="buyer",
        export_customs="buyer",
        import_customs="buyer",
        insurance_req=False,
        summary_en="Minimum obligation for seller. Buyer arranges loading, export clearance, main carriage, and import.",
        summary_ru="Минимальная ответственность продавца. Покупатель сам организует погрузку, экспорт, перевозку и импорт.",
        summary_uk="Мінімальна відповідальність продавця. Покупець сам організовує завантаження, експорт, перевезення та імпорт.",
        summary_pl="Minimalna odpowiedzialność sprzedającego. Kupujący organizuje załadunek, eksport, transport i import.",
    ),
    "FCA": IncotermRule(
        code="FCA",
        name="Free Carrier",
        mode="any",
        seller_share=3,
        risk_en="When loaded onto buyer's carrier or delivered to named terminal",
        risk_ru="При передаче первому перевозчику покупателя (с погрузкой и экспортом)",
        risk_uk="При передачі першому перевізнику покупця (із завантаженням та експортом)",
        risk_pl="Przy przekazaniu pierwszemu przewoźnikowi kupującego (po odprawie eksportowej)",
        freight_payer="buyer",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=False,
        summary_en="Most recommended rule for European road & container freight. Seller clears export and loads the truck.",
        summary_ru="Самое популярное правило для автоперевозок в ЕС. Продавец проходит экспорт и грузит фуру покупателя.",
        summary_uk="Найкраще правило для автоперевезень у ЄС. Продавець оформлює експорт і завантажує транспорт покупця.",
        summary_pl="Najczęściej zalecana reguła dla transportu drogowego w UE. Sprzedający odprawia eksport i ładuje auto.",
    ),
    "CPT": IncotermRule(
        code="CPT",
        name="Carriage Paid To",
        mode="any",
        seller_share=5,
        risk_en="When handed over to first carrier (before main transit!)",
        risk_ru="При передаче первому перевозчику (риск переходит раньше оплаты доставки!)",
        risk_uk="При передачі першому перевізнику (ризик переходить раніше доставки!)",
        risk_pl="Przy przekazaniu pierwszemu przewoźnikowi (ryzyko przechodzi przed transportem!)",
        freight_payer="seller",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=False,
        summary_en="Seller pays main freight to destination, but transit risk transfers to buyer at first carrier handover.",
        summary_ru="Продавец оплачивает фрахт до места назначения, но риск в пути несёт покупатель с момента сдачи перевозчику.",
        summary_uk="Продавець оплачує фрахт до пункту призначення, але ризик у дорозі несе покупець від першого перевізника.",
        summary_pl="Sprzedający opłaca fracht do miejsca docelowego, lecz ryzyko przechodzi na kupującego przy wydaniu pierwszemu przewoźnikowi.",
    ),
    "CIP": IncotermRule(
        code="CIP",
        name="Carriage and Insurance Paid To",
        mode="any",
        seller_share=6,
        risk_en="When handed over to first carrier (insured under Clause A)",
        risk_ru="При передаче первому перевозчику (продавец страхует по max покрытию Clause A)",
        risk_uk="При передачі першому перевізнику (продавець страхує за макс. покриттям Clause A)",
        risk_pl="Przy przekazaniu pierwszemu przewoźnikowi (ubezpieczenie all-risks Clause A)",
        freight_payer="seller",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=True,
        summary_en="Same as CPT, plus seller must buy Institute Cargo Clauses (A) all-risks insurance for 110% of value.",
        summary_ru="Как CPT, плюс продавец обязан оформить расширенную страховку Institute Cargo Clauses (A) на 110% стоимости.",
        summary_uk="Як CPT, плюс продавець зобов'язаний оформити повне страхування Clause A на 110% вартості вантажу.",
        summary_pl="Jak CPT, dodatkowo sprzedający musi wykupić pełne ubezpieczenie ładunku (Clause A, 110% wartości).",
    ),
    "DAP": IncotermRule(
        code="DAP",
        name="Delivered at Place",
        mode="any",
        seller_share=8,
        risk_en="At named destination ready for unloading (unloading is buyer's duty)",
        risk_ru="В пункте назначения, товар готов к выгрузке (разгрузка и импорт — на покупателе)",
        risk_uk="У пункті призначення, вантаж готовий до вивантаження (розвантаження та імпорт — покупець)",
        risk_pl="W miejscu przeznaczenia, gotowy do rozładunku (rozładunek i import po stronie kupującego)",
        freight_payer="seller",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=False,
        summary_en="Standard door-to-door EU rule. Seller bears all transit cost & risk to buyer's warehouse; buyer unloads & clears import.",
        summary_ru="Классика door-to-door в Европе. Продавец несёт расходы и риски до склада покупателя; покупатель выгружает и растаможивает.",
        summary_uk="Класика door-to-door у Європі. Продавець несе витрати й ризики до складу покупця; покупець вивантажує та розмитнює.",
        summary_pl="Standard door-to-door w UE. Sprzedający ponosi koszt i ryzyko do magazynu kupującego; kupujący rozładowuje i odprawia import.",
    ),
    "DPU": IncotermRule(
        code="DPU",
        name="Delivered at Place Unloaded",
        mode="any",
        seller_share=9,
        risk_en="Once unloaded from arriving vehicle at named place",
        risk_ru="После выгрузки товара с транспорта в пункте назначения",
        risk_uk="Після вивантаження товару з транспорту в пункті призначення",
        risk_pl="Po rozładunku towaru ze środka transportu w miejscu docelowym",
        freight_payer="seller",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=False,
        summary_en="The ONLY Incoterm where the seller is responsible for unloading at destination. Buyer still handles import customs.",
        summary_ru="ЕДИНСТВЕННОЕ правило, где продавец обязан сам разгрузить товар в месте назначения. Импортная таможня — на покупателе.",
        summary_uk="ЄДИНЕ правило, де продавець зобов'язаний вивантажити товар у пункті призначення. Імпортне мито — на покупці.",
        summary_pl="JEDYNA reguła, w której sprzedający odpowiada za rozładunek w miejscu docelowym. Odprawa importowa należy do kupującego.",
    ),
    "DDP": IncotermRule(
        code="DDP",
        name="Delivered Duty Paid",
        mode="any",
        seller_share=10,
        risk_en="At named destination, cleared for import & duties paid",
        risk_ru="В пункте назначения, с полной импортной очисткой и уплатой пошлин/НДС",
        risk_uk="У пункті призначення, з повним імпортним розмитненням та сплатою мит/ПДВ",
        risk_pl="W miejscu przeznaczenia, po pełnej odprawie importowej i opłaceniu ceł/VAT",
        freight_payer="seller",
        export_customs="seller",
        import_customs="seller",
        insurance_req=False,
        summary_en="Maximum obligation for seller: pays freight, export, import customs, duties, and VAT up to buyer's door.",
        summary_ru="Максимальная ответственность продавца: доставка, экспорт, импортная растаможка, пошлины и НДС до двери покупателя.",
        summary_uk="Максимальна відповідальність продавця: доставка, експорт, імпортне розмитнення, мита та ПДВ до дверей.",
        summary_pl="Maksymalna odpowiedzialność sprzedającego: transport, eksport, odprawa importowa, cła i VAT pod drzwi kupującego.",
    ),
    "FAS": IncotermRule(
        code="FAS",
        name="Free Alongside Ship",
        mode="sea",
        seller_share=3,
        risk_en="Alongside the vessel at named port of shipment",
        risk_ru="Вдоль борта судна в порту отгрузки",
        risk_uk="Уздовж борту судна в порту відвантаження",
        risk_pl="Wzdłuż burty statku w porcie załadunku",
        freight_payer="buyer",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=False,
        summary_en="Sea/inland waterway only (bulk/breakbulk). Seller clears export and places cargo on quay next to vessel.",
        summary_ru="Только море/река (насыпные/негабарит). Продавец проходит экспорт и доставляет груз на причал вдоль борта.",
        summary_uk="Лише море/річка (насипні/негабарит). Продавець оформлює експорт і ставить вантаж на причалі біля судна.",
        summary_pl="Tylko transport morski/śródlądowy. Sprzedający odprawia eksport i stawia ładunek na nabrzeżu przy statku.",
    ),
    "FOB": IncotermRule(
        code="FOB",
        name="Free On Board",
        mode="sea",
        seller_share=4,
        risk_en="Once cargo is placed on board the vessel at port of shipment",
        risk_ru="После погрузки товара на борт судна в порту отгрузки",
        risk_uk="Після завантаження товару на борт судна в порту відвантаження",
        risk_pl="Po załadowaniu towaru na pokład statku w porcie załadunku",
        freight_payer="buyer",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=False,
        summary_en="Classic sea freight rule. Seller clears export and loads onto vessel; buyer books & pays ocean freight.",
        summary_ru="Классика морских перевозок. Продавец проходит экспорт и грузит на борт; покупатель фрахтует судно.",
        summary_uk="Класика морських перевезень. Продавець оформлює експорт і вантажить на борт; покупець фрахтує судно.",
        summary_pl="Klasyka frachtu morskiego. Sprzedający odprawia eksport i ładuje na statek; kupujący opłaca fracht morski.",
    ),
    "CFR": IncotermRule(
        code="CFR",
        name="Cost and Freight",
        mode="sea",
        seller_share=5,
        risk_en="On board vessel at origin port (even though seller pays ocean freight)",
        risk_ru="На борту судна в порту отгрузки (хотя фрахт до порта назначения платит продавец)",
        risk_uk="На борту судна в порту відвантаження (хоча фрахт до порту призначення платить продавець)",
        risk_pl="Na pokładzie statku w porcie załadunku (mimo że fracht morski opłaca sprzedający)",
        freight_payer="seller",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=False,
        summary_en="Sea only. Seller pays ocean freight to destination port, but risk passes to buyer once loaded on board at origin.",
        summary_ru="Только море. Продавец оплачивает морской фрахт до порта назначения, но риск переходит на борту в порту отправления.",
        summary_uk="Лише море. Продавець оплачує морський фрахт до порту призначення, але ризик переходить на борту при відправленні.",
        summary_pl="Tylko morze. Sprzedający płaci fracht morski do portu docelowego, lecz ryzyko przechodzi na pokładzie w porcie wyjścia.",
    ),
    "CIF": IncotermRule(
        code="CIF",
        name="Cost, Insurance and Freight",
        mode="sea",
        seller_share=6,
        risk_en="On board vessel at origin port (with minimum Clause C marine insurance)",
        risk_ru="На борту судна в порту отгрузки (с базовой морской страховкой Clause C)",
        risk_uk="На борту судна в порту відвантаження (з базовим морським страхуванням Clause C)",
        risk_pl="Na pokładzie statku w porcie załadunku (z podstawowym ubezpieczeniem Clause C)",
        freight_payer="seller",
        export_customs="seller",
        import_customs="buyer",
        insurance_req=True,
        summary_en="Same as CFR, plus seller provides minimum marine insurance (Clause C) to destination port.",
        summary_ru="Как CFR, плюс продавец оплачивает минимальную морскую страховку (Clause C) до порта назначения.",
        summary_uk="Як CFR, плюс продавець оплачує мінімальне морське страхування (Clause C) до порту призначення.",
        summary_pl="Jak CFR, dodatkowo sprzedający zapewnia podstawowe ubezpieczenie morskie (Clause C) do portu docelowego.",
    ),
}

INCOTERMS_ANY_MODE = ("EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP")
INCOTERMS_SEA_MODE = ("FAS", "FOB", "CFR", "CIF")


def responsibility_bar(seller_share: int) -> str:
    s = max(0, min(10, seller_share))
    return "🟩" * s + "🟦" * (10 - s)
