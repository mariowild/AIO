import re


VARIETY_ABBREVIATIONS = {
    "abruzz.": "abruzzese",
    "agrig.": "agrigentino",
    "amalf.": "amalfitano",
    "amiat.": "amiatino",
    "ancon.": "anconitano",
    "aquil.": "aquilano",
    "aquin.": "aquinate",
    "aret.": "aretino",
    "ascol.": "ascolano",
    "assis.": "assisiate",
    "bellun.": "bellunese",
    "bergam.": "bergamasco",
    "bologn.": "bolognese",
    "bresc.": "bresciano",
    "calabr.": "calabrese",
    "camp.": "campano",
    "capuan.": "capuano",
    "casol.": "di Casole d'Elsa",
    "cass.": "cassinese",
    "castelfior.": "di Castelfiorentino",
    "castell.": "castellano, di Città di Castello",
    "catan.": "catanese",
    "chier.": "chierese",
    "chiogg.": "chioggiotto",
    "cividal.": "cividalese",
    "colt.": "di Coltibuono",
    "cors.": "della Corsica",
    "cort.": "cortonese",
    "crem.": "cremonese",
    "dalmat.": "dalmata",
    "emil.": "emiliano",
    "eug.": "euganeo",
    "eugub.": "eugubino",
    "fabr.": "fabrianese",
    "fan.": "di Fano",
    "ferr.": "ferrarese",
    "fior.": "fiorentino",
    "folign.": "folignate",
    "fond.(rom.)": "di Fondi (romano)",
    "friul.": "friulano",
    "gen.": "genovese",
    "giudeo-it.": "giudeo-italiano",
    "imol.": "imolese",
    "lad.": "ladino",
    "laz.": "laziale",
    "lig.": "ligure",
    "lomb.": "lombardo",
    "lucch.": "lucchese",
    "macer.": "maceratese",
    "mant.": "mantovano",
    "march.": "marchigiano",
    "merid.": "meridionale",
    "mess.": "messinese",
    "mil.": "milanese",
    "moden.": "modenese",
    "molis.": "molisano",
    "montepulc.": "di Montepulciano",
    "montier.": "di Montieri",
    "mug.": "mugellano",
    "napol.": "napoletano",
    "occ.": "occidentale",
    "or.": "orientale",
    "orviet.": "orvietano",
    "osim.": "osimano",
    "padov.": "padovano",
    "palerm.": "palermitano",
    "parm.": "parmigiano",
    "pav.": "pavese",
    "perug.": "perugino",
    "piac.": "piacentino",
    "pic.": "piceno",
    "piem.": "piemontese",
    "pis.": "pisano",
    "pist.": "pistoiese",
    "prat.": "pratese",
    "pugl.": "pugliese",
    "ravenn.": "ravennate",
    "reat": "reatino",
    "rimin.": "riminese",
    "rom.": "romanesco",
    "romagn.": "romagnolo",
    "salent.": "salentino",
    "sang.": "sangimignanese",
    "savon.": "savonese",
    "sen.": "senese",
    "sess.": "di Sessa Aurunca",
    "sett.": "settentrionale",
    "sic.": "siciliano",
    "sic.smi": "sicilianismi",
    "sirac.": "siracusano",
    "spolet.": "spoletino",
    "ssep.": "di Sansepolcro",
    "tarent.": "tarentino",
    "tean.": "teanese",
    "tod.": "todino",
    "tosc.": "toscano",
    "tosc.p.": "toscano padano",
    "trent.": "trentino",
    "trevis.": "trevisano",
    "udin.": "udinese",
    "umbr.": "umbro",
    "urbin.": "urbinate",
    "ven.": "veneto",
    "venez.": "veneziano",
    "ver.": "veronese",
    "vercell.": "vercellese",
    "vicent.": "vicentino",
    "viterb.": "viterbese",
    "volt.": "volterrano",
    "zar.": "zaratino",
    "carr.": "carrarese",
    "com.": "comasco",
    "sab.": "sabino",
    "collig.": "di Colle Val d'Elsa",
    "castrogiov.": "parlata di Enna (già Castrogiovanni)",
    "cr.": "croato",
    "agnan.": "di Agnano",
    "luc.": "lucano",
    "montev.": "di Monteverdi Marittimo",
    "poles.": "polesano, del Polesine",
    "rag.": "di Ragusa (Dubrovnik)",
    "garfagn.": "garfagnino",
    "spalat.": "spalatino",
    "seb.": "di Sebenico",
    "anagn.": "di Anagni",
    "casent.": "casentisene",
    "casert.": "casertano",
    "gross.": "grossetano",
    "pad.": "padano",
    "norc.": "di Norcia",
    "sard.": "sardo",
    "recana": "recanatese",
    "sulm.": "di Sulmona",
    "tib.": "tiburtino",
    "faent.": "faentino",
    "tosc.occ.": "toscano occidentale",
}

_NORMALIZED_VARIETY_ABBREVIATIONS = {
    re.sub(r"[.\s]", "", abbreviation).casefold(): variety
    for abbreviation, variety in VARIETY_ABBREVIATIONS.items()
}


def extract_variety(source):
    if not source:
        return ""
    source = source.rstrip()
    if source.endswith(">"):
        source = source[:-1].rstrip()

    if source.endswith(")"):
        depth = 0
        for index in range(len(source) - 1, -1, -1):
            if source[index] == ")":
                depth += 1
            elif source[index] == "(":
                depth -= 1
                if depth == 0:
                    abbreviation = source[index + 1:-1].strip()
                    normalized = re.sub(
                        r"[.\s]",
                        "",
                        abbreviation,
                    ).casefold()
                    exact_match = _NORMALIZED_VARIETY_ABBREVIATIONS.get(
                        normalized
                    )
                    if exact_match:
                        return exact_match
                    expanded = _expand_variety_annotation(abbreviation)
                    if expanded:
                        return expanded
                    break

    return _extract_source_name_variety(source)


def _extract_source_name_variety(source):
    source_name = source.split(",", maxsplit=1)[0]
    abbreviations = sorted(
        VARIETY_ABBREVIATIONS.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    )
    for abbreviation, variety in abbreviations:
        pattern = rf"(?<!\w){re.escape(abbreviation)}(?!\w)"
        if re.search(pattern, source_name, flags=re.I):
            return variety
    return ""


def _expand_variety_annotation(abbreviation):
    normalized = abbreviation.casefold()
    abbreviations = sorted(
        VARIETY_ABBREVIATIONS.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    )
    expanded = []
    index = 0
    previous_was_variety = False

    while index < len(normalized):
        if normalized[index].isspace():
            index += 1
            continue

        if normalized[index] in ">-/":
            expanded.append(f" {normalized[index]} ")
            previous_was_variety = False
            index += 1
            continue

        match = next(
            (
                (abbr, variety)
                for abbr, variety in abbreviations
                if normalized.startswith(abbr.casefold(), index)
            ),
            None,
        )
        if match is None:
            return ""

        abbreviation_key, variety = match
        if previous_was_variety:
            expanded.append(" ")
        expanded.append(variety)
        previous_was_variety = True
        index += len(abbreviation_key)

    return "".join(expanded).strip()
