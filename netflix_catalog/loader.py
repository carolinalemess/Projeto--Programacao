"""Leitura dos ficheiros CSV e construção da estrutura de dados do catálogo.

Estrutura devolvida por :func:`load_catalog` (um dicionário)::

    catalog = {
        "titles":  {title_id: registo_do_titulo, ...},          # dict -> acesso O(1) por id
        "credits": {title_id: [(person_id, name, character, role), ...]},
        "people":  {person_id: {"name": str,
                                "roles": set(),               # {"ACTOR", "DIRECTOR"}
                                "titles": set()}},            # ids dos títulos
        "stats":   {...contadores da leitura...},
    }

Cada ``registo_do_titulo`` é um dicionário com os campos já convertidos
para o tipo certo (int, float, tuple ou None quando o valor falta).
"""

import ast
import csv
import os

from .exceptions import DataFormatError
from .logger_config import get_logger

logger = get_logger()

TITLES_COLUMNS = (
    "id", "title", "type", "description", "release_year", "age_certification",
    "runtime", "genres", "production_countries", "seasons", "imdb_id",
    "imdb_score", "imdb_votes", "tmdb_popularity", "tmdb_score",
)
CREDITS_COLUMNS = ("person_id", "id", "name", "character", "role")

# Número máximo de avisos individuais escritos no log por ficheiro
# (o total de linhas rejeitadas é sempre registado no fim).
MAX_ROW_WARNINGS = 20


# --------------------------------------------------------------------------
# Funções auxiliares de conversão
# --------------------------------------------------------------------------
def to_int(value):
    """Converte '119' ou '1.0' para int. Devolve None se o valor estiver vazio."""
    value = (value or "").strip()
    if value == "":
        return None
    return int(float(value))


def to_float(value):
    """Converte para float. Devolve None se o valor estiver vazio."""
    value = (value or "").strip()
    if value == "":
        return None
    return float(value)


def to_optional_str(value):
    """Devolve a string sem espaços nas pontas, ou None se estiver vazia."""
    value = (value or "").strip()
    return value if value else None


def parse_list(value):
    """Converte a representação textual de uma lista, ex. "['drama', 'crime']",
    num tuplo de strings: ('drama', 'crime').

    Usa ``ast.literal_eval`` (biblioteca standard), que só avalia literais
    Python e por isso é seguro. Se o texto estiver mal formatado, tenta uma
    separação manual por vírgulas.
    """
    value = (value or "").strip()
    if value in ("", "[]"):
        return ()
    try:
        parsed = ast.literal_eval(value)
        if isinstance(parsed, (list, tuple)):
            return tuple(str(item).strip() for item in parsed if str(item).strip())
    except (ValueError, SyntaxError):
        pass
    cleaned = value.strip("[]")
    items = [item.strip().strip("'\"").strip() for item in cleaned.split(",")]
    return tuple(item for item in items if item)


# --------------------------------------------------------------------------
# Leitura de cada ficheiro
# --------------------------------------------------------------------------
def _open_csv(path, expected_columns):
    """Abre um CSV, valida o cabeçalho e devolve (ficheiro, DictReader)."""
    if not os.path.isfile(path):
        logger.error("Ficheiro não encontrado: %s", path)
        raise FileNotFoundError(f"Ficheiro não encontrado: {path}")

    handle = open(path, newline="", encoding="utf-8")
    reader = csv.DictReader(handle)
    header = reader.fieldnames or []
    missing = [col for col in expected_columns if col not in header]
    if missing:
        handle.close()
        logger.error("Colunas em falta em %s: %s", path, missing)
        raise DataFormatError(f"Colunas em falta em {path}: {missing}")
    return handle, reader


def parse_title_row(row):
    """Converte uma linha do titles.csv num dicionário com tipos corretos.

    Raises:
        ValueError: se faltar o id/título ou se um campo numérico for inválido.
    """
    title_id = (row.get("id") or "").strip()
    title = (row.get("title") or "").strip()
    show_type = (row.get("type") or "").strip().upper()
    if not title_id or not title:
        raise ValueError("linha sem id ou sem título")
    if show_type not in ("MOVIE", "SHOW"):
        raise ValueError(f"tipo desconhecido: {show_type!r}")

    runtime = to_int(row.get("runtime"))
    if runtime is not None and runtime <= 0:
        runtime = None  # há títulos com duração 0: tratamos como valor em falta

    return {
        "id": title_id,
        "title": title,
        "type": show_type,
        "description": (row.get("description") or "").strip(),
        "release_year": to_int(row.get("release_year")),
        "age_certification": to_optional_str(row.get("age_certification")),
        "runtime": runtime,
        "genres": parse_list(row.get("genres")),
        "production_countries": parse_list(row.get("production_countries")),
        "seasons": to_int(row.get("seasons")),
        "imdb_id": to_optional_str(row.get("imdb_id")),
        "imdb_score": to_float(row.get("imdb_score")),
        "imdb_votes": to_int(row.get("imdb_votes")),
        "tmdb_popularity": to_float(row.get("tmdb_popularity")),
        "tmdb_score": to_float(row.get("tmdb_score")),
    }


