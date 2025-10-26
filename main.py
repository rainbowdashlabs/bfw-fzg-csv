import csv
import re
from typing import Optional

from bs4 import BeautifulSoup
from requests import get

wachnummer_pattern = re.compile("[0-9]{4}")

standorte = get("https://www.berliner-feuerwehr.de/ueber-uns/standorte/").text
doc = BeautifulSoup(standorte, "html5lib")

contacts = doc.find_all(class_="list--contact")

wachtypen = {"Rettungswache": "RW", "Freiwillige Feuerwehr": "FF", "Feuerwache": "FW", "Technischer Dienst": "TD"}
truncated_types = ["DLK", "LF", "NEF", "RW", "SW", "TLF", "WLF", "LHF"]

parsed = []


def generiere_zähler(wachnummer: str, typ: str, count: dict[str, int]) -> int:
    if typ.startswith("LHF") and not wachnummer.endswith("0"):
        # FF LHFs von B Wehren haben immer die Zählernummer 3
        return 3
    return count[typ] +1 if typ in count else 1


def truncate_type(typ: str) -> str:
    if typ.startswith("LF") and "KatS" in typ:
        return "LF-KatS"
    for t in truncated_types:
        if typ.startswith(t):
            return t
    if typ.startswith("LKW"):
        return typ[:5]
    if typ == "MTF 1":
        return "MTF"
    if typ.startswith("RTW ") or typ.startswith("RTW-X"):
        return "RTW"
    return typ


def generiere_funknamen(wachnummer: str, typ: str, count: dict[str, int]) -> str:
    typ = truncate_type(typ)
    if typ == "NEF":
        # Es gibt immer nur ein NEF pro standort, daher wird die zählernummer entfernt.
        return f"NEF {wachnummer[:2]}05"
    if typ.startswith("ELW"):
        # Die ELW haben keine zählernummer, da sie nur einmal vorhanden sind.
        if typ.endswith("B"):
            return f"ELW {wachnummer[:2]}18"
        if typ.endswith("C"):
            return f"ELW {wachnummer[:2]}17"
        return f"ELW {wachnummer[:2]}19"
    num = generiere_zähler(wachnummer, typ, count)
    count[typ] = num
    return f"{typ} {wachnummer}/{num}"


for contact in contacts:
    wache: str = contact.find("h4").text
    wachtyp = None
    wachnummer = None
    if wachnummer_pattern.search(wache):
        wachnummer = wachnummer_pattern.search(wache)[0]
        wache = wache.replace(wachnummer, "").strip()

    for wachtyp_, code in wachtypen.items():
        if wache.startswith(wachtyp_):
            wachtyp = code
            if wachtyp != "TD":
                wache = wache.replace(wachtyp_, "").strip()

    print(wachtyp, "-", wache, "-", wachnummer)

    adresse: str = ", ".join([e.text for e in contact.find(class_="address").children if e.text])

    if not contact.find(class_="more"):
        continue
    link = contact.find(class_="more")["href"]
    raw_page = get(f"https://www.berliner-feuerwehr.de{link}").text
    page = BeautifulSoup(raw_page, "html5lib")

    fahrzeug_gruppen = page.find_all(class_="modul-bfwFz")

    count: dict[str, int] = dict()

    for gruppe in fahrzeug_gruppen:
        standort = gruppe.find(class_="title").text
        if standort.startswith("Fahrzeuge"):
            standort = "Standort"
        if standort.startswith("Von dieser"):
            standort = "Außerhalb"
            # Fahrzeuge die Außerhalb stehen werden erneut bei der entsprechenden Wache gelistet.
            continue
        if standort.startswith("Andere Fahrzeuge"):
            standort = "Extern"

        fahrzeuge = gruppe.find_all(class_="image__caption")
        for fahrzeug in fahrzeuge:
            captions = [e.text.strip() for e in fahrzeug.children if e.text]
            typ = captions[0]
            name: Optional[str] = None
            beschreibung: Optional[str] = None
            if len(captions) > 1:
                name = captions[1]
            if name and "," in name:
                name, beschreibung = name.split(",", 1)
            if len(captions) > 2:
                beschreibung = captions[2]
            if beschreibung:
                beschreibung = beschreibung.strip()

            print(standort, "-", typ, "-", name, "-", beschreibung)
            funkname = generiere_funknamen(wachnummer, typ, count)
            parsed.append(
                [wachtyp, wache, wachnummer, adresse, standort, typ, funkname, name, beschreibung])

with open("data.csv", "w", encoding="utf-8", newline='') as f:
    writer = csv.writer(f, delimiter=",", quotechar='"', quoting=csv.QUOTE_MINIMAL)
    writer.writerow(
        ["Wachtyp", "Wache", "Wachnummer", "Adresse", "Standort", "Typ", "Funkname", "Name", "Beschreibung"])
    writer.writerows(parsed)
