#!/usr/bin/env python3
"""
Bodegón de Cine — arma la "carta" (data/movies.json) con datos de TMDB.

- Películas: TMDB (themoviedb.org), filtradas por cantidad de votos.
- Plataformas: catálogo de ARGENTINA (TMDB las toma de JustWatch).
- No usa Movistar TV, MUBI ni MGM+.

Se corre solo en GitHub (ver .github/workflows/actualizar-carta.yml).
Necesita la variable TMDB_TOKEN (el "API Read Access Token" o la "API Key" de TMDB).

Ajustes opcionales (variables de entorno):
  MIN_VOTES        votos mínimos para películas en general (por defecto 250)
  MIN_VOTES_LOCAL  votos mínimos para Argentina, Latinoamérica y España (por defecto 25)
  MAX_MOVIES       tope de películas (por defecto 12000)
"""
import datetime
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

TOKEN = os.environ.get("TMDB_TOKEN", "").strip()
MIN_VOTES = int(os.environ.get("MIN_VOTES", "250"))
MIN_VOTES_LOCAL = int(os.environ.get("MIN_VOTES_LOCAL", "25"))
MAX_MOVIES = int(os.environ.get("MAX_MOVIES", "12000"))
OUT = os.environ.get("OUT", "data/movies.json")

API = "https://api.themoviedb.org/3"
LANG = "es-MX"   # títulos y sinopsis de Latinoamérica
REGION = "AR"
BEARER = TOKEN.startswith("eyJ")

# Países que entran con un piso de votos más bajo (para no perder joyitas)
LOCALES = ["AR", "UY", "CL", "MX", "CO", "PE", "BR", "ES"]
LATAM = {"UY", "CL", "MX", "CO", "PE", "BR", "VE", "CU", "BO", "PY", "EC", "GT", "CR", "PR", "DO", "SV", "HN", "NI", "PA"}
EUROPA = {"ES", "FR", "IT", "GB", "DE", "IE", "PT", "NL", "BE", "SE", "NO", "DK", "FI", "IS", "PL", "CZ", "AT", "CH", "GR",
          "HU", "RO", "RU", "UA", "RS", "HR", "SI", "SK", "BG", "LU", "EE", "LV", "LT", "BA", "MK", "AL", "SU", "XC", "YU", "CS"}
ASIA = {"JP", "KR", "CN", "HK", "TW", "IN", "TH", "ID", "PH", "VN", "MY", "SG", "IR", "TR", "IL", "KP", "PK", "BD", "LK", "NP", "KZ", "MN"}

# Géneros de TMDB -> códigos de la app
GENEROS = {28: "ac", 35: "co", 18: "dr", 27: "te", 878: "cf", 12: "av", 53: "su", 9648: "su", 16: "an",
           36: "hi", 10752: "be", 80: "po", 10749: "ro", 37: "we", 10402: "mu", 14: "fa", 10751: "fm"}
SIN_GENEROS = {99, 10770}  # documentales y películas de TV quedan afuera

EXCLUIR_PLATAFORMAS = ("movistar", "mubi", "mgm")

# Palabras clave (en inglés, como vienen de TMDB) para tonos y géneros extra
KW_BIO = ("biography", "biopic", "based on real person")
KW_REAL = ("based on true story", "historical event", "based on real events")
KW_OSCURO = ("noir", "serial killer", "psychopath", "revenge", "dark comedy", "nihilism", "torture", "murder", "gore",
             "psychological thriller", "violence", "drug cartel", "dark fantasy")
KW_INSPIRA = ("inspirational", "underdog", "sports", "overcoming", "triumph", "hope", "coach", "teacher", "true story",
              "biography", "friendship", "self-discovery", "feel-good")
KW_PIENSA = ("philosoph", "existential", "dystopia", "artificial intelligence", "time travel", "memory", "morality",
             "satire", "social commentary", "identity", "consciousness", "mind-bending", "nonlinear timeline", "surreal")
KW_TRANQUI = ("feel-good", "slice of life", "small town", "christmas", "friendship", "cooking", "road trip", "family")

_lock = threading.Lock()
_ultimo = [0.0]
INTERVALO = 1 / 35  # no pasar de ~35 consultas por segundo