def load_titles(path):
    """Lê o titles.csv e devolve (dicionário id -> título, estatísticas)."""
    titles = {}
    stats = {"rows": 0, "loaded": 0, "skipped": 0, "duplicates": 0}
    handle, reader = _open_csv(path, TITLES_COLUMNS)
    with handle:
        for line_number, row in enumerate(reader, start=2):  # linha 1 = cabeçalho
            stats["rows"] += 1
            try:
                record = parse_title_row(row)
            except (ValueError, TypeError) as error:
                stats["skipped"] += 1
                if stats["skipped"] <= MAX_ROW_WARNINGS:
                    logger.warning("titles.csv linha %d ignorada: %s", line_number, error)
                continue
            if record["id"] in titles:
                stats["duplicates"] += 1
                logger.warning("titles.csv linha %d: id duplicado %s", line_number, record["id"])
                continue
            titles[record["id"]] = record
            stats["loaded"] += 1

    logger.info("titles.csv: %d linhas lidas, %d títulos carregados, %d ignoradas, %d duplicadas",
                stats["rows"], stats["loaded"], stats["skipped"], stats["duplicates"])
    return titles, stats


def load_credits(path, titles):
    """Lê o credits.csv.

    Devolve (credits_por_titulo, pessoas, estatísticas). Os créditos de
    títulos que não existem em ``titles`` são contados como "órfãos" e
    ignorados, para garantir a consistência entre os dois ficheiros.
    """
    credits = {}
    people = {}
    seen = set()  # (person_id, title_id, role) para detetar repetições
    stats = {"rows": 0, "loaded": 0, "skipped": 0, "orphans": 0, "duplicates": 0}
    handle, reader = _open_csv(path, CREDITS_COLUMNS)
    with handle:
        for line_number, row in enumerate(reader, start=2):
            stats["rows"] += 1
            person_id = (row.get("person_id") or "").strip()
            title_id = (row.get("id") or "").strip()
            name = (row.get("name") or "").strip()
            role = (row.get("role") or "").strip().upper()
            character = to_optional_str(row.get("character"))

            if not person_id or not title_id or not name or role not in ("ACTOR", "DIRECTOR"):
                stats["skipped"] += 1
                if stats["skipped"] <= MAX_ROW_WARNINGS:
                    logger.warning("credits.csv linha %d ignorada: dados incompletos", line_number)
                continue
            if title_id not in titles:
                stats["orphans"] += 1
                continue
            key = (person_id, title_id, role)
            if key in seen:
                stats["duplicates"] += 1
                continue
            seen.add(key)

            credits.setdefault(title_id, []).append((person_id, name, character, role))
            person = people.setdefault(person_id, {"name": name, "roles": set(), "titles": set()})
            person["roles"].add(role)
            person["titles"].add(title_id)
            stats["loaded"] += 1

    logger.info("credits.csv: %d linhas lidas, %d créditos carregados, %d ignorados, "
                "%d órfãos, %d repetidos, %d pessoas distintas",
                stats["rows"], stats["loaded"], stats["skipped"], stats["orphans"],
                stats["duplicates"], len(people))
    return credits, people, stats


def load_catalog(titles_path="data/titles.csv", credits_path="data/credits.csv"):
    """Carrega os dois ficheiros e devolve o dicionário ``catalog``.

    Raises:
        FileNotFoundError: se algum dos ficheiros não existir.
        DataFormatError: se faltarem colunas obrigatórias.
    """
    logger.info("A carregar catálogo (%s, %s)", titles_path, credits_path)
    titles, title_stats = load_titles(titles_path)
    credits, people, credit_stats = load_credits(credits_path, titles)
    catalog = {
        "titles": titles,
        "credits": credits,
        "people": people,
        "stats": {"titles": title_stats, "credits": credit_stats},
    }
    logger.info("Catálogo carregado: %d títulos, %d pessoas", len(titles), len(people))
    return catalog
