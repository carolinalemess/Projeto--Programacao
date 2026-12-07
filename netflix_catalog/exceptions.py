"""Exceções específicas do package."""


class NetflixCatalogError(Exception):
    """Classe base para os erros do package."""


class DataFormatError(NetflixCatalogError):
    """O ficheiro existe mas não tem o formato esperado (ex.: faltam colunas)."""


class TitleNotFoundError(NetflixCatalogError):
    """O título pedido não existe no catálogo."""