def get(path, params=None):
    params = dict(params or {})
    if not BEARER:
        params["api_key"] = TOKEN
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    headers = {"accept": "application/json"}
    if BEARER:
        headers["Authorization"] = f"Bearer {TOKEN}"
    for intento in range(6):
        with _lock:
            espera = _ultimo[0] + INTERVALO - time.time()
            if espera > 0:
                time.sleep(espera)
            _ultimo[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 401:
                sys.exit("ERROR: TMDB rechazó la clave (401). Revisá el secreto TMDB_TOKEN en GitHub.")
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2 * (intento + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            time.sleep(2 * (intento + 1))
    return None


def recorrer(params):
    """Devuelve {id: votos} de todas las páginas de un /discover."""
    encontrados = {}
    pagina, total = 1, 1
    while pagina <= min(total, 500):
        d = get("/discover/movie", {**params, "page": pagina})
        if not d:
            break
        total = d.get("total_pages", 1)
        for m in d.get("results", []):
            encontrados[m["id"]] = m.get("vote_count", 0)
        pagina += 1
    return encontrados


def buscar_ids():
    base = {"include_adult": "false", "include_video": "false", "sort_by": "vote_count.desc",
            "without_genres": ",".join(map(str, SIN_GENEROS))}
    hoy = datetime.date.today()
    consultas = [{**base, "primary_release_year": y, "vote_count.gte": MIN_VOTES} for y in range(1915, hoy.year + 1)]
    consultas += [{**base, "with_origin_country": p, "vote_count.gte": MIN_VOTES_LOCAL} for p in LOCALES]
    ids = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for res in ex.map(recorrer, consultas):
            ids.update(res)
    orden = sorted(ids, key=lambda i: ids[i], reverse=True)
    return orden[:MAX_MOVIES]


def tiene(nombres, claves):
    return any(c in n for n in nombres for c in claves)


def plataforma(nombre):
    n = nombre.strip()
    for suf in (" Amazon Channel", " Apple TV Channel", " Apple TV channel", " Roku Premium Channel"):
        n = n.replace(suf, "")
    low = n.lower()
    if low.startswith("netflix"):
        return "Netflix"
    if low.startswith("amazon prime") or low == "prime video":
        return "Prime Video"
    if low.startswith("disney"):
        return "Disney+"
    if low in ("max", "hbo max") or low.startswith("hbo"):
        return "HBO Max"
    if low.startswith("paramount"):
        return "Paramount+"
    if low.startswith("apple tv"):
        return "Apple TV+"
    return n


def grupo_pais(c):
    if c == "AR":
        return "ar"
    if c in LATAM:
        return "la"
    if c == "US":
        return "us"
    if c in EUROPA:
        return "eu"
    if c in ASIA:
        return "as"
    return None


def traducciones(d):
    out = {}
    for t in (d.get("translations") or {}).get("translations", []):
        out[f"{t.get('iso_639_1')}-{t.get('iso_3166_1')}"] = t.get("data") or {}
    return out


def armar(mid):
    d = get(f"/movie/{mid}", {"language": LANG, "append_to_response": "credits,keywords,watch/providers,translations"})
    if not d:
        return None
    gids = {g["id"] for g in d.get("genres", [])}
    if gids & SIN_GENEROS:
        return None
    fecha = d.get("release_date") or ""
    if not fecha or fecha > datetime.date.today().isoformat():
        return None
    runtime = d.get("runtime") or 0
    if runtime and runtime < 40:
        return None

    kws = (d.get("keywords") or {}).get("keywords", [])
    kwn = [k["name"].lower() for k in kws]
    gs = {GENEROS[g] for g in gids if g in GENEROS}
    if tiene(kwn, ("musical",)):
        gs.add("mu")
    if tiene(kwn, KW_BIO):
        gs.add("bi")
    if "be" in gs and tiene(kwn, KW_REAL):
        gs.add("hi")
    if not gs:
        return None

    tonos = set()
    if "co" in gs:
        tonos.add("gr")
    if "ro" in gs:
        tonos.add("rm")
    if gs & {"ac", "av", "su"}:
        tonos.add("em")
    if "dr" in gs:
        tonos.add("dm")
    if "te" in gs or tiene(kwn, KW_OSCURO):
        tonos.add("os")
    if tiene(kwn, KW_INSPIRA) or ({"bi", "dr"} <= gs):
        tonos.add("in")
    if tiene(kwn, KW_PIENSA) or ({"cf", "dr"} <= gs):
        tonos.add("pp")
    if (gs & {"fm", "an", "ro", "co"} or tiene(kwn, KW_TRANQUI)) and not (gs & {"te", "ac", "be", "su", "po"}):
        tonos.add("tr")

    tr = traducciones(d)
    titulo = (tr.get("es-AR", {}).get("title") or d.get("title") or d.get("original_title") or "").strip()
    sinopsis = (d.get("overview") or tr.get("es-AR", {}).get("overview") or tr.get("es-ES", {}).get("overview")
                or tr.get("en-US", {}).get("overview") or "").strip()
    if len(sinopsis) > 320:
        sinopsis = sinopsis[:317].rsplit(" ", 1)[0] + "…"

    credits = d.get("credits") or {}
    directores = [c["name"] for c in credits.get("crew", []) if c.get("job") == "Director"]
    reparto = [c["name"] for c in sorted(credits.get("cast", []), key=lambda c: c.get("order", 99))[:4]]

    paises = d.get("origin_country") or [c["iso_3166_1"] for c in d.get("production_countries", [])]
    grupos = sorted({g for g in map(grupo_pais, paises) if g})

    wp = ((d.get("watch/providers") or {}).get("results") or {}).get(REGION, {})
    subs = []
    for tipo in ("flatrate", "free", "ads"):
        for p in wp.get(tipo, []):
            nombre = p.get("provider_name", "")
            if any(x in nombre.lower() for x in EXCLUIR_PLATAFORMAS):
                continue
            n = plataforma(nombre)
            if n not in subs:
                subs.append(n)
    alquiler = bool(wp.get("rent") or wp.get("buy"))

    m = {"i": d["id"], "t": titulo, "y": int(fecha[:4]), "r": runtime, "g": sorted(gs), "n": sorted(tonos),
         "d": ", ".join(directores[:2]), "c": reparto, "p": d.get("poster_path") or "", "s": sinopsis,
         "v": round((d.get("vote_average") or 0) * 10), "k": d.get("vote_count") or 0, "f": grupos,
         "w": subs, "a": 1 if alquiler else 0, "m": d.get("imdb_id") or "", "x": [k["id"] for k in kws[:12]]}
    orig = (d.get("original_title") or "").strip()
    if orig and orig != titulo:
        m["o"] = orig
    return m


def main():
    if not TOKEN:
        sys.exit("ERROR: falta la variable TMDB_TOKEN (cargala como secreto en GitHub).")
    t0 = time.time()
    ids = buscar_ids()
    print(f"Películas candidatas: {len(ids)} ({time.time() - t0:.0f} s)")

    peliculas, hechas = [], 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        for m in ex.map(armar, ids):
            hechas += 1
            if m:
                peliculas.append(m)
            if hechas % 1000 == 0:
                print(f"  {hechas}/{len(ids)} revisadas…")

    if len(peliculas) < 500:
        sys.exit(f"ERROR: solo salieron {len(peliculas)} películas; no piso la carta anterior.")

    # Plataformas como lista aparte (el archivo queda más liviano)
    conteo = {}
    for m in peliculas:
        for n in m["w"]:
            conteo[n] = conteo.get(n, 0) + 1
    plataformas = sorted(conteo, key=lambda n: -conteo[n])
    idx = {n: i for i, n in enumerate(plataformas)}
    for m in peliculas:
        m["w"] = [idx[n] for n in m["w"]]
    peliculas.sort(key=lambda m: -m["k"])

    carta = {"actualizado": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
             "plataformas": plataformas, "peliculas": peliculas}
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(carta, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Listo: {len(peliculas)} películas, {len(plataformas)} plataformas, {os.path.getsize(OUT) / 1e6:.1f} MB, "
          f"{(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
