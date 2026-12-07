"""netflix_catalog — carregamento e análise do catálogo Netflix (EUA, março 2023)."""

from .logger_config import setup_logging, get_logger
from .exceptions import NetflixCatalogError, DataFormatError, TitleNotFoundError
from .loader import load_catalog
